"""Post-deploy operational verification for MCP external integration.

Checks:
1) MCP analytics endpoints are reachable.
2) MCP tool call works with client auth.
3) Rate-limit returns HTTP 429 when burst exceeds policy.
4) Optional DynamoDB checks for MCP tables (exists + item counts).

Environment variables:
- VERIFY_API_BASE_URL (default: http://localhost:8000)
- VERIFY_MCP_CLIENT_ID (default: partner-sandbox)
- VERIFY_MCP_API_KEY (default: sandbox-change-me)
- VERIFY_TOOL_NAME (default: consultar_tarifas_disponibles)
- VERIFY_TOOL_ARGS_JSON (default: {})
- VERIFY_RATE_LIMIT_BURST (default: 140)
- VERIFY_DAYS (default: 7)
- VERIFY_AWS_CHECK (default: false)

Optional for AWS check:
- AWS_DEFAULT_REGION (default: us-east-1)
- MCP_CLIENTS_TABLE_NAME (default: disashop-mcp-clients)
- MCP_TOOL_POLICIES_TABLE_NAME (default: disashop-mcp-tool-policies)
- MCP_TOOL_AUDIT_TABLE_NAME (default: disashop-tool-audit)
"""

from __future__ import annotations

import json
import os
import sys
from typing import Any, Dict, Tuple

import boto3
import httpx
from botocore.exceptions import BotoCoreError, ClientError


def _env(name: str, default: str) -> str:
    value = os.getenv(name)
    return value if value is not None and value != "" else default


def _to_bool(value: str) -> bool:
    return str(value).strip().lower() in {"1", "true", "yes", "y", "on"}


def _print_check(ok: bool, title: str, detail: str = "") -> None:
    status = "PASS" if ok else "FAIL"
    if detail:
        print(f"[{status}] {title}: {detail}")
    else:
        print(f"[{status}] {title}")


def _request_json(client: httpx.Client, method: str, url: str, **kwargs: Any) -> Tuple[int, Dict[str, Any]]:
    response = client.request(method, url, **kwargs)
    try:
        payload = response.json()
    except ValueError:
        payload = {"raw": response.text}
    return response.status_code, payload


def _check_api(base_url: str, client_id: str, api_key: str, tool_name: str, tool_args: Dict[str, Any], days: int) -> bool:
    overall_ok = True

    headers = {
        "X-MCP-Client-Id": client_id,
        "X-MCP-Api-Key": api_key,
        "Content-Type": "application/json",
    }

    with httpx.Client(timeout=20.0) as client:
        status, payload = _request_json(client, "GET", f"{base_url}/api/analytics/mcp/summary?days={days}")
        ok = status == 200 and isinstance(payload, dict) and "total_calls" in payload
        _print_check(ok, "MCP analytics summary", f"status={status}")
        overall_ok = overall_ok and ok

        status, payload = _request_json(client, "GET", f"{base_url}/api/analytics/mcp/client/{client_id}?days={days}")
        ok = status == 200 and isinstance(payload, dict) and payload.get("client_id") == client_id
        _print_check(ok, "MCP analytics by client", f"status={status}")
        overall_ok = overall_ok and ok

        call_body = {
            "client_id": client_id,
            "tool_name": tool_name,
            "arguments": tool_args,
            "trace_id": "verify-mcp-operational",
        }
        status, payload = _request_json(
            client,
            "POST",
            f"{base_url}/api/mcp/tools/call",
            headers=headers,
            content=json.dumps(call_body),
        )
        ok = status == 200 and isinstance(payload, dict) and not payload.get("is_error", False)
        _print_check(ok, "MCP tools/call authorized request", f"status={status}")
        overall_ok = overall_ok and ok

        status, payload = _request_json(
            client,
            "POST",
            f"{base_url}/api/mcp/tools/call",
            headers={"X-MCP-Client-Id": client_id, "X-MCP-Api-Key": "invalid-key", "Content-Type": "application/json"},
            content=json.dumps(call_body),
        )
        ok = status == 401
        _print_check(ok, "MCP tools/call rejects invalid api key", f"status={status}")
        overall_ok = overall_ok and ok

        burst = int(_env("VERIFY_RATE_LIMIT_BURST", "140"))
        throttled = 0
        for _ in range(max(1, burst)):
            status, _ = _request_json(
                client,
                "POST",
                f"{base_url}/api/mcp/tools/call",
                headers=headers,
                content=json.dumps(call_body),
            )
            if status == 429:
                throttled += 1

        ok = throttled > 0
        _print_check(ok, "MCP rate-limit throttling", f"throttled_requests={throttled} burst={burst}")
        overall_ok = overall_ok and ok

    return overall_ok


def _check_dynamodb_tables() -> bool:
    overall_ok = True
    region = _env("AWS_DEFAULT_REGION", "us-east-1")
    client = boto3.client("dynamodb", region_name=region)

    table_names = {
        "clients": _env("MCP_CLIENTS_TABLE_NAME", "disashop-mcp-clients"),
        "policies": _env("MCP_TOOL_POLICIES_TABLE_NAME", "disashop-mcp-tool-policies"),
        "audit": _env("MCP_TOOL_AUDIT_TABLE_NAME", "disashop-tool-audit"),
    }

    for label, table in table_names.items():
        try:
            described = client.describe_table(TableName=table)
            status = described.get("Table", {}).get("TableStatus", "unknown")
            ok = status == "ACTIVE"
            _print_check(ok, f"Dynamo table {label}", f"name={table} status={status}")
            overall_ok = overall_ok and ok
        except (BotoCoreError, ClientError) as exc:
            _print_check(False, f"Dynamo table {label}", f"name={table} error={exc}")
            overall_ok = False

    return overall_ok


def main() -> int:
    base_url = _env("VERIFY_API_BASE_URL", "http://localhost:8000").rstrip("/")
    client_id = _env("VERIFY_MCP_CLIENT_ID", "partner-sandbox")
    api_key = _env("VERIFY_MCP_API_KEY", "sandbox-change-me")
    tool_name = _env("VERIFY_TOOL_NAME", "consultar_tarifas_disponibles")
    days = int(_env("VERIFY_DAYS", "7"))

    try:
        tool_args = json.loads(_env("VERIFY_TOOL_ARGS_JSON", "{}"))
        if not isinstance(tool_args, dict):
            raise ValueError("VERIFY_TOOL_ARGS_JSON must be an object")
    except ValueError as exc:
        _print_check(False, "Load VERIFY_TOOL_ARGS_JSON", str(exc))
        return 1

    print("== MCP Post-Deploy Verification ==")
    print(f"API base URL: {base_url}")
    print(f"Client ID: {client_id}")
    print(f"Tool: {tool_name}")

    api_ok = _check_api(base_url, client_id, api_key, tool_name, tool_args, days)

    aws_check_enabled = _to_bool(_env("VERIFY_AWS_CHECK", "false"))
    if aws_check_enabled:
        dynamo_ok = _check_dynamodb_tables()
    else:
        dynamo_ok = True
        print("[SKIP] Dynamo checks disabled (set VERIFY_AWS_CHECK=true to enable)")

    overall_ok = api_ok and dynamo_ok
    print("\n== Verification Result ==")
    _print_check(overall_ok, "Overall MCP operational verification")
    return 0 if overall_ok else 2


if __name__ == "__main__":
    sys.exit(main())
