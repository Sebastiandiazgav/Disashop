"""
DisaAgent - Logística Agent
Specialized agent for package management: Amazon Hub, GLS, deliveries, returns.
"""

from langchain_core.messages import SystemMessage, AIMessage, ToolMessage
from langchain_core.tools import tool
from langchain_aws import ChatBedrock
from typing import Optional, List
from datetime import datetime
from config import get_settings
from agents.state import AgentState
from agents.token_utils import compact_messages, compact_tool_result_for_llm
from mcp_servers.client import get_mcp_client
from database.reference_data import get_reference_dataset

# ============================================
# TOOLS - Logistics Vertical
# ============================================

@tool
def registrar_paquetes(
    transportista: str,
    cantidad: int,
    codigos_tracking: Optional[List[str]] = None,
) -> dict:
    """
    Registra la recepción de paquetes de un transportista en el punto de venta.
    Activa el modo de escaneo masivo para procesar múltiples bultos.
    
    Args:
        transportista: Nombre del transportista (Amazon, GLS, SEUR, etc.)
        cantidad: Número de paquetes a registrar
        codigos_tracking: Lista opcional de códigos de seguimiento
    
    Returns:
        Confirmación de registro con instrucciones de almacenamiento
    """
    # Generar códigos si no se proporcionan
    if not codigos_tracking:
        codigos_tracking = [
            f"{transportista[:3].upper()}-{datetime.now().strftime('%Y%m%d')}-{str(i).zfill(4)}"
            for i in range(1, cantidad + 1)
        ]

    comisiones_default = {
        "amazon": 0.30,
        "default": 0.25,
    }
    comisiones = get_reference_dataset("logistica_comision_por_transportista", comisiones_default)
    comision_por_paquete = comisiones.get(transportista.lower(), comisiones.get("default", 0.25))
    comision_total = comision_por_paquete * cantidad

    return {
        "estado": "registrados",
        "transportista": transportista,
        "paquetes_registrados": cantidad,
        "codigos": codigos_tracking[:5],  # Mostrar máximo 5
        "comision_por_paquete": f"{comision_por_paquete}€",
        "comision_total": f"{comision_total}€",
        "ubicacion_sugerida": f"Estantería {chr(65 + (cantidad % 4))}, zona {transportista[:3].upper()}",
        "plazo_recogida": "7 días naturales",
        "siguiente_paso": "Escanear código de barras de cada paquete con el Smart POS",
        "nota": f"Recuerda: los paquetes no recogidos en 7 días se devuelven automáticamente",
    }


@tool
def confirmar_entrega_paquete(
    codigo_tracking: str,
    metodo_verificacion: str = "pin",
    codigo_verificacion: Optional[str] = None,
) -> dict:
    """
    Confirma la entrega de un paquete al cliente final.
    Verifica identidad mediante PIN o DNI.
    
    Args:
        codigo_tracking: Código de seguimiento del paquete
        metodo_verificacion: Método de verificación (pin, dni, dni_digital)
        codigo_verificacion: PIN o últimos 4 dígitos del DNI
    
    Returns:
        Confirmación de entrega exitosa
    """
    return {
        "estado": "entregado",
        "codigo_tracking": codigo_tracking,
        "verificacion": {
            "metodo": metodo_verificacion,
            "resultado": "verificado_ok",
        },
        "timestamp": datetime.now().isoformat(),
        "comision_generada": "0.30€",
        "mensaje_cliente": "Paquete entregado correctamente. ¡Gracias por usar nuestro servicio!",
        "siguiente_paso": "El sistema notificará automáticamente al transportista",
    }


@tool
def consultar_estado_paquete(codigo_tracking: str) -> dict:
    """
    Consulta el estado actual de un paquete en el sistema.
    
    Args:
        codigo_tracking: Código de seguimiento del paquete
    
    Returns:
        Estado actual del paquete con historial
    """
    # Simulación de estados
    return {
        "codigo_tracking": codigo_tracking,
        "estado_actual": "en_punto_de_venta",
        "transportista": "Amazon",
        "fecha_recepcion": "2026-05-17T09:30:00",
        "dias_en_tienda": 1,
        "plazo_restante": "6 días",
        "destinatario": "Cliente ***4521",
        "historial": [
            {"fecha": "2026-05-16", "evento": "Enviado desde almacén"},
            {"fecha": "2026-05-17", "evento": "Recibido en punto de venta"},
            {"fecha": "2026-05-18", "evento": "Esperando recogida"},
        ],
    }


@tool
def gestionar_devolucion(
    codigo_tracking: str,
    motivo: str = "no_recogido",
) -> dict:
    """
    Gestiona la devolución de un paquete al transportista.
    
    Args:
        codigo_tracking: Código de seguimiento del paquete
        motivo: Motivo de devolución (no_recogido, rechazado, dañado)
    
    Returns:
        Confirmación de devolución programada
    """
    return {
        "estado": "devolucion_programada",
        "codigo_tracking": codigo_tracking,
        "motivo": motivo,
        "recogida_programada": "Próximo paso del transportista (24-48h)",
        "instrucciones": [
            "Mantener el paquete en zona de devoluciones",
            "Pegar etiqueta de devolución (imprimir desde Smart POS)",
            "Entregar al transportista en su próxima visita",
        ],
        "nota": "No se genera comisión por devoluciones, pero sí se registra la gestión",
    }


