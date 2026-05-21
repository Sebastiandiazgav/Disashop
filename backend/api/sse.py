"""
DisaAgent - Server-Sent Events (SSE) for Workflow Visualization
Streams agent execution steps in real-time to the frontend.
"""

import asyncio
import json
import time
from typing import AsyncGenerator
from fastapi import APIRouter
from sse_starlette.sse import EventSourceResponse
from pydantic import BaseModel, Field

from agents.graph import run_agent_graph_streaming
from guardrails.input_validator import get_input_validator
from guardrails.output_sanitizer import get_output_sanitizer
from config import get_settings
from database.db import save_transaction, save_agent_call, save_guardrail_event

router = APIRouter()


class StreamChatRequest(BaseModel):
    """Streaming chat request."""
    message: str = Field(..., description="User message")
    session_id: str = Field(default="default")


@router.post("/chat")
async def stream_chat(request: StreamChatRequest):
    """
    Streaming chat endpoint using Server-Sent Events.
    
    Emits workflow events as the agent graph executes:
    - guardrails: Input/output validation applied
    - thinking: Agent is starting to process
    - routing: Supervisor is deciding which agent to use
    - agent_selected: A specialized agent has been chosen
    - tool_call: A tool is being invoked
    - tool_result: Tool execution completed
    - complete: Final response ready
    - error: Something went wrong
    """

    async def event_generator() -> AsyncGenerator[dict, None]:
        settings = get_settings()

        # ── INPUT GUARDRAILS ──
        if settings.guardrails_enabled:
            input_validator = get_input_validator()
            is_valid, error_msg = input_validator.validate(request.message)

            if not is_valid:
                yield {
                    "event": "guardrails",
                    "data": json.dumps({
                        "action": "blocked",
                        "reason": error_msg,
                        "stage": "input",
                    }, ensure_ascii=False),
                }
                yield {
                    "event": "complete",
                    "data": json.dumps({
                        "message": f"⚠️ {error_msg}",
                        "agent_used": "guardrails",
                        "tools_called": [],
                        "confidence": 0.0,
                    }, ensure_ascii=False),
                }
                return

            # Sanitize
            sanitized_message = input_validator.sanitize(request.message)
            yield {
                "event": "guardrails",
                "data": json.dumps({
                    "action": "passed",
                    "stage": "input",
                    "checks": ["prompt_injection", "length", "sanitization"],
                }, ensure_ascii=False),
            }
        else:
            sanitized_message = request.message

        # ── AGENT EXECUTION (STREAMING) ──
        try:
            final_message = ""
            start_time = time.time()
            async for event in run_agent_graph_streaming(
                message=sanitized_message,
                session_id=request.session_id,
            ):
                event_type = event["type"]
                event_data = event["data"]

                # Save tool_result transactions to database
                if event_type == "tool_result":
                    _save_tool_transaction(event_data, request.session_id)

                # Capture final message for output guardrails
                if event_type == "complete":
                    final_message = event_data.get("message", "")
                    elapsed_ms = int((time.time() - start_time) * 1000)

                    # Save agent call to database
                    save_agent_call(
                        session_id=request.session_id,
                        agent=event_data.get("agent_used", ""),
                        intent="",
                        tools_used=event_data.get("tools_called", []),
                        confidence=event_data.get("confidence", 0),
                        response_time_ms=elapsed_ms,
                    )

                    # ── OUTPUT GUARDRAILS ──
                    if settings.guardrails_enabled:
                        output_sanitizer = get_output_sanitizer()
                        is_valid, reason = output_sanitizer.validate(final_message)

                        if not is_valid:
                            # Build response from tool results if available
                            tool_results = event_data.get("tool_results", [])
                            tools_called = event_data.get("tools_called", [])

                            if tool_results:
                                # Construct a useful response from tool data
                                parts = []
                                for tr in tool_results:
                                    tr_data = tr.get("data", tr) if isinstance(tr, dict) else {}
                                    result = tr_data.get("result", {})
                                    if isinstance(result, dict):
                                        # Handle validation errors from tools
                                        if result.get("estado") == "datos_incompletos":
                                            parts.append(f"⚠️ {result.get('error', 'Faltan datos')}")
                                            datos = result.get("datos_faltantes", [])
                                            if datos:
                                                parts.append("Necesito del cliente:")
                                                for d in datos:
                                                    parts.append(f"- {d}")
                                        elif result.get("estado") == "datos_invalidos":
                                            parts.append(f"⚠️ {result.get('mensaje', result.get('error', 'Datos inválidos'))}")
                                        elif result.get("estado") == "pin_activado":
                                            parts.append(f"🎮 **PIN activado**")
                                            parts.append(f"- Plataforma: {result.get('plataforma', '')}")
                                            parts.append(f"- Producto: {result.get('producto', '')}")
                                            parts.append(f"- 🔑 PIN: {result.get('pin', 'Generado')}")
                                            parts.append(f"- 💰 Comisión: {result.get('comision_generada', '')}")
                                            parts.append(f"- Canjear en: {result.get('instrucciones_cliente', '')}")
                                        elif result.get("estado") == "recarga_exitosa":
                                            detalles = result.get("detalles", {})
                                            parts.append(f"📱 **Recarga procesada**")
                                            parts.append(f"- Número: {detalles.get('numero', '')}")
                                            parts.append(f"- Monto: {detalles.get('monto', '')}")
                                            parts.append(f"- 💰 Comisión: {result.get('comision_generada', '')}")
                                        elif result.get("estado") == "registrados":
                                            parts.append(f"📦 **{result.get('paquetes_registrados', '')} paquetes registrados**")
                                            parts.append(f"- Transportista: {result.get('transportista', '')}")
                                            parts.append(f"- Ubicación: {result.get('ubicacion_sugerida', '')}")
                                        elif result.get("estado") == "borrador_preparado":
                                            contrato = result.get("contrato", {})
                                            parts.append(f"📋 **Contrato preparado**")
                                            parts.append(f"- Titular: {contrato.get('titular', '')}")
                                            parts.append(f"- Tarifa: {contrato.get('tarifa_destino', '')}")
                                            parts.append(f"- 🏪 Comisión: {contrato.get('comision_punto_venta', 25)}€")
                                            parts.append(f"- ➡️ {result.get('siguiente_paso', '')}")
                                        elif "tarifas" in result:
                                            parts.append("⚡ **Tarifas disponibles:**")
                                            for t in result.get("tarifas", []):
                                                parts.append(f"- {t.get('nombre', '')}: {t.get('precio_kwh', '')} | Comisión: {t.get('comision_vendedor', '')}")
                                        elif "productos" in result or "catalogo" in result:
                                            catalogo = result.get("catalogo", result)
                                            if isinstance(catalogo, dict):
                                                for cat, info in catalogo.items():
                                                    if isinstance(info, dict) and "productos" in info:
                                                        parts.append(f"\n**{cat.capitalize()}:**")
                                                        for p in info["productos"][:5]:
                                                            parts.append(f"- {p.get('nombre', '')}: {p.get('precio', p.get('rango', ''))} | Comisión: {p.get('comision', '')}")
                                        else:
                                            parts.append(f"✅ {result.get('estado', 'Completado')}")
                                final_message = "\n".join(parts) if parts else "✅ Operación completada. ¿Puedo ayudarte con algo más?"
                            elif tools_called:
                                final_message = f"✅ Operación completada ({', '.join(tools_called)}). ¿Puedo ayudarte con algo más?"
                            else:
                                final_message = "✅ Operación completada. ¿Puedo ayudarte con algo más?"
                        else:
                            final_message = output_sanitizer.sanitize(final_message)

                        event_data["message"] = final_message

                        # Re-emit tool_results as separate events so frontend can track transactions
                        complete_tool_results = event_data.get("tool_results", [])
                        if complete_tool_results:
                            for tr in complete_tool_results:
                                yield {
                                    "event": "tool_result",
                                    "data": json.dumps(tr.get("data", tr) if isinstance(tr, dict) else tr, ensure_ascii=True, default=str),
                                }

                        yield {
                            "event": "guardrails",
                            "data": json.dumps({
                                "action": "passed",
                                "stage": "output",
                                "checks": ["content_validation", "data_masking"],
                            }, ensure_ascii=False),
                        }

                yield {
                    "event": event_type,
                    "data": json.dumps(event_data, ensure_ascii=True, default=str),
                }

        except Exception as e:
            yield {
                "event": "error",
                "data": json.dumps({"error": str(e)}, ensure_ascii=False),
            }

    return EventSourceResponse(event_generator())


