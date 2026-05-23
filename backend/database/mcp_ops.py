"""Operational data access for MCP clients, tool policies and audit."""

from __future__ import annotations

import hashlib
from collections import Counter, defaultdict
from datetime import datetime, timedelta
from decimal import Decimal
from threading import Lock
from typing import Any, Dict, Optional
from uuid import uuid4

import boto3
from boto3.dynamodb.conditions import Key
from botocore.exceptions import BotoCoreError, ClientError, EndpointConnectionError, NoCredentialsError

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


def hash_api_key(api_key: str) -> str:
    return hashlib.sha256((api_key or "").encode("utf-8")).hexdigest()


def _parse_iso(value: str) -> Optional[datetime]:
    if not value:
        return None
    try:
        return datetime.fromisoformat(value)
    except ValueError:
        return None


def _latency_percentile(values: list[int], percentile: int) -> int:
    if not values:
        return 0
    ordered = sorted(values)
    index = max(0, min(len(ordered) - 1, int((percentile / 100.0) * (len(ordered) - 1))))
    return int(ordered[index])


class _InMemoryMCPOpsStore:
    def __init__(self) -> None:
        self._lock = Lock()
        self._clients: Dict[str, Dict[str, Any]] = {}
        self._policies: Dict[str, Dict[str, Any]] = {}
        self._audit: list[Dict[str, Any]] = []

    def get_client(self, client_id: str) -> Optional[Dict[str, Any]]:
        with self._lock:
            client = self._clients.get(client_id)
        return dict(client) if client else None

    def get_tool_policy(self, tool_name: str) -> Optional[Dict[str, Any]]:
        with self._lock:
            policy = self._policies.get(tool_name)
        return dict(policy) if policy else None

    def save_tool_audit(
        self,
        client_id: str,
        tool_name: str,
        status: str,
        latency_ms: int,
        transport: str,
        server: str,
        trace_id: str = "",
        error: str = "",
    ) -> None:
        with self._lock:
            self._audit.append(
                {
                    "audit_id": uuid4().hex,
                    "client_id": client_id,
                    "created_at": _utcnow_iso(),
                    "tool_name": tool_name,
                    "status": status,
                    "latency_ms": latency_ms,
                    "transport": transport,
                    "server": server,
                    "trace_id": trace_id,
                    "error": error[:500],
                }
            )

    def count_recent_calls(self, client_id: str, seconds: int = 60) -> int:
        since = datetime.utcnow() - timedelta(seconds=seconds)
        with self._lock:
            return sum(
                1
                for item in self._audit
                if item.get("client_id") == client_id
                and (_parse_iso(item.get("created_at", "")) or datetime.min) >= since
                and item.get("status") in {"ok", "error"}
            )

    def get_audit_records(self, days: int = 7) -> list[Dict[str, Any]]:
        since = datetime.utcnow() - timedelta(days=days)
        with self._lock:
            return [
                dict(item)
                for item in self._audit
                if (_parse_iso(item.get("created_at", "")) or datetime.min) >= since
            ]


