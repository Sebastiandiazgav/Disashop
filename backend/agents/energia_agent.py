"""
DisaAgent - Energía Agent
Specialized agent for energy services: tariff comparison, savings calculation, contracts.
"""

from langchain_core.messages import SystemMessage, AIMessage
from langchain_core.messages import ToolMessage
from langchain_core.tools import tool
from langchain_aws import ChatBedrock
from typing import Optional
from config import get_settings
from agents.state import AgentState
from agents.token_utils import compact_messages, compact_tool_result_for_llm
from mcp_servers.client import get_mcp_client
from database.reference_data import get_reference_dataset

# ============================================
# TOOLS - Energy Vertical
# ============================================

@tool
def calcular_ahorro_energetico(consumo_kwh: float, tarifa_actual: str) -> dict:
    """
    Calcula el ahorro potencial comparando la tarifa actual del cliente
    con las mejores ofertas disponibles en el mercado.
    
    Args:
        consumo_kwh: Consumo mensual en kWh del cliente
        tarifa_actual: Tipo de tarifa actual (plana, indexada, discriminacion_horaria)
    
    Returns:
        Análisis de ahorro con recomendación de tarifa óptima
    """
    tarifas_mercado_default = {
        "EnergíaVerde Indexada": {"precio_kwh": 0.12, "fijo_mensual": 4.50},
        "LuzDirecta Plana": {"precio_kwh": 0.18, "fijo_mensual": 3.00},
        "PowerSave Discriminación": {"precio_kwh_punta": 0.22, "precio_kwh_valle": 0.08, "fijo_mensual": 5.00},
        "EcoEnergía Estable": {"precio_kwh": 0.15, "fijo_mensual": 3.50},
    }
    tarifas_mercado = get_reference_dataset("energia_tarifas_mercado", tarifas_mercado_default)

    precios_actuales_default = {
        "plana": 0.19,
        "indexada": 0.14,
        "discriminacion_horaria": 0.16,
    }
    precios_actuales = get_reference_dataset("energia_precios_actuales", precios_actuales_default)

    precio_actual = precios_actuales.get(tarifa_actual.lower(), 0.19)
    coste_actual = consumo_kwh * precio_actual + 4.00  # fijo estimado

    # Encontrar mejor tarifa
    mejor_tarifa = None
    mejor_coste = coste_actual
    for nombre, datos in tarifas_mercado.items():
        if "precio_kwh_punta" in datos:
            # Discriminación horaria: 60% punta, 40% valle
            coste = (consumo_kwh * 0.6 * datos["precio_kwh_punta"] +
                     consumo_kwh * 0.4 * datos["precio_kwh_valle"] +
                     datos["fijo_mensual"])
        else:
            coste = consumo_kwh * datos["precio_kwh"] + datos["fijo_mensual"]

        if coste < mejor_coste:
            mejor_coste = coste
            mejor_tarifa = nombre

    ahorro_mensual = coste_actual - mejor_coste
    ahorro_porcentaje = (ahorro_mensual / coste_actual) * 100 if coste_actual > 0 else 0

    return {
        "consumo_kwh": consumo_kwh,
        "tarifa_actual": tarifa_actual,
        "coste_actual_mensual": round(coste_actual, 2),
        "mejor_tarifa": mejor_tarifa or "La tarifa actual ya es óptima",
        "coste_nuevo_mensual": round(mejor_coste, 2),
        "ahorro_mensual": round(ahorro_mensual, 2),
        "ahorro_porcentaje": round(ahorro_porcentaje, 1),
        "ahorro_anual": round(ahorro_mensual * 12, 2),
        "recomendacion": f"Cambiar a {mejor_tarifa}" if mejor_tarifa else "Mantener tarifa actual",
    }


@tool
def preparar_contrato_energia(
    dni_cliente: str,
    nueva_tarifa: str,
    consumo_kwh: float,
    nombre_cliente: Optional[str] = None,
    telefono_cliente: Optional[str] = None,
    email_cliente: Optional[str] = None,
) -> dict:
    """
    Prepara un borrador de contrato para cambio de tarifa energética.
    REQUIERE datos reales del cliente: DNI, nombre y teléfono son OBLIGATORIOS.
    
    Args:
        dni_cliente: DNI/NIE del cliente (formato: 8 dígitos + letra, ej: 12345678A)
        nueva_tarifa: Nombre de la tarifa destino
        consumo_kwh: Consumo mensual estimado en kWh
        nombre_cliente: Nombre completo del titular (OBLIGATORIO)
        telefono_cliente: Teléfono de contacto del cliente (OBLIGATORIO)
        email_cliente: Email para enviar confirmación (opcional)
    
    Returns:
        Borrador de contrato o error si faltan datos obligatorios
    """
    # VALIDACIÓN: Rechazar si faltan datos obligatorios
    errores = []

    if not dni_cliente or len(dni_cliente) < 7:
        errores.append("DNI/NIE del cliente (formato: 12345678A)")

    if not nombre_cliente or len(nombre_cliente) < 3:
        errores.append("Nombre completo del titular")

    if not telefono_cliente or len(telefono_cliente) < 9:
        errores.append("Teléfono de contacto del cliente")

    if errores:
        return {
            "estado": "datos_incompletos",
            "error": "No puedo preparar el contrato sin los datos del cliente.",
            "datos_faltantes": errores,
            "mensaje": f"Por favor, solicita al cliente los siguientes datos: {', '.join(errores)}",
        }

    # Validación de DNI formato básico
    dni_limpio = dni_cliente.strip().upper()
    if not (len(dni_limpio) >= 8 and any(c.isdigit() for c in dni_limpio)):
        return {
            "estado": "datos_invalidos",
            "error": "El DNI proporcionado no tiene un formato válido.",
            "mensaje": "El DNI debe tener 8 dígitos y una letra (ej: 12345678A). Pide al cliente que lo verifique.",
        }

    return {
        "estado": "borrador_preparado",
        "contrato": {
            "titular": nombre_cliente,
            "dni": f"***{dni_limpio[-4:]}",
            "telefono": f"***{telefono_cliente[-4:]}",
            "email": email_cliente or "No proporcionado",
            "tarifa_destino": nueva_tarifa,
            "consumo_estimado_kwh": consumo_kwh,
            "fecha_efectiva": "Próximo ciclo de facturación",
            "comision_punto_venta": 25.00,
        },
        "siguiente_paso": "El cliente debe firmar en la pantalla del Smart POS para confirmar el cambio.",
        "nota": "El cambio se hará efectivo en el próximo ciclo de facturación (máx. 21 días)",
    }


