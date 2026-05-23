"""
DisaAgent - API Routes
Main REST endpoints for the copilot system.
"""

import structlog
from fastapi import APIRouter, Header, HTTPException
from pydantic import BaseModel, Field
from typing import Optional, List
from datetime import datetime

from agents.graph import run_agent_graph
from rag.retriever import query_knowledge_base
from guardrails.input_validator import get_input_validator, get_transaction_validator
from guardrails.output_sanitizer import get_output_sanitizer
from guardrails.bedrock_guardrails import apply_bedrock_guardrail
from config import get_settings
from database.db import save_guardrail_event, save_agent_call
from api.transaction_persistence import save_tool_transaction_event

logger = structlog.get_logger()

router = APIRouter()


def _persist_transactions_from_workflow(workflow_steps: List[dict], session_id: str) -> None:
    for step in workflow_steps:
        if not isinstance(step, dict):
            continue
        if step.get("type") != "tool_result":
            continue
        data = step.get("data", {})
        if isinstance(data, dict):
            save_tool_transaction_event(data, session_id)


# ============================================
# Request/Response Models
# ============================================

class ChatRequest(BaseModel):
    """Incoming chat message from the Smart POS."""
    message: str = Field(..., description="User message from the tendero")
    session_id: str = Field(default="default", description="Session identifier")
    context: Optional[dict] = Field(default=None, description="Additional context")


class ChatResponse(BaseModel):
    """Response from the agent system."""
    response: str = Field(..., description="Agent response text")
    agent_used: str = Field(..., description="Which agent handled the request")
    tools_called: List[str] = Field(default=[], description="Tools invoked during execution")
    workflow_steps: List[dict] = Field(default=[], description="Execution steps for visualization")
    timestamp: str = Field(default_factory=lambda: datetime.now().isoformat())
    confidence: float = Field(default=0.95, description="Agent confidence score")
    trace_id: Optional[str] = Field(default=None, description="Trace correlation ID")
    guardrails_applied: List[str] = Field(default=[], description="Guardrails that were applied")


class RAGQueryRequest(BaseModel):
    """Direct RAG query for knowledge base search."""
    query: str = Field(..., description="Search query")
    top_k: int = Field(default=5, description="Number of results")


class RAGQueryResponse(BaseModel):
    """RAG search results."""
    results: List[dict] = Field(default=[], description="Retrieved documents")
    query: str


# ============================================
# Endpoints
# ============================================

