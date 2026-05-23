"""
Focused tests for MCP robustness and observability persistence.
"""

from mcp_servers.client import get_mcp_client
from database.db import save_agent_call, save_transaction, get_analytics_summary


class TestMCPClient:
    def test_unknown_tool_returns_structured_error(self):
        client = get_mcp_client()
        result = __import__("asyncio").run(client.call_tool("tool_inexistente", {}))
        assert result["is_error"] is True
        assert "available_tools" in result


class TestAnalyticsObservability:
    def test_save_agent_call_accepts_trace_id(self):
        save_agent_call(
            session_id="test-trace-session",
            trace_id="trace-test-123",
            agent="soporte",
            intent="prueba",
            tools_used=["consultar_catalogo_productos"],
            confidence=0.9,
            response_time_ms=120,
        )

    def test_summary_includes_mcp_and_fallback_metrics(self):
        save_transaction(
            type="energia_analisis",
            tool_name="calcular_ahorro_energetico",
            description="test mcp",
            commission=0,
            session_id="test-metrics",
            transport="mcp",
            metadata={"ok": True},
        )
        save_transaction(
            type="energia_analisis",
            tool_name="calcular_ahorro_energetico",
            description="test fallback",
            commission=0,
            session_id="test-metrics",
            transport="fallback_direct",
            metadata={"ok": True},
        )

        summary = get_analytics_summary(days=1)
        assert "mcp_calls" in summary
        assert "fallback_calls" in summary
        assert summary["mcp_calls"] >= 1
        assert summary["fallback_calls"] >= 1
