"""
DisaAgent - Persistence and analytics.
Uses DynamoDB when available and falls back to an in-memory store for local test runs.
"""

from collections import Counter, defaultdict
from datetime import datetime, timedelta
from decimal import Decimal
from threading import Lock
from typing import Any, Dict, List
from uuid import uuid4

import boto3
from boto3.dynamodb.conditions import Key
from botocore.exceptions import BotoCoreError, ClientError, NoCredentialsError, EndpointConnectionError

from config import get_settings


def _utcnow_iso() -> str:
    return datetime.utcnow().replace(microsecond=0).isoformat()


def _to_dynamodb_value(value: Any) -> Any:
    if isinstance(value, float):
        return Decimal(str(value))
    if isinstance(value, dict):
        return {key: _to_dynamodb_value(item) for key, item in value.items()}
    if isinstance(value, list):
        return [_to_dynamodb_value(item) for item in value]
    return value


def _from_dynamodb_value(value: Any) -> Any:
    if isinstance(value, Decimal):
        if value % 1 == 0:
            return int(value)
        return float(value)
    if isinstance(value, dict):
        return {key: _from_dynamodb_value(item) for key, item in value.items()}
    if isinstance(value, list):
        return [_from_dynamodb_value(item) for item in value]
    return value


def _parse_metadata(metadata: Any) -> Dict[str, Any]:
    if isinstance(metadata, dict):
        return metadata
    return {}


class _BaseStore:
    def save_transaction(
        self,
        type: str,
        tool_name: str,
        description: str = "",
        commission: float = 0,
        amount: float = 0,
        agent: str = "",
        session_id: str = "",
        transport: str = "",
        metadata: dict = None,
    ) -> None:
        raise NotImplementedError

    def get_transactions(self, limit: int = 50, days: int = 7) -> List[Dict]:
        raise NotImplementedError

    def save_agent_call(
        self,
        session_id: str,
        agent: str,
        trace_id: str = "",
        intent: str = "",
        tools_used: list = None,
        confidence: float = 0,
        response_time_ms: int = 0,
    ) -> None:
        raise NotImplementedError

    def save_guardrail_event(
        self,
        event_type: str,
        stage: str,
        action: str,
        message_preview: str = "",
        session_id: str = "",
    ) -> None:
        raise NotImplementedError

    def get_analytics_summary(self, days: int = 7) -> Dict:
        raise NotImplementedError