@tool
def consultar_tarifas_disponibles() -> dict:
    """
    Consulta las tarifas energéticas disponibles actualmente en el sistema.
    
    Returns:
        Lista de tarifas con sus características principales
    """
    tarifas_default = {
        "tarifas": [
            {
                "nombre": "EnergíaVerde Indexada",
                "tipo": "indexada",
                "precio_kwh": "0.12€",
                "fijo_mensual": "4.50€",
                "ventaja": "Precio variable según mercado, ideal para consumos flexibles",
                "comision_vendedor": "25€",
            },
            {
                "nombre": "LuzDirecta Plana",
                "tipo": "plana",
                "precio_kwh": "0.18€",
                "fijo_mensual": "3.00€",
                "ventaja": "Precio fijo, sin sorpresas en la factura",
                "comision_vendedor": "20€",
            },
            {
                "nombre": "PowerSave Discriminación",
                "tipo": "discriminacion_horaria",
                "precio_kwh_punta": "0.22€",
                "precio_kwh_valle": "0.08€",
                "fijo_mensual": "5.00€",
                "ventaja": "Ideal para quienes concentran consumo en horario nocturno",
                "comision_vendedor": "30€",
            },
            {
                "nombre": "EcoEnergía Estable",
                "tipo": "plana",
                "precio_kwh": "0.15€",
                "fijo_mensual": "3.50€",
                "ventaja": "100% renovable, precio competitivo",
                "comision_vendedor": "22€",
            },
        ],
        "nota": "Comisiones sujetas a activación exitosa del contrato",
    }
    return get_reference_dataset("energia_tarifas_catalogo", tarifas_default)


from agents.prompts import get_energia_prompt

# ============================================
# AGENT DEFINITION
# ============================================

ENERGIA_TOOLS = [
    calcular_ahorro_energetico,
    preparar_contrato_energia,
    consultar_tarifas_disponibles,
]


def get_energia_llm():
    """Get LLM configured for energy agent."""
    settings = get_settings()
    return ChatBedrock(
        model_id="amazon.nova-pro-v1:0",
        region_name=settings.aws_bedrock_region,
        credentials_profile_name=None,
        model_kwargs={
            "temperature": 0.3,
            "max_tokens": settings.agent_max_tokens,
        },
    )


async def energia_node(state: AgentState) -> AgentState:
    """
    Energy agent node - handles all energy-related queries.
    Uses full conversation history for context.
    """
    llm = get_energia_llm()
    settings = get_settings()
    llm_with_tools = llm.bind_tools(ENERGIA_TOOLS)

    workflow_events = state.get("workflow_events", [])
    tools_called = state.get("tools_called", [])

    workflow_events.append({
        "type": "agent_selected",
        "data": {"agent": "energia", "status": "processing"},
    })

    system_rules = (
        "IMPORTANTE: No uses etiquetas <think>. Responde directo. "
        "Cuando haya consumo kWh debes ejecutar calcular_ahorro_energetico. "
        "Para contrato, solicita y valida nombre, DNI y telefono antes de preparar_contrato_energia."
    )
    messages = [SystemMessage(content=get_energia_prompt() + "\n\n" + system_rules)]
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
            "tags": ["disaagent", "agent", "energia"],
            "metadata": {
                "trace_id": state.get("trace_id", ""),
                "session_id": state.get("session_id", ""),
                "node": "energia",
                "intent": state.get("intent", ""),
            },
        },
    )

    # Check if tools were called
    if response.tool_calls:
        tool_results = []
        tool_map = {t.name: t for t in ENERGIA_TOOLS}
        mcp_client = get_mcp_client()
        for tool_call in response.tool_calls:
            tool_name = tool_call["name"]
            tool_args = tool_call["args"]

            # Execute the tool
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

        # Second LLM call with tool results to generate natural response
        messages.append(response)
        for tr in tool_results:
            messages.append(ToolMessage(
                content=compact_tool_result_for_llm(
                    tr["result"],
                    max_chars=settings.agent_tool_result_max_chars,
                ),
                tool_call_id=tr.get("tool_call_id") or response.tool_calls[0]["id"],
            ))

        final_response = await llm.ainvoke(
            messages,
            config={
                "tags": ["disaagent", "agent", "energia", "tool-response"],
                "metadata": {
                    "trace_id": state.get("trace_id", ""),
                    "session_id": state.get("session_id", ""),
                    "node": "energia",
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
        "data": {"agent": "energia", "status": "completed"},
    })

    return {
        **state,
        "final_response": response_text,
        "tools_called": tools_called,
        "workflow_events": workflow_events,
        "messages": state["messages"] + [AIMessage(content=response_text)],
    }
