"""
DisaAgent - LangGraph Multi-Agent Orchestration
Defines the agent graph with supervisor routing and specialized agents.
"""

from typing import AsyncGenerator
import asyncio
import uuid
from langchain_core.messages import HumanMessage
from langgraph.graph import StateGraph, END

from agents.state import AgentState
from agents.supervisor import supervisor_node, route_to_agent
from agents.energia_agent import energia_node
from agents.logistica_agent import logistica_node
from agents.soporte_agent import soporte_node
from agents.memory import get_memory_store

# Track last agent per session for continuation mode
_session_last_agent: dict = {}

# Short messages that indicate continuation (not a new topic)
CONTINUATION_PATTERNS = {
    "si", "sí", "ok", "vale", "claro", "perfecto", "adelante", "procede",
    "gracias", "genial", "listo", "hecho", "confirmo",
    "yes", "no thanks", "sure", "done",
}


def is_continuation_message(message: str) -> bool:
    """Detect if a message is a simple continuation/confirmation."""
    cleaned = message.strip().lower().rstrip(".,!?")
    if cleaned in {"no", "cancelar", "stop", "parar"}:
        return False

    if any(token in cleaned for token in ["energ", "kwh", "tarifa", "paquete", "amazon", "gls", "recarga", "pin", "netflix"]):
        return False

    # Short messages (< 50 chars) that match patterns or are just data
    if len(cleaned) < 50:
        # Explicit confirmations
        if cleaned in CONTINUATION_PATTERNS:
            return True
        # Pure numbers, DNI-like, phone-like, or short data
        stripped = cleaned.replace(" ", "").replace("+", "").replace("€", "").replace("euros", "").replace("-", "")
        if stripped.replace(".", "").isdigit():
            return True
        # DNI format (digits + letter)
        if len(stripped) >= 8 and stripped[:-1].isdigit() and stripped[-1].isalpha():
            return True
        # Very short responses that are likely data (names, numbers, etc.)
        if len(cleaned) < 20 and not any(word in cleaned for word in ["quiero", "necesito", "hazme", "analiza", "dame"]):
            return True
    return False


def build_agent_graph() -> StateGraph:
    """
    Builds the multi-agent LangGraph.
    
    Graph Structure:
    
        [START]
           │
           ▼
      ┌─────────┐
      │Supervisor│  ← Classifies intent, decides routing
      └────┬────┘
           │
           ├── "energia" ──▶ [Energía Agent] ──▶ [END]
           │
           ├── "logistica" ──▶ [Logística Agent] ──▶ [END]
           │
           └── "soporte" ──▶ [Soporte Agent] ──▶ [END]
    """
    # Create the graph
    graph = StateGraph(AgentState)

    # Add nodes
    graph.add_node("supervisor", supervisor_node)
    graph.add_node("energia", energia_node)
    graph.add_node("logistica", logistica_node)
    graph.add_node("soporte", soporte_node)

    # Set entry point
    graph.set_entry_point("supervisor")

    # Add conditional edges from supervisor to specialized agents
    graph.add_conditional_edges(
        "supervisor",
        route_to_agent,
        {
            "energia": "energia",
            "logistica": "logistica",
            "soporte": "soporte",
        },
    )

    # All specialized agents go to END
    graph.add_edge("energia", END)
    graph.add_edge("logistica", END)
    graph.add_edge("soporte", END)

    return graph


# Compile the graph (singleton)
_compiled_graph = None


def get_compiled_graph():
    """Get or create the compiled graph."""
    global _compiled_graph
    if _compiled_graph is None:
        graph = build_agent_graph()
        _compiled_graph = graph.compile()
    return _compiled_graph


async def run_agent_graph(
    message: str,
    session_id: str = "default",
    context: dict = None,
) -> dict:
    """
    Execute the agent graph with a user message.
    Includes conversational memory and continuation mode.
    """
    compiled_graph = get_compiled_graph()
    memory_store = get_memory_store()
    trace_id = str(uuid.uuid4())

    # Get conversation history for this session
    history = memory_store.get_history(session_id)
    memory_store.add_user_message(session_id, message)

    # Build messages list: history + current message
    messages = history + [HumanMessage(content=message)]

    # CONTINUATION MODE: Skip supervisor for simple follow-up messages
    last_agent = _session_last_agent.get(session_id)
    if last_agent and is_continuation_message(message):
        # Direct to same agent without re-routing
        agent_nodes = {"energia": energia_node, "logistica": logistica_node, "soporte": soporte_node}
        if last_agent in agent_nodes:
            state = AgentState(
                messages=messages, current_agent=last_agent, intent="continuación",
                session_id=session_id, trace_id=trace_id, workflow_events=[], tools_called=[],
                final_response=None, confidence=1.0,
            )
            result = await agent_nodes[last_agent](state)
            final_response = result.get("final_response", "")
            memory_store.add_ai_message(session_id, final_response)
            return {
                "response": final_response,
                "agent_used": last_agent,
                "tools_called": result.get("tools_called", []),
                "workflow_steps": result.get("workflow_events", []),
                "intent": "continuación",
                "trace_id": trace_id,
                "confidence": 1.0,
            }

    # NORMAL MODE: Full pipeline with supervisor routing
    initial_state: AgentState = {
        "messages": messages,
        "current_agent": "",
        "intent": "",
        "session_id": session_id,
        "trace_id": trace_id,
        "workflow_events": [],
        "tools_called": [],
        "final_response": None,
        "confidence": 0.0,
    }

    result = await compiled_graph.ainvoke(initial_state)

    final_response = result.get("final_response", "No pude procesar tu solicitud.")
    agent_used = result.get("current_agent", "unknown")
    memory_store.add_ai_message(session_id, final_response)

    # Track last agent for continuation mode
    _session_last_agent[session_id] = agent_used

    return {
        "response": final_response,
        "agent_used": agent_used,
        "tools_called": result.get("tools_called", []),
        "workflow_steps": result.get("workflow_events", []),
        "intent": result.get("intent", ""),
        "trace_id": trace_id,
        "confidence": result.get("confidence", 0.0),
    }