@router.post("/chat", response_model=ChatResponse)
async def chat(request: ChatRequest):
    """
    Main chat endpoint - processes tendero messages through the multi-agent system.
    
    Pipeline:
    1. INPUT GUARDRAILS: Validate and sanitize user input
    2. AGENT EXECUTION: Route through LangGraph multi-agent system
    3. OUTPUT GUARDRAILS: Sanitize response before delivery
    """
    settings = get_settings()
    guardrails_applied = []

    # ─────────────────────────────────────────────
    # STEP 1: INPUT GUARDRAILS
    # ─────────────────────────────────────────────
    if settings.guardrails_enabled:
        input_validator = get_input_validator()

        # Validate input
        is_valid, error_msg = input_validator.validate(request.message)
        if not is_valid:
            logger.warning(
                "input_validation_failed",
                message=request.message[:50],
                error=error_msg,
                session_id=request.session_id,
            )
            save_guardrail_event(
                event_type="input_validation",
                stage="input",
                action="blocked",
                message_preview=request.message,
                session_id=request.session_id,
            )
            guardrails_applied.append("input_blocked")
            return ChatResponse(
                response=f"⚠️ {error_msg}",
                agent_used="guardrails",
                tools_called=[],
                workflow_steps=[{
                    "type": "guardrail_block",
                    "data": {"reason": error_msg, "stage": "input"},
                }],
                confidence=0.0,
                guardrails_applied=guardrails_applied,
            )

        # Sanitize input
        sanitized_message = input_validator.sanitize(request.message)
        guardrails_applied.append("input_sanitized")

        # AWS Bedrock Guardrail (ML-based, second layer)
        bedrock_result = apply_bedrock_guardrail(sanitized_message, source="INPUT")
        if bedrock_result.get("action") == "GUARDRAIL_INTERVENED":
            logger.warning(
                "bedrock_guardrail_blocked",
                message=sanitized_message[:50],
                session_id=request.session_id,
            )
            save_guardrail_event(
                event_type="bedrock_guardrail",
                stage="input",
                action="blocked",
                message_preview=sanitized_message,
                session_id=request.session_id,
            )
            guardrails_applied.append("bedrock_blocked")
            replacement = bedrock_result.get("replacement_text", "Mensaje no permitido.")
            return ChatResponse(
                response=f"🛡️ {replacement}",
                agent_used="guardrails_bedrock",
                tools_called=[],
                workflow_steps=[{
                    "type": "guardrail_block",
                    "data": {"reason": "AWS Bedrock Guardrail", "stage": "input", "layer": "bedrock"},
                }],
                confidence=0.0,
                guardrails_applied=guardrails_applied,
            )
        guardrails_applied.append("bedrock_passed")
    else:
        sanitized_message = request.message

    # ─────────────────────────────────────────────
    # STEP 2: AGENT EXECUTION
    # ─────────────────────────────────────────────
    try:
        result = await run_agent_graph(
            message=sanitized_message,
            session_id=request.session_id,
            context=request.context,
        )
    except Exception as e:
        logger.error("agent_execution_error", error=str(e), session_id=request.session_id)
        raise HTTPException(status_code=500, detail=f"Agent execution error: {str(e)}")

    # ─────────────────────────────────────────────
    # STEP 3: OUTPUT GUARDRAILS
    # ─────────────────────────────────────────────
    if settings.guardrails_enabled:
        output_sanitizer = get_output_sanitizer()

        # Validate output
        is_valid, reason = output_sanitizer.validate(result.get("response", ""))
        if not is_valid:
            logger.warning(
                "output_validation_failed",
                reason=reason,
                agent=result.get("agent_used"),
                session_id=request.session_id,
            )
            save_guardrail_event(
                event_type="output_validation",
                stage="output",
                action="regenerated",
                message_preview=result.get("response", ""),
                session_id=request.session_id,
            )
            guardrails_applied.append("output_regenerated")
            result["response"] = (
                "Lo siento, hubo un problema generando la respuesta. "
                "¿Podrías reformular tu pregunta?"
            )

        # Sanitize output (mask DNI, phone numbers, sensitive data)
        result["response"] = output_sanitizer.sanitize(result.get("response", ""))
        guardrails_applied.append("output_sanitized")

    # Add guardrails info to workflow
    result["workflow_steps"] = result.get("workflow_steps", [])
    if guardrails_applied:
        result["workflow_steps"].insert(0, {
            "type": "guardrails",
            "data": {"applied": guardrails_applied, "stage": "pipeline"},
        })

    save_agent_call(
        session_id=request.session_id,
        trace_id=result.get("trace_id", ""),
        agent=result.get("agent_used", ""),
        intent=result.get("intent", ""),
        tools_used=result.get("tools_called", []),
        confidence=result.get("confidence", 0),
    )

    _persist_transactions_from_workflow(result.get("workflow_steps", []), request.session_id)

    return ChatResponse(
        **result,
        guardrails_applied=guardrails_applied,
    )


@router.post("/rag/query", response_model=RAGQueryResponse)
async def rag_query(request: RAGQueryRequest):
    """Direct query to the knowledge base (Pinecone)."""
    try:
        results = await query_knowledge_base(
            query=request.query,
            top_k=request.top_k,
        )
        return RAGQueryResponse(results=results, query=request.query)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"RAG query error: {str(e)}")


@router.get("/agents/status")
async def agents_status():
    """Get status of all agents in the system."""
    return {
        "agents": [
            {
                "name": "Supervisor",
                "role": "Router/Orchestrator",
                "status": "active",
                "description": "Routes messages to specialized agents based on intent",
            },
            {
                "name": "Energía",
                "role": "Energy Specialist",
                "status": "active",
                "description": "Handles energy comparisons, tariff analysis, contract management",
            },
            {
                "name": "Logística",
                "role": "Logistics Specialist",
                "status": "active",
                "description": "Manages packages, Amazon Hub, GLS operations",
            },
            {
                "name": "Soporte",
                "role": "Support & Catalog Specialist",
                "status": "active",
                "description": "RAG-powered support, recharges, product catalog queries",
            },
        ],
        "orchestrator": "LangGraph",
        "protocol": "MCP",
    }


# ============================================
# MCP Protocol Endpoints
# ============================================

@router.get("/mcp/servers")
async def mcp_list_servers():
    """
    MCP Discovery: List all registered MCP servers.
    Implements the server discovery aspect of the Model Context Protocol.
    """
    from mcp_servers.registry import get_mcp_registry
    registry = get_mcp_registry()
    return {
        "protocol": "MCP",
        "protocol_version": "2024-11-05",
        "servers": registry.list_servers(),
    }


@router.get("/mcp/tools")
async def mcp_list_tools(server: str = None):
    """
    MCP Protocol: tools/list
    List all available tools across MCP servers.
    Optionally filter by server name.
    """
    from mcp_servers.registry import get_mcp_registry
    registry = get_mcp_registry()
    return {
        "tools": registry.list_tools(server_name=server),
        "total": len(registry.list_tools(server_name=server)),
    }


