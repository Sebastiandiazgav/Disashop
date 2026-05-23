"""
DisaAgent - Soporte Agent
Specialized agent for support, recharges, catalog queries, and RAG-based knowledge retrieval.
"""

from langchain_core.messages import SystemMessage, AIMessage, ToolMessage
from langchain_core.tools import tool
from langchain_aws import ChatBedrock
from typing import Optional
from config import get_settings
from agents.state import AgentState
from agents.token_utils import compact_messages, compact_tool_result_for_llm
from mcp_servers.client import get_mcp_client
from guardrails.input_validator import get_transaction_validator
from database.reference_data import get_reference_dataset

# ============================================
# TOOLS - Support & Catalog Vertical
# ============================================

@tool
def procesar_recarga(
    monto: float,
    pais: str,
    numero_telefono: str,
    operador: Optional[str] = None,
) -> dict:
    """
    Procesa una recarga telefónica nacional o internacional.
    
    Args:
        monto: Cantidad en euros a recargar
        pais: País destino (españa, ecuador, peru, colombia, rep_dominicana)
        numero_telefono: Número de teléfono destino
        operador: Operador telefónico (opcional, se detecta automáticamente)
    
    Returns:
        Confirmación de recarga procesada
    """
    validator = get_transaction_validator()
    is_amount_valid, amount_error = validator.validate_recharge_amount(monto)
    if not is_amount_valid:
        return {
            "estado": "datos_invalidos",
            "error": amount_error,
            "mensaje": "Verifica el monto e inténtalo de nuevo.",
        }

    is_phone_valid, phone_error = validator.validate_phone_number(numero_telefono)
    if not is_phone_valid:
        return {
            "estado": "datos_invalidos",
            "error": phone_error,
            "mensaje": "El número debe tener formato internacional o nacional válido.",
        }

    operadores_default = {
        "españa": ["Movistar", "Vodafone", "Orange", "Yoigo"],
        "ecuador": ["Claro", "Movistar", "CNT"],
        "peru": ["Claro", "Movistar", "Entel", "Bitel"],
        "colombia": ["Claro", "Movistar", "Tigo"],
        "rep_dominicana": ["Claro", "Altice", "Viva"],
    }
    operadores = get_reference_dataset("soporte_operadores_por_pais", operadores_default)

    pais_lower = pais.lower().replace("república ", "rep_")
    operador_detectado = operador or (operadores.get(pais_lower, ["Operador"])[0])

    # Comisión varía por tipo
    es_internacional = pais_lower != "españa"
    comision = monto * 0.08 if es_internacional else monto * 0.05

    return {
        "estado": "recarga_exitosa",
        "detalles": {
            "numero": numero_telefono,
            "pais": pais,
            "operador": operador_detectado,
            "monto": f"{monto}€",
            "tipo": "internacional" if es_internacional else "nacional",
        },
        "comision_generada": f"{round(comision, 2)}€",
        "saldo_aplicado": "Inmediato (máx. 5 minutos)",
        "ticket": f"REC-{pais[:3].upper()}-2026051800{hash(numero_telefono) % 1000:03d}",
        "nota": "Recarga procesada correctamente. El cliente recibirá SMS de confirmación.",
    }


