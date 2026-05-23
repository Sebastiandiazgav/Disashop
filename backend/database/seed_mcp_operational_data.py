"""Seed default MCP client and per-tool policies into DynamoDB."""

from __future__ import annotations

from datetime import datetime, timezone

import boto3
from botocore.exceptions import BotoCoreError, ClientError

from config import get_settings
from database.mcp_ops import hash_api_key


DEFAULT_CLIENT_ID = "partner-sandbox"
DEFAULT_API_KEY = "sandbox-change-me"


def _default_policies() -> list[dict]:
    return [
        {"tool_name": "calcular_ahorro_energetico", "timeout_ms": 4000, "retries": 1, "auth_mode": "client"},
        {"tool_name": "preparar_contrato_energia", "timeout_ms": 5000, "retries": 1, "auth_mode": "client"},
        {"tool_name": "consultar_tarifas_disponibles", "timeout_ms": 2500, "retries": 0, "auth_mode": "public"},
        {"tool_name": "registrar_paquetes", "timeout_ms": 3500, "retries": 1, "auth_mode": "client"},
        {"tool_name": "confirmar_entrega_paquete", "timeout_ms": 3500, "retries": 1, "auth_mode": "client"},
        {"tool_name": "consultar_estado_paquete", "timeout_ms": 2500, "retries": 0, "auth_mode": "client"},
        {"tool_name": "gestionar_devolucion", "timeout_ms": 3500, "retries": 1, "auth_mode": "client"},
        {"tool_name": "listar_paquetes_pendientes", "timeout_ms": 2500, "retries": 0, "auth_mode": "client"},
        {"tool_name": "procesar_recarga", "timeout_ms": 4000, "retries": 1, "auth_mode": "client"},
        {"tool_name": "activar_pin_digital", "timeout_ms": 4000, "retries": 1, "auth_mode": "client"},
        {"tool_name": "buscar_en_manuales", "timeout_ms": 6000, "retries": 0, "auth_mode": "client"},
        {"tool_name": "consultar_catalogo_productos", "timeout_ms": 2500, "retries": 0, "auth_mode": "public"},
    ]


def main() -> None:
    settings = get_settings()
    region = settings.dynamodb_region or settings.aws_default_region
    resource = boto3.resource("dynamodb", region_name=region)

    clients_table = resource.Table(settings.mcp_clients_table_name)
    policies_table = resource.Table(settings.mcp_tool_policies_table_name)

    now = datetime.now(timezone.utc).isoformat()

    client_id = DEFAULT_CLIENT_ID
    api_key = DEFAULT_API_KEY
    api_key_hash = hash_api_key(api_key)

    clients_table.put_item(
        Item={
            "client_id": client_id,
            "status": "active",
            "api_key_hash": api_key_hash,
            "rate_limit_per_minute": 120,
            "allowed_tools": [policy["tool_name"] for policy in _default_policies()],
            "created_at": now,
            "updated_at": now,
            "note": "Update api_key_hash before exposing to real partners.",
        }
    )

    for policy in _default_policies():
        policies_table.put_item(
            Item={
                **policy,
                "created_at": now,
                "updated_at": now,
            }
        )

    print(f"Seeded MCP operational data in {region}")
    print(f"Client: {client_id}")
    print("API Key (rotate immediately): sandbox-change-me")


if __name__ == "__main__":
    try:
        main()
    except (BotoCoreError, ClientError) as exc:
        print(f"Failed seeding MCP operational data: {exc}")
        raise