@router.post("/mcp/tools/call")
async def mcp_call_tool(
    request: dict,
    x_mcp_client_id: str | None = Header(default=None),
    x_mcp_api_key: str | None = Header(default=None),
):
    """
    MCP Protocol: tools/call
    Invoke a tool on the appropriate MCP server.
    
    Body: {"tool_name": "...", "arguments": {...}}
    """
    from mcp_servers.client import get_mcp_client
    from database.mcp_ops import (
        check_mcp_rate_limit,
        get_tool_policy,
        is_tool_allowed_for_client,
        save_mcp_tool_audit,
        validate_mcp_client,
    )
    from time import perf_counter

    tool_name = request.get("tool_name")
    arguments = request.get("arguments", {})

    if not tool_name:
        raise HTTPException(status_code=400, detail="tool_name is required")

    client_id = request.get("client_id") or x_mcp_client_id or "internal-system"
    trace_id = request.get("trace_id", "")

    # External clients must be validated. Internal calls keep backward compatibility.
    if client_id != "internal-system":
        valid, reason, client_data = validate_mcp_client(client_id, x_mcp_api_key or "")
        if not valid:
            save_mcp_tool_audit(
                client_id=client_id,
                tool_name=tool_name,
                status="denied",
                latency_ms=0,
                transport="api",
                server="",
                trace_id=trace_id,
                error=reason,
            )
            raise HTTPException(status_code=401, detail={"error": "mcp_client_not_authorized", "reason": reason})

        if not is_tool_allowed_for_client(client_data or {}, tool_name):
            save_mcp_tool_audit(
                client_id=client_id,
                tool_name=tool_name,
                status="denied",
                latency_ms=0,
                transport="api",
                server="",
                trace_id=trace_id,
                error="tool_not_allowed",
            )
            raise HTTPException(status_code=403, detail={"error": "tool_not_allowed", "tool": tool_name})

        rate_limit = int((client_data or {}).get("rate_limit_per_minute", get_settings().rate_limit_per_minute))
        allowed, retry_after, current = check_mcp_rate_limit(client_id, rate_limit)
        if not allowed:
            save_mcp_tool_audit(
                client_id=client_id,
                tool_name=tool_name,
                status="throttled",
                latency_ms=0,
                transport="api",
                server="",
                trace_id=trace_id,
                error=f"rate_limit_exceeded:{current}/{rate_limit}",
            )
            raise HTTPException(
                status_code=429,
                detail={
                    "error": "rate_limit_exceeded",
                    "client_id": client_id,
                    "limit_per_minute": rate_limit,
                    "retry_after_seconds": retry_after,
                },
            )

    policy = get_tool_policy(tool_name) or {}
    timeout_ms = int(policy.get("timeout_ms", 8000))

    client = get_mcp_client()
    started = perf_counter()
    result = await client.call_tool(
        tool_name,
        arguments,
        client_id=client_id,
        trace_id=trace_id,
    )
    latency_ms = int((perf_counter() - started) * 1000)

    if latency_ms > timeout_ms:
        logger.warning(
            "mcp_tool_latency_above_policy",
            tool_name=tool_name,
            client_id=client_id,
            latency_ms=latency_ms,
            timeout_ms=timeout_ms,
        )

    if result.get("is_error"):
        detail = result.get("content") or {"error": result.get("error", "MCP tool execution failed")}
        raise HTTPException(status_code=500, detail=detail)

    return result


# ============================================
# Observability Endpoints
# ============================================

@router.get("/observability/status")
async def observability_status():
    """Get observability configuration status (LangSmith, logging)."""
    from observability.langsmith_config import get_langsmith_status
    return {
        "langsmith": get_langsmith_status(),
        "structured_logging": True,
        "guardrails_monitoring": True,
    }


# ============================================
# Memory/Session Endpoints
# ============================================

@router.get("/sessions")
async def list_sessions():
    """List all active conversation sessions."""
    from agents.memory import get_memory_store
    store = get_memory_store()
    return {"sessions": store.list_active_sessions()}


@router.get("/sessions/{session_id}")
async def get_session(session_id: str):
    """Get info about a specific session."""
    from agents.memory import get_memory_store
    store = get_memory_store()
    return store.get_session_info(session_id)


@router.delete("/sessions/{session_id}")
async def clear_session(session_id: str):
    """Clear conversation history and agent tracking for a session."""
    from agents.memory import get_memory_store
    from agents.graph import _session_last_agent
    store = get_memory_store()
    store.clear_session(session_id)
    _session_last_agent.pop(session_id, None)
    return {"status": "cleared", "session_id": session_id}
