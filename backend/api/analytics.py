"""
DisaAgent - Analytics API
Provides analytics data and AI-generated insights using Qwen 3.
"""

import json
from fastapi import APIRouter
from database.db import get_analytics_summary, get_transactions
from database.mcp_ops import get_mcp_audit_summary, get_mcp_client_audit_summary
from langchain_aws import ChatBedrock
from langchain_core.messages import SystemMessage, HumanMessage
from config import get_settings

router = APIRouter()


@router.get("/summary")
async def analytics_summary(days: int = 7):
    """Get analytics summary for the dashboard."""
    return get_analytics_summary(days)


@router.get("/transactions")
async def analytics_transactions(limit: int = 50, days: int = 7):
    """Get transaction history for analytics."""
    return {"transactions": get_transactions(limit, days)}


@router.get("/mcp/summary")
async def analytics_mcp_summary(days: int = 7):
    """Get aggregated MCP operational metrics for external integrations."""
    return get_mcp_audit_summary(days)


@router.get("/mcp/client/{client_id}")
async def analytics_mcp_client_summary(client_id: str, days: int = 7):
    """Get MCP operational metrics for a specific external client."""
    return get_mcp_client_audit_summary(client_id, days)


@router.get("/insights")
async def analytics_insights(days: int = 7):
    """
    Generate AI-powered insights using Qwen 3.
    Analyzes transaction data and generates:
    - Trends and patterns
    - Opportunities for the point of sale
    - Recommendations to increase commissions
    """
    summary = get_analytics_summary(days)

    # Use Qwen 3 for intelligent analysis
    settings = get_settings()
    llm = ChatBedrock(
        model_id="qwen.qwen3-32b-v1:0",
        region_name=settings.aws_bedrock_region,
        model_kwargs={"temperature": 0.4, "max_tokens": 1500},
    )

    analysis_prompt = f"""Eres un analista de negocio para un punto de venta Disashop. Analiza estos datos de los últimos {days} días y genera un informe ejecutivo.

DATOS:
- Transacciones totales: {summary['total_transactions']}
- Comisión total: {summary['total_commission']}€
- Por tipo: {json.dumps(summary['by_type'], ensure_ascii=False)}
- Uso de agentes: {json.dumps(summary['agent_usage'], ensure_ascii=False)}
- Intentos bloqueados por guardrails: {summary['guardrail_blocks']}
- Tendencia diaria: {json.dumps(summary['daily_trend'], ensure_ascii=False)}
- Top herramientas: {json.dumps(summary['top_tools'], ensure_ascii=False)}

Genera un análisis con estas secciones (en español, sin etiquetas <think>):
1. RESUMEN EJECUTIVO (2-3 líneas)
2. TENDENCIAS DETECTADAS (qué está creciendo/decreciendo)
3. OPORTUNIDADES (cómo puede el tendero ganar más comisiones)
4. RECOMENDACIONES (acciones concretas para la próxima semana)
5. ALERTAS (si hay algo preocupante)

Sé conciso, práctico y orientado a acción. Usa datos específicos del informe."""

    try:
        response = await llm.ainvoke([
            SystemMessage(content="Eres un analista de negocio experto en retail. Generas insights accionables."),
            HumanMessage(content=analysis_prompt),
        ])

        # Clean thinking tags
        import re
        content = re.sub(r'<think>.*?</think>', '', response.content, flags=re.DOTALL).strip()

        return {
            "insights": content,
            "data": summary,
            "generated_by": "agente_negocio",
            "period_days": days,
        }
    except Exception as e:
        return {
            "insights": f"No se pudo generar el análisis: {str(e)}",
            "data": summary,
            "generated_by": "error",
            "period_days": days,
        }