@tool
def activar_pin_digital(
    plataforma: str,
    producto: str,
    valor: Optional[float] = None,
) -> dict:
    """
    Activa un PIN digital para plataformas de entretenimiento o servicios.
    
    Args:
        plataforma: Plataforma (netflix, playstation, spotify, xbox, steam, etc.)
        producto: Tipo de producto (suscripcion_mensual, tarjeta_regalo, credito)
        valor: Valor en euros (si aplica)
    
    Returns:
        PIN activado con código para el cliente
    """
    import random
    import string

    catalogo_default = {
        "netflix": {"productos": ["Estándar 1 mes", "Premium 1 mes"], "comision": 1.50},
        "playstation": {"productos": ["PS Plus 1 mes", "Tarjeta 25€", "Tarjeta 50€"], "comision": 2.00},
        "spotify": {"productos": ["Premium 1 mes", "Familiar 1 mes"], "comision": 1.00},
        "xbox": {"productos": ["Game Pass 1 mes", "Tarjeta 25€"], "comision": 1.50},
        "steam": {"productos": ["Tarjeta 20€", "Tarjeta 50€"], "comision": 2.50},
    }
    catalogo = get_reference_dataset("soporte_catalogo_pines", catalogo_default)

    info = catalogo.get(plataforma.lower(), {"productos": [producto], "comision": 1.00})

    # Generar PIN simulado
    pin_code = ''.join(random.choices(string.ascii_uppercase + string.digits, k=16))
    pin_formatted = '-'.join([pin_code[i:i+4] for i in range(0, 16, 4)])

    return {
        "estado": "pin_activado",
        "plataforma": plataforma.capitalize(),
        "producto": producto,
        "pin": pin_formatted,
        "valor": f"{valor}€" if valor else "Según producto",
        "comision_generada": f"{info['comision']}€",
        "instrucciones_cliente": f"Canjear en {plataforma}.com/redeem o en la app",
        "validez": "12 meses desde activación",
        "ticket": f"PIN-{plataforma[:3].upper()}-{random.randint(10000, 99999)}",
    }


@tool
def buscar_en_manuales(pregunta: str) -> dict:
    """
    Busca información en la base de conocimiento de manuales operativos de Disashop.
    Utiliza RAG (Retrieval Augmented Generation) con Pinecone.
    
    Args:
        pregunta: Pregunta del tendero sobre procedimientos, productos o incidencias
    
    Returns:
        Información relevante extraída de los manuales internos
    """
    import asyncio
    from rag.retriever import get_vectorstore

    try:
        vectorstore = get_vectorstore()
        # Perform similarity search
        results = vectorstore.similarity_search_with_score(
            query=pregunta,
            k=3,
        )

        if not results:
            return {
                "encontrado": False,
                "respuesta": (
                    "No encontré información específica sobre esa consulta en los manuales. "
                    "Te recomiendo:\n"
                    "1. Consultar el menú de ayuda del Smart POS\n"
                    "2. Llamar a soporte: 981 055 210\n"
                    "3. Email: soporte@disashop.com"
                ),
                "fuente": "Sistema de soporte general",
                "relevancia": 0.3,
            }

        # Format results from Pinecone with bounded payload for token efficiency
        best_doc, best_score = results[0]
        snippets = [doc.page_content[:800] for doc, score in results]
        all_content = "\n\n---\n\n".join(snippets)[:1800]

        return {
            "encontrado": True,
            "respuesta": all_content,
            "fuente": best_doc.metadata.get("source", "Manuales Disashop"),
            "relevancia": round(float(best_score), 4) if best_score <= 1 else round(1.0 / (1.0 + best_score), 4),
            "num_resultados": len(results),
        }

    except Exception as e:
        # Fallback to basic keyword matching if Pinecone fails
        return _fallback_search(pregunta, str(e))


def _fallback_search(pregunta: str, error: str = "") -> dict:
    """Fallback search when Pinecone is unavailable."""
    return {
        "encontrado": False,
        "respuesta": (
            "No pude acceder a la base de conocimiento en este momento. "
            "Te recomiendo:\n"
            "1. Consultar el menú de ayuda del Smart POS\n"
            "2. Llamar a soporte: 981 055 210\n"
            "3. Email: soporte@disashop.com"
        ),
        "fuente": "Sistema de soporte general (fallback)",
        "relevancia": 0.0,
        "error": error if error else None,
    }