class _InMemoryStore(_BaseStore):
    def __init__(self) -> None:
        self._lock = Lock()
        self._transactions: List[Dict[str, Any]] = []
        self._agent_calls: List[Dict[str, Any]] = []
        self._guardrail_events: List[Dict[str, Any]] = []

    def _append(self, bucket: List[Dict[str, Any]], item: Dict[str, Any]) -> None:
        with self._lock:
            bucket.append(item)

    def save_transaction(
        self,
        type: str,
        tool_name: str,
        description: str = "",
        commission: float = 0,
        amount: float = 0,
        agent: str = "",
        session_id: str = "",
        transport: str = "",
        metadata: dict = None,
    ) -> None:
        self._append(
            self._transactions,
            {
                "id": uuid4().hex,
                "record_type": "transaction",
                "created_at": _utcnow_iso(),
                "type": type,
                "tool_name": tool_name,
                "description": description,
                "commission": commission,
                "amount": amount,
                "agent": agent,
                "session_id": session_id,
                "transport": transport,
                "metadata": _parse_metadata(metadata),
            },
        )

    def get_transactions(self, limit: int = 50, days: int = 7) -> List[Dict]:
        since = (datetime.utcnow() - timedelta(days=days)).isoformat(timespec="seconds")
        with self._lock:
            transactions = [item for item in self._transactions if item["created_at"] >= since]
        transactions.sort(key=lambda item: item["created_at"], reverse=True)
        return transactions[:limit]

    def save_agent_call(
        self,
        session_id: str,
        agent: str,
        trace_id: str = "",
        intent: str = "",
        tools_used: list = None,
        confidence: float = 0,
        response_time_ms: int = 0,
    ) -> None:
        self._append(
            self._agent_calls,
            {
                "id": uuid4().hex,
                "record_type": "agent_call",
                "created_at": _utcnow_iso(),
                "session_id": session_id,
                "trace_id": trace_id,
                "agent": agent,
                "intent": intent,
                "tools_used": list(tools_used or []),
                "confidence": confidence,
                "response_time_ms": response_time_ms,
            },
        )

    def save_guardrail_event(
        self,
        event_type: str,
        stage: str,
        action: str,
        message_preview: str = "",
        session_id: str = "",
    ) -> None:
        self._append(
            self._guardrail_events,
            {
                "id": uuid4().hex,
                "record_type": "guardrail_event",
                "created_at": _utcnow_iso(),
                "event_type": event_type,
                "stage": stage,
                "action": action,
                "message_preview": message_preview[:100],
                "session_id": session_id,
            },
        )

    def get_analytics_summary(self, days: int = 7) -> Dict:
        since = (datetime.utcnow() - timedelta(days=days)).isoformat(timespec="seconds")
        with self._lock:
            transactions = [item for item in self._transactions if item["created_at"] >= since]
            agent_calls = [item for item in self._agent_calls if item["created_at"] >= since]
            guardrail_events = [item for item in self._guardrail_events if item["created_at"] >= since and item.get("action") == "blocked"]

        total_transactions = len(transactions)
        total_commission = round(sum(float(item.get("commission", 0) or 0) for item in transactions), 2)

        by_type_counter: Dict[str, Dict[str, Any]] = defaultdict(lambda: {"type": "", "count": 0, "commission": 0.0})
        for item in transactions:
            bucket = by_type_counter[item.get("type", "")]
            bucket["type"] = item.get("type", "")
            bucket["count"] += 1
            bucket["commission"] += float(item.get("commission", 0) or 0)

        agent_usage_counter = Counter(item.get("agent", "") for item in agent_calls if item.get("agent"))
        daily_counter: Dict[str, Dict[str, Any]] = defaultdict(lambda: {"day": "", "commission": 0.0, "transactions": 0})
        top_tools_counter = Counter()
        mcp_calls = 0
        fallback_calls = 0

        for item in transactions:
            day = item.get("created_at", "")[:10]
            daily_bucket = daily_counter[day]
            daily_bucket["day"] = day
            daily_bucket["commission"] += float(item.get("commission", 0) or 0)
            daily_bucket["transactions"] += 1
            tool_name = item.get("tool_name", "")
            if tool_name:
                top_tools_counter[tool_name] += 1

            transport = item.get("transport", "")
            if transport == "mcp":
                mcp_calls += 1
            elif transport == "fallback_direct":
                fallback_calls += 1

        by_type = [
            {"type": key, "count": value["count"], "commission": round(value["commission"], 2)}
            for key, value in sorted(by_type_counter.items())
        ]
        agent_usage = [
            {"agent": agent, "calls": calls}
            for agent, calls in sorted(agent_usage_counter.items(), key=lambda item: item[0])
        ]
        daily_trend = [
            {"day": value["day"], "commission": round(value["commission"], 2), "transactions": value["transactions"]}
            for key, value in sorted(daily_counter.items())
            if key
        ]
        top_tools = [
            {"tool_name": tool_name, "uses": uses}
            for tool_name, uses in top_tools_counter.most_common(5)
        ]

        return {
            "period_days": days,
            "total_transactions": total_transactions,
            "total_commission": total_commission,
            "by_type": by_type,
            "agent_usage": agent_usage,
            "guardrail_blocks": len(guardrail_events),
            "mcp_calls": mcp_calls,
            "fallback_calls": fallback_calls,
            "daily_trend": daily_trend,
            "top_tools": top_tools,
        }


