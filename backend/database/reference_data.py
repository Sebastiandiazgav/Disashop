"""
Reference data provider.
Loads configurable business catalogs from DynamoDB and falls back to built-in defaults.
"""

from __future__ import annotations

from datetime import datetime, timedelta
from decimal import Decimal
from typing import Any, Dict

import boto3
from botocore.exceptions import BotoCoreError, ClientError, NoCredentialsError, EndpointConnectionError

from config import get_settings

_CACHE_TTL_SECONDS = 120
_cache: Dict[str, Dict[str, Any]] = {}
_cache_expiry: Dict[str, datetime] = {}
_table = None


def _from_dynamodb_value(value: Any) -> Any:
    if isinstance(value, Decimal):
        if value % 1 == 0:
            return int(value)
        return float(value)
    if isinstance(value, dict):
        return {k: _from_dynamodb_value(v) for k, v in value.items()}
    if isinstance(value, list):
        return [_from_dynamodb_value(v) for v in value]
    return value


def _get_table():
    global _table
    if _table is not None:
        return _table

    settings = get_settings()
    table_name = settings.reference_data_table_name
    region = settings.reference_data_region or settings.aws_default_region

    if not table_name:
        return None

    try:
        resource = boto3.resource("dynamodb", region_name=region)
        _table = resource.Table(table_name)
        return _table
    except Exception:
        return None


def get_reference_dataset(dataset_name: str, default_payload: Any) -> Any:
    """Return a dataset from DynamoDB when available, otherwise use the provided default payload."""
    now = datetime.utcnow()

    if dataset_name in _cache and dataset_name in _cache_expiry and now < _cache_expiry[dataset_name]:
        return _cache[dataset_name]

    table = _get_table()
    if table is None:
        _cache[dataset_name] = default_payload
        _cache_expiry[dataset_name] = now + timedelta(seconds=_CACHE_TTL_SECONDS)
        return default_payload

    try:
        response = table.get_item(Key={"dataset_name": dataset_name, "version": "current"})
        item = response.get("Item", {})
        payload = item.get("payload")
        if payload is None:
            payload = default_payload
        else:
            payload = _from_dynamodb_value(payload)
    except (BotoCoreError, ClientError, NoCredentialsError, EndpointConnectionError, ValueError):
        payload = default_payload

    _cache[dataset_name] = payload
    _cache_expiry[dataset_name] = now + timedelta(seconds=_CACHE_TTL_SECONDS)
    return payload