@tool
def consultar_catalogo_productos(categoria: Optional[str] = None) -> dict:
    """
    Consulta el catálogo de productos digitales disponibles.
    
    Args:
        categoria: Filtrar por categoría (recargas, pines, entretenimiento, gaming)
    
    Returns:
        Catálogo de productos disponibles con precios y comisiones
    """
    catalogo_default = {
        "recargas": {
            "productos": [
                {"nombre": "Recarga Nacional", "rango": "5€ - 50€", "comision": "5%"},
                {"nombre": "Recarga Internacional", "rango": "5€ - 50€", "comision": "8%"},
                {"nombre": "Bono de Datos", "rango": "10€ - 30€", "comision": "6%"},
                {"nombre": "Activación SIM", "precio": "10€", "comision": "3€ fijo"},
            ],
        },
        "entretenimiento": {
            "productos": [
                {"nombre": "Netflix Estándar", "precio": "12.99€", "comision": "1.50€"},
                {"nombre": "Netflix Premium", "precio": "17.99€", "comision": "2.00€"},
                {"nombre": "Spotify Premium", "precio": "10.99€", "comision": "1.00€"},
                {"nombre": "Disney+ Mensual", "precio": "8.99€", "comision": "1.00€"},
            ],
        },
        "gaming": {
            "productos": [
                {"nombre": "PlayStation Plus", "precio": "8.99€/mes", "comision": "1.50€"},
                {"nombre": "Xbox Game Pass", "precio": "9.99€/mes", "comision": "1.50€"},
                {"nombre": "Steam Wallet 20€", "precio": "20€", "comision": "2.00€"},
                {"nombre": "Steam Wallet 50€", "precio": "50€", "comision": "2.50€"},
                {"nombre": "Nintendo eShop 25€", "precio": "25€", "comision": "1.50€"},
            ],
        },
    }
    catalogo = get_reference_dataset("soporte_catalogo_productos", catalogo_default)

    if categoria and categoria.lower() in catalogo:
        return {"categoria": categoria, **catalogo[categoria.lower()]}

    return {
        "categorias_disponibles": list(catalogo.keys()),
        "total_productos": sum(len(v["productos"]) for v in catalogo.values()),
        "catalogo": catalogo,
        "nota": "Más de 500 productos disponibles. Usa categoría para filtrar.",
    }


from agents.prompts import get_soporte_prompt

# ============================================
# AGENT DEFINITION
# ============================================

SOPORTE_TOOLS = [
    procesar_recarga,
    activar_pin_digital,
    buscar_en_manuales,
    consultar_catalogo_productos,
]


def get_soporte_llm():
    """Get LLM configured for support agent."""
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


async def soporte_node(state: AgentState) -> AgentState:
    """
    Support agent node - handles recharges, PINs, catalog queries, and RAG-based support.
    Uses full conversation history for context.
    """
    llm = get_soporte_llm()
    settings = get_settings()
    llm_with_tools = llm.bind_tools(SOPORTE_TOOLS)

    workflow_events = state.get("workflow_events", [])
    tools_called = state.get("tools_called", [])

    workflow_events.append({
        "type": "agent_selected",
        "data": {"agent": "soporte", "status": "processing"},
    })

    system_rules = (
        "IMPORTANTE: No uses etiquetas <think>. Responde directo. "
        "Para recargas usa procesar_recarga; para PIN usa activar_pin_digital; "
        "para procedimientos usa buscar_en_manuales; no simules resultados."
    )
    messages = [SystemMessage(content=get_soporte_prompt() + "\n\n" + system_rules)]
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
            "tags": ["disaagent", "agent", "soporte"],
            "metadata": {
                "trace_id": state.get("trace_id", ""),
                "session_id": state.get("session_id", ""),
                "node": "soporte",
                "intent": state.get("intent", ""),
            },
        },
    )

    # Check if tools were called
    if response.tool_calls:
        tool_results = []
        tool_map = {t.name: t for t in SOPORTE_TOOLS}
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
                "tags": ["disaagent", "agent", "soporte", "tool-response"],
                "metadata": {
                    "trace_id": state.get("trace_id", ""),
                    "session_id": state.get("session_id", ""),
                    "node": "soporte",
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
        "data": {"agent": "soporte", "status": "completed"},
    })

    return {
        **state,
        "final_response": response_text,
        "tools_called": tools_called,
        "workflow_events": workflow_events,
        "messages": state["messages"] + [AIMessage(content=response_text)],
    }