class _DynamoDBStore(_BaseStore):
    def __init__(self, table_name: str, region_name: str) -> None:
        self._resource = boto3.resource("dynamodb", region_name=region_name)
        self._table = self._resource.Table(table_name)
        self._fallback = _InMemoryStore()

    def _put_item(self, item: Dict[str, Any]) -> None:
        self._table.put_item(Item=_to_dynamodb_value(item))

    def _query_records(self, record_type: str, days: int) -> List[Dict[str, Any]]:
        since = (datetime.utcnow() - timedelta(days=days)).isoformat(timespec="seconds")
        response = self._table.query(
            KeyConditionExpression=Key("record_type").eq(record_type) & Key("created_at").gte(since),
            ScanIndexForward=False,
        )
        items = response.get("Items", [])
        while "LastEvaluatedKey" in response:
            response = self._table.query(
                KeyConditionExpression=Key("record_type").eq(record_type) & Key("created_at").gte(since),
                ScanIndexForward=False,
                ExclusiveStartKey=response["LastEvaluatedKey"],
            )
            items.extend(response.get("Items", []))
        return [_from_dynamodb_value(item) for item in items]

    def save_transaction(
        self,
        type: str,
        tool_name: str,
        description: str = "",
        commission: float = 0,
        amount: float = 0,
        agent: str = "",
        session_id: str = "",
        transport: str = "",
        metadata: dict = None,
    ) -> None:
        item = {
            "id": uuid4().hex,
            "record_type": "transaction",
            "created_at": _utcnow_iso(),
            "type": type,
            "tool_name": tool_name,
            "description": description,
            "commission": commission,
            "amount": amount,
            "agent": agent,
            "session_id": session_id,
            "transport": transport,
            "metadata": _parse_metadata(metadata),
        }
        self._fallback.save_transaction(
            type=type,
            tool_name=tool_name,
            description=description,
            commission=commission,
            amount=amount,
            agent=agent,
            session_id=session_id,
            transport=transport,
            metadata=metadata,
        )
        try:
            self._put_item(item)
        except (BotoCoreError, ClientError, NoCredentialsError, EndpointConnectionError, ValueError):
            return

    def get_transactions(self, limit: int = 50, days: int = 7) -> List[Dict]:
        try:
            transactions = self._query_records("transaction", days)
        except (BotoCoreError, ClientError, NoCredentialsError, EndpointConnectionError, ValueError):
            return self._fallback.get_transactions(limit=limit, days=days)
        transactions.sort(key=lambda item: item.get("created_at", ""), reverse=True)
        return transactions[:limit]

    def save_agent_call(
        self,
        session_id: str,
        agent: str,
        trace_id: str = "",
        intent: str = "",
        tools_used: list = None,
        confidence: float = 0,
        response_time_ms: int = 0,
    ) -> None:
        item = {
            "id": uuid4().hex,
            "record_type": "agent_call",
            "created_at": _utcnow_iso(),
            "session_id": session_id,
            "trace_id": trace_id,
            "agent": agent,
            "intent": intent,
            "tools_used": list(tools_used or []),
            "confidence": confidence,
            "response_time_ms": response_time_ms,
        }
        self._fallback.save_agent_call(
            session_id=session_id,
            agent=agent,
            trace_id=trace_id,
            intent=intent,
            tools_used=tools_used,
            confidence=confidence,
            response_time_ms=response_time_ms,
        )
        try:
            self._put_item(item)
        except (BotoCoreError, ClientError, NoCredentialsError, EndpointConnectionError, ValueError):
            return

    def save_guardrail_event(
        self,
        event_type: str,
        stage: str,
        action: str,
        message_preview: str = "",
        session_id: str = "",
    ) -> None:
        item = {
            "id": uuid4().hex,
            "record_type": "guardrail_event",
            "created_at": _utcnow_iso(),
            "event_type": event_type,
            "stage": stage,
            "action": action,
            "message_preview": message_preview[:100],
            "session_id": session_id,
        }
        self._fallback.save_guardrail_event(
            event_type=event_type,
            stage=stage,
            action=action,
            message_preview=message_preview,
            session_id=session_id,
        )
        try:
            self._put_item(item)
        except (BotoCoreError, ClientError, NoCredentialsError, EndpointConnectionError, ValueError):
            return

    def get_analytics_summary(self, days: int = 7) -> Dict:
        try:
            transactions = self._query_records("transaction", days)
            agent_calls = self._query_records("agent_call", days)
            guardrail_events = [
                item for item in self._query_records("guardrail_event", days) if item.get("action") == "blocked"
            ]
        except (BotoCoreError, ClientError, NoCredentialsError, EndpointConnectionError, ValueError):
            return self._fallback.get_analytics_summary(days=days)

        total_transactions = len(transactions)
        total_commission = round(sum(float(item.get("commission", 0) or 0) for item in transactions), 2)

        by_type_counter: Dict[str, Dict[str, Any]] = defaultdict(lambda: {"type": "", "count": 0, "commission": 0.0})
        for item in transactions:
            bucket = by_type_counter[item.get("type", "")]
            bucket["type"] = item.get("type", "")
            bucket["count"] += 1
            bucket["commission"] += float(item.get("commission", 0) or 0)

        agent_usage_counter = Counter(item.get("agent", "") for item in agent_calls if item.get("agent"))
        daily_counter: Dict[str, Dict[str, Any]] = defaultdict(lambda: {"day": "", "commission": 0.0, "transactions": 0})
        top_tools_counter = Counter()
        mcp_calls = 0
        fallback_calls = 0

        for item in transactions:
            day = item.get("created_at", "")[:10]
            daily_bucket = daily_counter[day]
            daily_bucket["day"] = day
            daily_bucket["commission"] += float(item.get("commission", 0) or 0)
            daily_bucket["transactions"] += 1

            tool_name = item.get("tool_name", "")
            if tool_name:
                top_tools_counter[tool_name] += 1

            transport = item.get("transport", "")
            if transport == "mcp":
                mcp_calls += 1
            elif transport == "fallback_direct":
                fallback_calls += 1

        by_type = [
            {"type": key, "count": value["count"], "commission": round(value["commission"], 2)}
            for key, value in sorted(by_type_counter.items())
        ]
        agent_usage = [
            {"agent": agent, "calls": calls}
            for agent, calls in sorted(agent_usage_counter.items(), key=lambda item: item[0])
        ]
        daily_trend = [
            {"day": value["day"], "commission": round(value["commission"], 2), "transactions": value["transactions"]}
            for key, value in sorted(daily_counter.items())
            if key
        ]
        top_tools = [
            {"tool_name": tool_name, "uses": uses}
            for tool_name, uses in top_tools_counter.most_common(5)
        ]

        return {
            "period_days": days,
            "total_transactions": total_transactions,
            "total_commission": total_commission,
            "by_type": by_type,
            "agent_usage": agent_usage,
            "guardrail_blocks": len(guardrail_events),
            "mcp_calls": mcp_calls,
            "fallback_calls": fallback_calls,
            "daily_trend": daily_trend,
            "top_tools": top_tools,
        }