class _DynamoMCPOpsStore(_InMemoryMCPOpsStore):
    def __init__(self) -> None:
        super().__init__()
        settings = get_settings()
        region = settings.dynamodb_region or settings.aws_default_region
        resource = boto3.resource("dynamodb", region_name=region)

        self._clients_table = resource.Table(settings.mcp_clients_table_name)
        self._policies_table = resource.Table(settings.mcp_tool_policies_table_name)
        self._audit_table = resource.Table(settings.mcp_tool_audit_table_name)

    def get_client(self, client_id: str) -> Optional[Dict[str, Any]]:
        try:
            response = self._clients_table.get_item(Key={"client_id": client_id})
            item = response.get("Item")
            if item:
                return _from_dynamodb_value(item)
        except (BotoCoreError, ClientError, NoCredentialsError, EndpointConnectionError, ValueError):
            pass
        return super().get_client(client_id)

    def get_tool_policy(self, tool_name: str) -> Optional[Dict[str, Any]]:
        try:
            response = self._policies_table.get_item(Key={"tool_name": tool_name})
            item = response.get("Item")
            if item:
                return _from_dynamodb_value(item)
        except (BotoCoreError, ClientError, NoCredentialsError, EndpointConnectionError, ValueError):
            pass
        return super().get_tool_policy(tool_name)

    def save_tool_audit(
        self,
        client_id: str,
        tool_name: str,
        status: str,
        latency_ms: int,
        transport: str,
        server: str,
        trace_id: str = "",
        error: str = "",
    ) -> None:
        item = {
            "client_id": client_id,
            "created_at": _utcnow_iso(),
            "audit_id": uuid4().hex,
            "tool_name": tool_name,
            "status": status,
            "latency_ms": latency_ms,
            "transport": transport,
            "server": server,
            "trace_id": trace_id,
            "error": error[:500],
        }
        super().save_tool_audit(
            client_id=client_id,
            tool_name=tool_name,
            status=status,
            latency_ms=latency_ms,
            transport=transport,
            server=server,
            trace_id=trace_id,
            error=error,
        )
        try:
            self._audit_table.put_item(Item=_to_dynamodb_value(item))
        except (BotoCoreError, ClientError, NoCredentialsError, EndpointConnectionError, ValueError):
            return

    def count_recent_calls(self, client_id: str, seconds: int = 60) -> int:
        since = (datetime.utcnow() - timedelta(seconds=seconds)).replace(microsecond=0).isoformat()
        try:
            response = self._audit_table.query(
                KeyConditionExpression=Key("client_id").eq(client_id) & Key("created_at").gte(since),
                Select="COUNT",
            )
            return int(response.get("Count", 0))
        except (BotoCoreError, ClientError, NoCredentialsError, EndpointConnectionError, ValueError, AttributeError):
            return super().count_recent_calls(client_id, seconds)

    def get_audit_records(self, days: int = 7) -> list[Dict[str, Any]]:
        since = (datetime.utcnow() - timedelta(days=days)).replace(microsecond=0).isoformat()
        items: list[Dict[str, Any]] = []
        try:
            response = self._audit_table.scan(
                ProjectionExpression="client_id, created_at, tool_name, #st, latency_ms, transport, server, trace_id, #err",
                ExpressionAttributeNames={"#st": "status", "#err": "error"},
            )
            raw = response.get("Items", [])
            while "LastEvaluatedKey" in response:
                response = self._audit_table.scan(
                    ProjectionExpression="client_id, created_at, tool_name, #st, latency_ms, transport, server, trace_id, #err",
                    ExpressionAttributeNames={"#st": "status", "#err": "error"},
                    ExclusiveStartKey=response["LastEvaluatedKey"],
                )
                raw.extend(response.get("Items", []))

            for item in raw:
                parsed = _from_dynamodb_value(item)
                if parsed.get("created_at", "") >= since:
                    items.append(parsed)
            return items
        except (BotoCoreError, ClientError, NoCredentialsError, EndpointConnectionError, ValueError):
            return super().get_audit_records(days)


def _build_store() -> _InMemoryMCPOpsStore:
    settings = get_settings()
    backend = (settings.persistence_backend or "dynamodb").lower()
    if backend == "memory":
        return _InMemoryMCPOpsStore()
    try:
        return _DynamoMCPOpsStore()
    except (BotoCoreError, ClientError, NoCredentialsError, EndpointConnectionError, ValueError):
        return _InMemoryMCPOpsStore()


_STORE = _build_store()


def validate_mcp_client(client_id: str, api_key: str) -> tuple[bool, str, Optional[dict]]:
    """Validate MCP external client using stored api_key hash and status/tool scope."""
    if not client_id:
        return False, "missing_client_id", None

    client = _STORE.get_client(client_id)
    if not client:
        return False, "client_not_found", None

    if str(client.get("status", "inactive")).lower() != "active":
        return False, "client_inactive", client

    expected_hash = str(client.get("api_key_hash", ""))
    if expected_hash:
        if not api_key:
            return False, "missing_api_key", client
        if hash_api_key(api_key) != expected_hash:
            return False, "invalid_api_key", client

    return True, "ok", client


