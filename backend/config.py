"""
DisaAgent - Configuration Management
Loads environment variables and provides typed settings.
"""

import json
import os

import boto3
from pydantic_settings import BaseSettings
from pydantic import Field
from functools import lru_cache
from pathlib import Path


class Settings(BaseSettings):
    """Application settings loaded from environment variables."""

    # AWS Bedrock
    aws_access_key_id: str = Field(..., env="AWS_ACCESS_KEY_ID")
    aws_secret_access_key: str = Field(..., env="AWS_SECRET_ACCESS_KEY")
    aws_default_region: str = Field(default="us-east-1", env="AWS_DEFAULT_REGION")
    aws_bedrock_region: str = Field(default="us-east-1", env="AWS_BEDROCK_REGION")

    # Pinecone
    pinecone_api_key: str = Field(..., env="PINECONE_API_KEY")
    pinecone_index_name: str = Field(default="disashop-knowledge", env="PINECONE_INDEX_NAME")
    pinecone_environment: str = Field(default="us-east-1", env="PINECONE_ENVIRONMENT")

    # LangSmith
    langchain_tracing_v2: bool = Field(default=True, env="LANGCHAIN_TRACING_V2")
    langchain_api_key: str = Field(default="", env="LANGCHAIN_API_KEY")
    langchain_project: str = Field(default="disashop-copilot", env="LANGCHAIN_PROJECT")
    langchain_endpoint: str = Field(
        default="https://api.smith.langchain.com", env="LANGCHAIN_ENDPOINT"
    )

    # Application
    app_env: str = Field(default="development", env="APP_ENV")
    app_debug: bool = Field(default=True, env="APP_DEBUG")
    backend_port: int = Field(default=8000, env="BACKEND_PORT")
    frontend_port: int = Field(default=3000, env="FRONTEND_PORT")
    log_level: str = Field(default="INFO", env="LOG_LEVEL")

    # Security
    guardrails_enabled: bool = Field(default=True, env="GUARDRAILS_ENABLED")
    max_transaction_amount: float = Field(default=500.0, env="MAX_TRANSACTION_AMOUNT")
    rate_limit_per_minute: int = Field(default=60, env="RATE_LIMIT_PER_MINUTE")

    # Token/Context optimization
    supervisor_max_tokens: int = Field(default=128, env="SUPERVISOR_MAX_TOKENS")
    supervisor_history_max_messages: int = Field(default=3, env="SUPERVISOR_HISTORY_MAX_MESSAGES")
    supervisor_history_max_chars: int = Field(default=80, env="SUPERVISOR_HISTORY_MAX_CHARS")
    agent_max_tokens: int = Field(default=700, env="AGENT_MAX_TOKENS")
    agent_context_max_messages: int = Field(default=8, env="AGENT_CONTEXT_MAX_MESSAGES")
    agent_context_max_chars: int = Field(default=500, env="AGENT_CONTEXT_MAX_CHARS")
    agent_tool_result_max_chars: int = Field(default=1200, env="AGENT_TOOL_RESULT_MAX_CHARS")

    # MCP transport strategy: auto, stdio, inprocess
    mcp_transport_mode: str = Field(default="auto", env="MCP_TRANSPORT_MODE")

    # Persistence
    persistence_backend: str = Field(default="dynamodb", env="PERSISTENCE_BACKEND")
    dynamodb_table_name: str = Field(default="disashop-observability", env="DYNAMODB_TABLE_NAME")
    dynamodb_region: str = Field(default="", env="DYNAMODB_REGION")
    reference_data_table_name: str = Field(default="disashop-reference-data", env="REFERENCE_DATA_TABLE_NAME")
    reference_data_region: str = Field(default="", env="REFERENCE_DATA_REGION")
    mcp_clients_table_name: str = Field(default="disashop-mcp-clients", env="MCP_CLIENTS_TABLE_NAME")
    mcp_tool_policies_table_name: str = Field(default="disashop-mcp-tool-policies", env="MCP_TOOL_POLICIES_TABLE_NAME")
    mcp_tool_audit_table_name: str = Field(default="disashop-tool-audit", env="MCP_TOOL_AUDIT_TABLE_NAME")

    # Secrets Manager bootstrap
    aws_secrets_manager_enabled: bool = Field(default=False, env="AWS_SECRETS_MANAGER_ENABLED")
    aws_secrets_manager_name: str = Field(default="", env="AWS_SECRETS_MANAGER_NAME")

    class Config:
        env_file = str(Path(__file__).parent.parent / ".env")
        env_file_encoding = "utf-8"
        case_sensitive = False


@lru_cache()
def get_settings() -> Settings:
    """Cached settings instance."""
    _bootstrap_secrets_manager()
    return Settings()


def _bootstrap_secrets_manager():
    """Load runtime secrets from AWS Secrets Manager when enabled."""
    enabled = os.getenv("AWS_SECRETS_MANAGER_ENABLED", "false").lower() == "true"
    secret_name = os.getenv("AWS_SECRETS_MANAGER_NAME", "")
    if not enabled or not secret_name:
        return

    region = os.getenv("AWS_DEFAULT_REGION") or os.getenv("AWS_BEDROCK_REGION") or "us-east-1"
    client = boto3.client("secretsmanager", region_name=region)

    try:
        response = client.get_secret_value(SecretId=secret_name)
    except Exception:
        return

    secret_string = response.get("SecretString")
    if not secret_string:
        return

    try:
        payload = json.loads(secret_string)
    except json.JSONDecodeError:
        return

    for key, value in payload.items():
        if value is not None:
            os.environ[key] = str(value)