@tool
def listar_paquetes_pendientes() -> dict:
    """
    Lista todos los paquetes pendientes de recogida en el punto de venta.
    
    Returns:
        Lista de paquetes con sus estados y plazos
    """
    pendientes_default = {
        "total_pendientes": 8,
        "por_transportista": {
            "Amazon Hub": 5,
            "GLS": 2,
            "SEUR": 1,
        },
        "paquetes": [
            {"codigo": "AMZ-20260517-0001", "dias": 1, "estado": "esperando_recogida"},
            {"codigo": "AMZ-20260517-0002", "dias": 1, "estado": "esperando_recogida"},
            {"codigo": "AMZ-20260516-0003", "dias": 2, "estado": "esperando_recogida"},
            {"codigo": "GLS-20260515-0001", "dias": 3, "estado": "esperando_recogida"},
            {"codigo": "GLS-20260514-0002", "dias": 4, "estado": "urgente_recoger"},
        ],
        "alertas": [
            "⚠️ 1 paquete GLS lleva 4 días - contactar cliente",
            "📦 Capacidad de almacenamiento: 75% ocupada",
        ],
        "comision_acumulada_pendiente": "2.40€",
    }
    return get_reference_dataset("logistica_paquetes_pendientes", pendientes_default)


from agents.prompts import get_logistica_prompt

# ============================================
# AGENT DEFINITION
# ============================================

LOGISTICA_TOOLS = [
    registrar_paquetes,
    confirmar_entrega_paquete,
    consultar_estado_paquete,
    gestionar_devolucion,
    listar_paquetes_pendientes,
]


def get_logistica_llm():
    """Get LLM configured for logistics agent."""
    settings = get_settings()
    return ChatBedrock(
        model_id="amazon.nova-pro-v1:0",
        region_name=settings.aws_bedrock_region,
        credentials_profile_name=None,
        model_kwargs={
            "temperature": 0.2,
            "max_tokens": settings.agent_max_tokens,
        },
    )


async def logistica_node(state: AgentState) -> AgentState:
    """
    Logistics agent node - handles all package/delivery queries.
    Uses full conversation history for context.
    """
    llm = get_logistica_llm()
    settings = get_settings()
    llm_with_tools = llm.bind_tools(LOGISTICA_TOOLS)

    workflow_events = state.get("workflow_events", [])
    tools_called = state.get("tools_called", [])

    workflow_events.append({
        "type": "agent_selected",
        "data": {"agent": "logistica", "status": "processing"},
    })

    system_rules = (
        "IMPORTANTE: No uses etiquetas <think>. Responde directo. "
        "Si llegan paquetes usa registrar_paquetes. Si piden estado usa listar_paquetes_pendientes. "
        "No simules resultados sin ejecutar herramientas."
    )
    messages = [SystemMessage(content=get_logistica_prompt() + "\n\n" + system_rules)]
    messages.extend(
        compact_messages(
            state["messages"],
            max_messages=settings.agent_context_max_messages,
            max_chars_per_message=settings.agent_context_max_chars,
        )
    )

    response = await llm_with_tools.ainvoke(
        messages,
        config={
            "tags": ["disaagent", "agent", "logistica"],
            "metadata": {
                "trace_id": state.get("trace_id", ""),
                "session_id": state.get("session_id", ""),
                "node": "logistica",
                "intent": state.get("intent", ""),
            },
        },
    )

    # Check if tools were called
    if response.tool_calls:
        tool_results = []
        tool_map = {t.name: t for t in LOGISTICA_TOOLS}
        mcp_client = get_mcp_client()
        for tool_call in response.tool_calls:
            tool_name = tool_call["name"]
            tool_args = tool_call["args"]

            workflow_events.append({
                "type": "tool_call",
                "data": {"tool": tool_name, "args": tool_args},
            })

            mcp_result = await mcp_client.call_tool(tool_name, tool_args)
            if not mcp_result.get("is_error", False):
                result = mcp_result.get("content", {})
                tool_results.append({"tool": tool_name, "result": result, "tool_call_id": tool_call.get("id", "")})
                tools_called.append(tool_name)

                workflow_events.append({
                    "type": "tool_result",
                    "data": {
                        "tool": tool_name,
                        "result": result,
                        "transport": "mcp",
                        "server": mcp_result.get("server", ""),
                    },
                })
            elif tool_name in tool_map:
                result = tool_map[tool_name].invoke(tool_args)
                tool_results.append({"tool": tool_name, "result": result, "tool_call_id": tool_call.get("id", "")})
                tools_called.append(tool_name)

                workflow_events.append({
                    "type": "tool_result",
                    "data": {
                        "tool": tool_name,
                        "result": result,
                        "transport": "fallback_direct",
                        "mcp_error": mcp_result.get("content", mcp_result.get("error", "")),
                    },
                })

        # Second LLM call with tool results
        messages.append(response)
        for i, tr in enumerate(tool_results):
            tool_call_id = tr.get("tool_call_id") or (response.tool_calls[i]["id"] if i < len(response.tool_calls) else response.tool_calls[0]["id"])
            messages.append(ToolMessage(
                content=compact_tool_result_for_llm(
                    tr["result"],
                    max_chars=settings.agent_tool_result_max_chars,
                ),
                tool_call_id=tool_call_id,
            ))

        final_response = await llm.ainvoke(
            messages,
            config={
                "tags": ["disaagent", "agent", "logistica", "tool-response"],
                "metadata": {
                    "trace_id": state.get("trace_id", ""),
                    "session_id": state.get("session_id", ""),
                    "node": "logistica",
                    "intent": state.get("intent", ""),
                    "tools_called": tools_called,
                },
            },
        )
        response_text = final_response.content
    else:
        response_text = response.content

    workflow_events.append({
        "type": "response",
        "data": {"agent": "logistica", "status": "completed"},
    })

    return {
        **state,
        "final_response": response_text,
        "tools_called": tools_called,
        "workflow_events": workflow_events,
        "messages": state["messages"] + [AIMessage(content=response_text)],
    }
