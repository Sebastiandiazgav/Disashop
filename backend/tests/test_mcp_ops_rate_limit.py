"""Unit tests for MCP rate-limit and audit summary utilities."""

from database import mcp_ops


def test_rate_limit_blocks_when_threshold_reached(monkeypatch):
    store = mcp_ops._InMemoryMCPOpsStore()
    monkeypatch.setattr(mcp_ops, "_STORE", store)

    # Simulate two successful calls in the same minute.
    mcp_ops.save_mcp_tool_audit(
        client_id="partner-a",
        tool_name="consultar_tarifas_disponibles",
        status="ok",
        latency_ms=50,
        transport="mcp_stdio",
        server="disaagent-energia",
    )
    mcp_ops.save_mcp_tool_audit(
        client_id="partner-a",
        tool_name="consultar_tarifas_disponibles",
        status="ok",
        latency_ms=60,
        transport="mcp_stdio",
        server="disaagent-energia",
    )

    allowed, retry_after, current = mcp_ops.check_mcp_rate_limit("partner-a", limit_per_minute=2)

    assert allowed is False
    assert retry_after == 60
    assert current >= 2


def test_mcp_audit_summary_aggregates_status_and_latency(monkeypatch):
    store = mcp_ops._InMemoryMCPOpsStore()
    monkeypatch.setattr(mcp_ops, "_STORE", store)

    mcp_ops.save_mcp_tool_audit(
        client_id="partner-a",
        tool_name="consultar_tarifas_disponibles",
        status="ok",
        latency_ms=40,
        transport="mcp_stdio",
        server="disaagent-energia",
    )
    mcp_ops.save_mcp_tool_audit(
        client_id="partner-a",
        tool_name="consultar_tarifas_disponibles",
        status="error",
        latency_ms=140,
        transport="mcp_stdio",
        server="disaagent-energia",
        error="boom",
    )
    mcp_ops.save_mcp_tool_audit(
        client_id="partner-b",
        tool_name="procesar_recarga",
        status="throttled",
        latency_ms=0,
        transport="api",
        server="",
        error="rate_limit_exceeded",
    )

    summary = mcp_ops.get_mcp_audit_summary(days=1)

    assert summary["total_calls"] == 3
    assert summary["ok_calls"] == 1
    assert summary["error_calls"] == 1
    assert summary["throttled_calls"] == 1
    assert summary["latency_p95_ms"] >= summary["latency_p50_ms"]
    assert any(item["tool_name"] == "consultar_tarifas_disponibles" for item in summary["top_tools"])


def test_mcp_client_audit_summary_filters_by_client(monkeypatch):
    store = mcp_ops._InMemoryMCPOpsStore()
    monkeypatch.setattr(mcp_ops, "_STORE", store)

    mcp_ops.save_mcp_tool_audit(
        client_id="partner-a",
        tool_name="consultar_tarifas_disponibles",
        status="ok",
        latency_ms=25,
        transport="mcp_stdio",
        server="disaagent-energia",
    )
    mcp_ops.save_mcp_tool_audit(
        client_id="partner-b",
        tool_name="procesar_recarga",
        status="error",
        latency_ms=90,
        transport="mcp_stdio",
        server="disaagent-catalogo",
    )

    partner_a = mcp_ops.get_mcp_client_audit_summary("partner-a", days=1)
    partner_b = mcp_ops.get_mcp_client_audit_summary("partner-b", days=1)

    assert partner_a["total_calls"] == 1
    assert partner_a["ok_calls"] == 1
    assert partner_a["error_calls"] == 0
    assert partner_b["total_calls"] == 1
    assert partner_b["error_calls"] == 1