def _build_store() -> _BaseStore:
    settings = get_settings()
    backend = (settings.persistence_backend or "dynamodb").lower()

    if backend not in {"dynamodb", "memory"}:
        backend = "dynamodb"

    if backend == "memory":
        return _InMemoryStore()

    region = settings.dynamodb_region or settings.aws_default_region
    try:
        return _DynamoDBStore(settings.dynamodb_table_name, region)
    except (BotoCoreError, ClientError, NoCredentialsError, EndpointConnectionError, ValueError):
        return _InMemoryStore()


_STORE = _build_store()


def save_transaction(
    type: str,
    tool_name: str,
    description: str = "",
    commission: float = 0,
    amount: float = 0,
    agent: str = "",
    session_id: str = "",
    transport: str = "",
    metadata: dict = None,
):
    """Save a transaction to the active persistence backend."""
    _STORE.save_transaction(
        type=type,
        tool_name=tool_name,
        description=description,
        commission=commission,
        amount=amount,
        agent=agent,
        session_id=session_id,
        transport=transport,
        metadata=metadata,
    )


def get_transactions(limit: int = 50, days: int = 7) -> List[Dict]:
    """Get recent transactions."""
    return _STORE.get_transactions(limit=limit, days=days)


def save_agent_call(
    session_id: str,
    agent: str,
    trace_id: str = "",
    intent: str = "",
    tools_used: list = None,
    confidence: float = 0,
    response_time_ms: int = 0,
):
    """Save an agent call for analytics."""
    _STORE.save_agent_call(
        session_id=session_id,
        agent=agent,
        trace_id=trace_id,
        intent=intent,
        tools_used=tools_used,
        confidence=confidence,
        response_time_ms=response_time_ms,
    )


def save_guardrail_event(event_type: str, stage: str, action: str, message_preview: str = "", session_id: str = ""):
    """Save a guardrail event."""
    _STORE.save_guardrail_event(
        event_type=event_type,
        stage=stage,
        action=action,
        message_preview=message_preview,
        session_id=session_id,
    )


def get_analytics_summary(days: int = 7) -> Dict:
    """Get analytics summary for dashboard."""
    return _STORE.get_analytics_summary(days=days)