def is_tool_allowed_for_client(client: Dict[str, Any], tool_name: str) -> bool:
    allowed = client.get("allowed_tools") or []
    if not allowed:
        return True
    return tool_name in allowed


def get_tool_policy(tool_name: str) -> Optional[Dict[str, Any]]:
    return _STORE.get_tool_policy(tool_name)


def save_mcp_tool_audit(
    client_id: str,
    tool_name: str,
    status: str,
    latency_ms: int,
    transport: str,
    server: str,
    trace_id: str = "",
    error: str = "",
) -> None:
    _STORE.save_tool_audit(
        client_id=client_id,
        tool_name=tool_name,
        status=status,
        latency_ms=latency_ms,
        transport=transport,
        server=server,
        trace_id=trace_id,
        error=error,
    )


def check_mcp_rate_limit(client_id: str, limit_per_minute: int) -> tuple[bool, int, int]:
    """Return (allowed, retry_after_seconds, current_calls_last_minute)."""
    limit = max(1, int(limit_per_minute or 1))
    current = _STORE.count_recent_calls(client_id, seconds=60)
    if current >= limit:
        return False, 60, current
    return True, 0, current


def get_mcp_audit_summary(days: int = 7) -> Dict[str, Any]:
    records = _STORE.get_audit_records(days)
    total_calls = len(records)
    status_counter = Counter(item.get("status", "unknown") for item in records)
    tool_counter = Counter(item.get("tool_name", "") for item in records if item.get("tool_name"))
    client_counter = Counter(item.get("client_id", "") for item in records if item.get("client_id"))
    transport_counter = Counter(item.get("transport", "") for item in records if item.get("transport"))
    latency_values = [int(item.get("latency_ms", 0) or 0) for item in records if int(item.get("latency_ms", 0) or 0) >= 0]

    daily_map: Dict[str, Dict[str, Any]] = defaultdict(lambda: {"day": "", "total": 0, "ok": 0, "error": 0, "throttled": 0, "denied": 0})
    for item in records:
        day = str(item.get("created_at", ""))[:10]
        if not day:
            continue
        bucket = daily_map[day]
        bucket["day"] = day
        bucket["total"] += 1
        status = item.get("status", "")
        if status in bucket:
            bucket[status] += 1

    return {
        "period_days": days,
        "total_calls": total_calls,
        "ok_calls": status_counter.get("ok", 0),
        "error_calls": status_counter.get("error", 0),
        "denied_calls": status_counter.get("denied", 0),
        "throttled_calls": status_counter.get("throttled", 0),
        "latency_p50_ms": _latency_percentile(latency_values, 50),
        "latency_p95_ms": _latency_percentile(latency_values, 95),
        "top_tools": [{"tool_name": name, "calls": calls} for name, calls in tool_counter.most_common(10)],
        "by_client": [{"client_id": cid, "calls": calls} for cid, calls in client_counter.most_common(20)],
        "by_transport": [{"transport": name, "calls": calls} for name, calls in transport_counter.most_common(10)],
        "daily_trend": [daily_map[key] for key in sorted(daily_map.keys())],
    }


def get_mcp_client_audit_summary(client_id: str, days: int = 7) -> Dict[str, Any]:
    records = [item for item in _STORE.get_audit_records(days) if item.get("client_id") == client_id]
    status_counter = Counter(item.get("status", "unknown") for item in records)
    tool_counter = Counter(item.get("tool_name", "") for item in records if item.get("tool_name"))
    latency_values = [int(item.get("latency_ms", 0) or 0) for item in records if int(item.get("latency_ms", 0) or 0) >= 0]

    return {
        "client_id": client_id,
        "period_days": days,
        "total_calls": len(records),
        "ok_calls": status_counter.get("ok", 0),
        "error_calls": status_counter.get("error", 0),
        "denied_calls": status_counter.get("denied", 0),
        "throttled_calls": status_counter.get("throttled", 0),
        "latency_p50_ms": _latency_percentile(latency_values, 50),
        "latency_p95_ms": _latency_percentile(latency_values, 95),
        "top_tools": [{"tool_name": name, "calls": calls} for name, calls in tool_counter.most_common(10)],
    }
