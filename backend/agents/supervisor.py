"""
DisaAgent - Supervisor Agent (Router)
Routes incoming messages to the appropriate specialized agent.
"""

from langchain_core.messages import HumanMessage, SystemMessage
from langchain_aws import ChatBedrock
from config import get_settings
from agents.state import AgentState
from agents.prompts import get_supervisor_prompt

import json


def get_bedrock_llm():
    """Initialize AWS Bedrock LLM (Qwen 3 32B)."""
    settings = get_settings()
    return ChatBedrock(
        model_id="qwen.qwen3-32b-v1:0",
        region_name=settings.aws_bedrock_region,
        credentials_profile_name=None,
        model_kwargs={
            "temperature": 0.1,
            "max_tokens": settings.supervisor_max_tokens,
        },
    )


async def supervisor_node(state: AgentState) -> AgentState:
    """
    Supervisor node - analyzes intent and routes to specialized agent.
    Uses conversation history for contextual routing.
    """
    llm = get_bedrock_llm()
    settings = get_settings()

    # Get the last user message
    last_message = state["messages"][-1]

    # Build context from recent history for better routing
    history_context = ""
    if len(state["messages"]) > 1:
        window = max(1, settings.supervisor_history_max_messages + 1)
        recent = state["messages"][-window:]
        history_lines = []
        for msg in recent[:-1]:  # Exclude current message
            role = "Usuario" if msg.type == "human" else "Agente"
            history_lines.append(f"{role}: {str(msg.content)[: settings.supervisor_history_max_chars]}")
        if history_lines:
            history_context = "Historial reciente:\n" + "\n".join(history_lines) + "\n\n"

    routing_prompt = (
        "Eres el router del sistema DisaAgent. Clasifica el mensaje del tendero y responde SOLO con JSON.\n\n"
        "Agentes disponibles:\n"
        "- energia: TODO sobre electricidad, facturas de LUZ, kWh, tarifas eléctricas, ahorro energético, contratos de energía, comparador de luz, comercializadora eléctrica\n"
        "- logistica: paquetes, Amazon Hub, GLS, SEUR, entregas, devoluciones, repartidor, tracking, bultos\n"
        "- soporte: recargas telefónicas, PINs digitales (Netflix/PlayStation/Spotify/Steam), procedimientos operativos, catálogo de productos, dudas generales, errores técnicos\n\n"
        "REGLA CLAVE: Si el mensaje menciona 'factura', 'kWh', 'tarifa', 'luz', 'energía', 'consumo eléctrico' o 'ahorro en luz' → SIEMPRE es 'energia'.\n"
        "REGLA CONTEXTO: Si el historial reciente muestra una conversación sobre un tema, y el nuevo mensaje es una continuación (responde datos, dice 'sí', da un número), mantén el MISMO agente.\n\n"
        "Responde SOLO con JSON válido (sin texto adicional):\n"
        '{"agent": "energia|logistica|soporte", "intent": "descripción breve", "confidence": 0.0-1.0}\n\n'
        "El campo 'intent' debe estar en el mismo idioma del mensaje del usuario.\n"
        "NO incluyas etiquetas <think> ni explicaciones. SOLO el JSON."
    )

    # Create routing request with history context
    messages = [
        SystemMessage(content=routing_prompt),
        HumanMessage(content=f"{history_context}Mensaje actual: {last_message.content}"),
    ]

    # Get routing decision
    response = await llm.ainvoke(
        messages,
        config={
            "tags": ["disaagent", "supervisor", "routing"],
            "metadata": {
                "trace_id": state.get("trace_id", ""),
                "session_id": state.get("session_id", ""),
                "node": "supervisor",
            },
        },
    )

    # Parse the routing decision
    try:
        # Clean response: remove <think> tags and extract JSON
        raw_content = response.content.strip()
        # Remove <think>...</think> blocks if present
        import re
        raw_content = re.sub(r'<think>.*?</think>', '', raw_content, flags=re.DOTALL).strip()
        # Extract JSON from response (may have extra text)
        json_match = re.search(r'\{[^}]+\}', raw_content)
        if json_match:
            decision = json.loads(json_match.group())
        else:
            decision = json.loads(raw_content)
        agent = decision.get("agent", "soporte")
        intent = decision.get("intent", "consulta general")
        confidence = decision.get("confidence", 0.8)
    except (json.JSONDecodeError, AttributeError):
        # Default to soporte if parsing fails
        agent = "soporte"
        intent = "consulta general (fallback)"
        confidence = 0.6

    # Update state with routing decision
    workflow_events = state.get("workflow_events", [])
    workflow_events.append({
        "type": "routing",
        "data": {
            "agent_selected": agent,
            "intent": intent,
            "confidence": confidence,
        },
    })

    return {
        **state,
        "current_agent": agent,
        "intent": intent,
        "confidence": confidence,
        "workflow_events": workflow_events,
    }


def route_to_agent(state: AgentState) -> str:
    """Conditional edge function - routes to the selected agent node."""
    return state["current_agent"]
