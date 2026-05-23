"""
Seed reference datasets into DynamoDB table disashop-reference-data.

Usage:
  python -m database.seed_reference_data
"""

from __future__ import annotations

from datetime import datetime, timezone
from decimal import Decimal

import boto3
from botocore.exceptions import BotoCoreError, ClientError

from config import get_settings


def _to_dynamodb_value(value):
    if isinstance(value, float):
        return Decimal(str(value))
    if isinstance(value, dict):
        return {k: _to_dynamodb_value(v) for k, v in value.items()}
    if isinstance(value, list):
        return [_to_dynamodb_value(v) for v in value]
    return value


def _datasets():
    return {
        "energia_tarifas_mercado": {
            "EnergíaVerde Indexada": {"precio_kwh": 0.12, "fijo_mensual": 4.50},
            "LuzDirecta Plana": {"precio_kwh": 0.18, "fijo_mensual": 3.00},
            "PowerSave Discriminación": {"precio_kwh_punta": 0.22, "precio_kwh_valle": 0.08, "fijo_mensual": 5.00},
            "EcoEnergía Estable": {"precio_kwh": 0.15, "fijo_mensual": 3.50},
        },
        "energia_precios_actuales": {
            "plana": 0.19,
            "indexada": 0.14,
            "discriminacion_horaria": 0.16,
        },
        "energia_tarifas_catalogo": {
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
        },
        "logistica_comision_por_transportista": {
            "amazon": 0.30,
            "default": 0.25,
        },
        "logistica_paquetes_pendientes": {
            "total_pendientes": 8,
            "por_transportista": {
                "Amazon Hub": 5,
                "GLS": 2,
                "SEUR": 1,
            },
            "paquetes": [
                {"codigo": "AMZ-20260517-0001", "dias": 1, "estado": "esperando_recogida"},
                {"codigo": "AMZ-20260517-0002", "dias": 1, "estado": "esperando_recogida"},
                {"codigo": "AMZ-20260516-0003", "dias": 2, "estado": "esperando_recogida"},
                {"codigo": "GLS-20260515-0001", "dias": 3, "estado": "esperando_recogida"},
                {"codigo": "GLS-20260514-0002", "dias": 4, "estado": "urgente_recoger"},
            ],
            "alertas": [
                "⚠️ 1 paquete GLS lleva 4 días - contactar cliente",
                "📦 Capacidad de almacenamiento: 75% ocupada",
            ],
            "comision_acumulada_pendiente": "2.40€",
        },
        "soporte_operadores_por_pais": {
            "españa": ["Movistar", "Vodafone", "Orange", "Yoigo"],
            "ecuador": ["Claro", "Movistar", "CNT"],
            "peru": ["Claro", "Movistar", "Entel", "Bitel"],
            "colombia": ["Claro", "Movistar", "Tigo"],
            "rep_dominicana": ["Claro", "Altice", "Viva"],
        },
        "soporte_catalogo_pines": {
            "netflix": {"productos": ["Estándar 1 mes", "Premium 1 mes"], "comision": 1.50},
            "playstation": {"productos": ["PS Plus 1 mes", "Tarjeta 25€", "Tarjeta 50€"], "comision": 2.00},
            "spotify": {"productos": ["Premium 1 mes", "Familiar 1 mes"], "comision": 1.00},
            "xbox": {"productos": ["Game Pass 1 mes", "Tarjeta 25€"], "comision": 1.50},
            "steam": {"productos": ["Tarjeta 20€", "Tarjeta 50€"], "comision": 2.50},
        },
        "soporte_catalogo_productos": {
            "recargas": {
                "productos": [
                    {"nombre": "Recarga Nacional", "rango": "5€ - 50€", "comision": "5%"},
                    {"nombre": "Recarga Internacional", "rango": "5€ - 50€", "comision": "8%"},
                    {"nombre": "Bono de Datos", "rango": "10€ - 30€", "comision": "6%"},
                    {"nombre": "Activación SIM", "precio": "10€", "comision": "3€ fijo"},
                ]
            },
            "entretenimiento": {
                "productos": [
                    {"nombre": "Netflix Estándar", "precio": "12.99€", "comision": "1.50€"},
                    {"nombre": "Netflix Premium", "precio": "17.99€", "comision": "2.00€"},
                    {"nombre": "Spotify Premium", "precio": "10.99€", "comision": "1.00€"},
                    {"nombre": "Disney+ Mensual", "precio": "8.99€", "comision": "1.00€"},
                ]
            },
            "gaming": {
                "productos": [
                    {"nombre": "PlayStation Plus", "precio": "8.99€/mes", "comision": "1.50€"},
                    {"nombre": "Xbox Game Pass", "precio": "9.99€/mes", "comision": "1.50€"},
                    {"nombre": "Steam Wallet 20€", "precio": "20€", "comision": "2.00€"},
                    {"nombre": "Steam Wallet 50€", "precio": "50€", "comision": "2.50€"},
                    {"nombre": "Nintendo eShop 25€", "precio": "25€", "comision": "1.50€"},
                ]
            },
        },
    }


def main():
    settings = get_settings()
    region = settings.reference_data_region or settings.aws_default_region
    table_name = settings.reference_data_table_name

    resource = boto3.resource("dynamodb", region_name=region)
    table = resource.Table(table_name)

    now = datetime.now(timezone.utc).isoformat()
    datasets = _datasets()

    for dataset_name, payload in datasets.items():
        table.put_item(
            Item={
                "dataset_name": dataset_name,
                "version": "current",
                "payload": _to_dynamodb_value(payload),
                "updated_at": now,
            }
        )

    print(f"Seeded {len(datasets)} datasets into {table_name} ({region})")


if __name__ == "__main__":
    try:
        main()
    except (BotoCoreError, ClientError) as exc:
        print(f"Seed failed: {exc}")
        raise