async def run_agent_graph_streaming(
    message: str,
    session_id: str = "default",
) -> AsyncGenerator[dict, None]:
    """
    Execute the agent graph with streaming events.
    Includes continuation mode for efficiency.
    """
    compiled_graph = get_compiled_graph()
    memory_store = get_memory_store()
    trace_id = str(uuid.uuid4())

    history = memory_store.get_history(session_id)
    memory_store.add_user_message(session_id, message)
    messages = history + [HumanMessage(content=message)]

    # CONTINUATION MODE: Skip supervisor for simple follow-ups
    last_agent = _session_last_agent.get(session_id)
    if last_agent and is_continuation_message(message):
        yield {"type": "thinking", "data": {"message": "Continuando...", "step": "continuation"}}

        agent_nodes = {"energia": energia_node, "logistica": logistica_node, "soporte": soporte_node}
        if last_agent in agent_nodes:
            state = AgentState(
                messages=messages, current_agent=last_agent, intent="continuación",
                session_id=session_id, trace_id=trace_id, workflow_events=[], tools_called=[],
                final_response=None, confidence=1.0,
            )
            result = await agent_nodes[last_agent](state)

            # Emit agent events
            for event in result.get("workflow_events", []):
                yield event
                await asyncio.sleep(0.05)

            final_response = result.get("final_response", "")
            memory_store.add_ai_message(session_id, final_response)

            agent_events = result.get("workflow_events", [])
            tool_results = [e for e in agent_events if e.get("type") == "tool_result"]

            yield {
                "type": "complete",
                "data": {
                    "message": final_response,
                    "agent_used": last_agent,
                    "tools_called": result.get("tools_called", []),
                    "tool_results": tool_results,
                    "intent": "continuación",
                    "trace_id": trace_id,
                    "confidence": 1.0,
                },
            }
            return

    # NORMAL MODE: Full pipeline
    initial_state: AgentState = {
        "messages": messages,
        "current_agent": "",
        "intent": "",
        "session_id": session_id,
        "trace_id": trace_id,
        "workflow_events": [],
        "tools_called": [],
        "final_response": None,
        "confidence": 0.0,
    }

    # Emit start event
    yield {
        "type": "thinking",
        "data": {"message": "Analizando tu mensaje...", "step": "start"},
    }

    # Use astream to get real-time node execution events
    final_state = None
    async for state_update in compiled_graph.astream(initial_state, stream_mode="updates"):
        for node_name, node_output in state_update.items():
            if node_name == "supervisor":
                agent = node_output.get("current_agent", "")
                intent = node_output.get("intent", "")
                confidence = node_output.get("confidence", 0.0)
                # Track for continuation mode
                _session_last_agent[session_id] = agent
                yield {
                    "type": "routing",
                    "data": {
                        "agent_selected": agent,
                        "intent": intent,
                        "confidence": confidence,
                    },
                }
                await asyncio.sleep(0.1)

            elif node_name in ("energia", "logistica", "soporte"):
                # Specialized agent completed
                # Emit workflow events that were collected during execution
                events = node_output.get("workflow_events", [])
                for event in events:
                    if event.get("type") != "routing":  # Skip duplicate routing
                        yield event
                        await asyncio.sleep(0.05)

                final_state = node_output

    # Final response event + save to memory
    if final_state:
        final_response = final_state.get("final_response", "")
        memory_store.add_ai_message(session_id, final_response)

        # Include workflow events in complete for frontend transaction tracking
        agent_events = final_state.get("workflow_events", [])
        tool_results = [e for e in agent_events if e.get("type") == "tool_result"]

        yield {
            "type": "complete",
            "data": {
                "message": final_response,
                "agent_used": final_state.get("current_agent", ""),
                "tools_called": final_state.get("tools_called", []),
                "tool_results": tool_results,
                "intent": final_state.get("intent", ""),
                "trace_id": trace_id,
                "confidence": final_state.get("confidence", 0.0),
            },
        }
    else:
        yield {
            "type": "error",
            "data": {"message": "No se pudo procesar la solicitud."},
        }
