"""
DisaAgent - Main FastAPI Application
Copiloto Agéntico Multivertical para Smart POS Disashop
"""

import os
import sys
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from dotenv import load_dotenv

# Load environment variables from project root
env_path = Path(__file__).parent.parent / ".env"
load_dotenv(dotenv_path=env_path)

from config import get_settings
from api.routes import router as api_router
from api.sse import router as sse_router
from api.analytics import router as analytics_router
from observability.langsmith_config import configure_langsmith


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application lifespan - startup and shutdown events."""
    settings = get_settings()

    # Configure LangSmith observability
    langsmith_status = configure_langsmith()

    print(f"🚀 DisaAgent Backend starting...")
    print(f"   Environment: {settings.app_env}")
    print(f"   Region: {settings.aws_bedrock_region}")
    print(f"   Guardrails: {'enabled' if settings.guardrails_enabled else 'disabled'}")
    print(f"   LangSmith: {'active ✓' if langsmith_status['tracing_active'] else 'inactive (no API key)'}")
    print(f"   Pinecone Index: {settings.pinecone_index_name}")
    print(f"")
    print(f"   🤖 Multi-Agent System: LangGraph")
    print(f"   📡 Protocol: MCP (Model Context Protocol)")
    print(f"   🧠 LLM: AWS Bedrock - Qwen")
    print(f"   📊 Embeddings: AWS Bedrock - Titan v2")
    print(f"   🗄️  Vector DB: Pinecone")
    print(f"")
    print(f"✅ DisaAgent ready on port {settings.backend_port}")

    yield

    print("👋 DisaAgent shutting down...")


app = FastAPI(
    title="DisaAgent - Copiloto Agéntico Disashop",
    description=(
        "Sistema multi-agéntico para Smart POS que unifica "
        "energía, logística y catálogo/soporte en un solo copiloto inteligente."
    ),
    version="1.0.0",
    lifespan=lifespan,
)

# CORS Configuration
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:3000",
        "https://ptkbs3ux3z.us-east-1.awsapprunner.com",
    ],
    allow_origin_regex=r"https://.*\.vercel\.app|https://.*\.awsapprunner\.com",
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Register routes
app.include_router(api_router, prefix="/api")
app.include_router(sse_router, prefix="/api/stream")
app.include_router(analytics_router, prefix="/api/analytics")


@app.get("/health")
async def health_check():
    """Health check endpoint."""
    return {
        "status": "healthy",
        "service": "disaagent-backend",
        "version": "1.0.0",
        "agents": ["supervisor", "energia", "logistica", "soporte"],
    }
