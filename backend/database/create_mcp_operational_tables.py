"""Create DynamoDB tables required for MCP external operations."""

from __future__ import annotations

import boto3
from botocore.exceptions import BotoCoreError, ClientError

from config import get_settings


def ensure_table_exists(dynamo_client, table_name: str, key_schema: list[dict], attributes: list[dict]) -> None:
    try:
        dynamo_client.describe_table(TableName=table_name)
        print(f"Table already exists: {table_name}")
        return
    except dynamo_client.exceptions.ResourceNotFoundException:
        pass

    dynamo_client.create_table(
        TableName=table_name,
        KeySchema=key_schema,
        AttributeDefinitions=attributes,
        BillingMode="PAY_PER_REQUEST",
    )
    waiter = dynamo_client.get_waiter("table_exists")
    waiter.wait(TableName=table_name)
    print(f"Created table: {table_name}")


def main() -> None:
    settings = get_settings()
    region = settings.dynamodb_region or settings.aws_default_region
    client = boto3.client("dynamodb", region_name=region)

    ensure_table_exists(
        client,
        settings.mcp_clients_table_name,
        key_schema=[{"AttributeName": "client_id", "KeyType": "HASH"}],
        attributes=[{"AttributeName": "client_id", "AttributeType": "S"}],
    )

    ensure_table_exists(
        client,
        settings.mcp_tool_policies_table_name,
        key_schema=[{"AttributeName": "tool_name", "KeyType": "HASH"}],
        attributes=[{"AttributeName": "tool_name", "AttributeType": "S"}],
    )

    ensure_table_exists(
        client,
        settings.mcp_tool_audit_table_name,
        key_schema=[
            {"AttributeName": "client_id", "KeyType": "HASH"},
            {"AttributeName": "created_at", "KeyType": "RANGE"},
        ],
        attributes=[
            {"AttributeName": "client_id", "AttributeType": "S"},
            {"AttributeName": "created_at", "AttributeType": "S"},
        ],
    )


if __name__ == "__main__":
    try:
        main()
    except (BotoCoreError, ClientError) as exc:
        print(f"Failed creating MCP operational tables: {exc}")
        raise