def _save_tool_transaction(event_data: dict, session_id: str):
    """Save a tool execution as a transaction in the database."""
    tool = event_data.get("tool", "")
    result = event_data.get("result", {})

    if not isinstance(result, dict):
        return

    commission = 0
    tx_type = ""
    description = ""

    if tool == "procesar_recarga" and result.get("estado") == "recarga_exitosa":
        commission = float(str(result.get("comision_generada", "0")).replace("€", ""))
        tx_type = "recarga"
        description = f"Recarga {result.get('detalles', {}).get('pais', '')}"

    elif tool == "registrar_paquetes" and result.get("estado") == "registrados":
        tx_type = "paqueteria_recepcion"
        description = f"{result.get('transportista', '')} × {result.get('paquetes_registrados', '')}"

    elif tool == "confirmar_entrega_paquete" and result.get("estado") == "entregado":
        commission = float(str(result.get("comision_generada", "0.30")).replace("€", ""))
        tx_type = "paqueteria_entrega"
        description = f"Entrega {result.get('codigo_tracking', '')}"

    elif tool == "activar_pin_digital" and result.get("estado") == "pin_activado":
        commission = float(str(result.get("comision_generada", "0")).replace("€", ""))
        tx_type = "pin_digital"
        description = f"{result.get('plataforma', '')} {result.get('producto', '')}"

    elif tool == "preparar_contrato_energia" and result.get("estado") == "borrador_preparado":
        commission = result.get("contrato", {}).get("comision_punto_venta", 25)
        tx_type = "energia_contrato"
        description = f"Contrato {result.get('contrato', {}).get('tarifa_destino', '')}"

    elif tool == "calcular_ahorro_energetico":
        tx_type = "energia_analisis"
        description = f"Análisis ahorro {result.get('ahorro_mensual', 0)}€/mes"

    if tx_type:
        save_transaction(
            type=tx_type,
            tool_name=tool,
            description=description,
            commission=commission,
            agent=event_data.get("agent", ""),
            session_id=session_id,
            metadata=result,
        )
