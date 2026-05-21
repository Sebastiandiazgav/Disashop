"""
DisaAgent - Test Configuration
Shared fixtures and configuration for the test suite.
"""

import os
import sys
from pathlib import Path

import pytest

# Add backend to path
sys.path.insert(0, str(Path(__file__).parent.parent))

# Load environment variables for testing
from dotenv import load_dotenv
load_dotenv(Path(__file__).parent.parent.parent / ".env")


@pytest.fixture
def sample_messages():
    """Sample messages for testing agent routing."""
    return {
        "energia": [
            "Analiza esta factura: consumo de 350 kWh en tarifa plana",
            "Un cliente quiere saber si puede ahorrar en luz",
            "¿Cuáles son las tarifas de energía disponibles?",
            "Prepara un contrato para cambio de tarifa",
        ],
        "logistica": [
            "Llegó el repartidor de GLS con 5 paquetes",
            "Un cliente viene a recoger un paquete de Amazon, PIN 123456",
            "¿Cuántos paquetes tengo pendientes?",
            "Necesito devolver un paquete que nadie recogió",
        ],
        "soporte": [
            "¿Cómo se hace una recarga transfronteriza a Ecuador?",
            "Quiero activar un PIN de Netflix",
            "Hazme una recarga de 15€ al +593 99 123 4567",
            "¿Qué productos de gaming tenéis disponibles?",
        ],
    }


@pytest.fixture
def energia_test_cases():
    """Test cases for energy agent evaluation."""
    return [
        {
            "input": "Cliente con factura de 350 kWh en tarifa plana, ¿puede ahorrar?",
            "expected_tool": "calcular_ahorro_energetico",
            "expected_contains": ["ahorro", "tarifa", "€"],
        },
        {
            "input": "¿Qué tarifas de luz tenéis?",
            "expected_tool": "consultar_tarifas_disponibles",
            "expected_contains": ["EnergíaVerde", "LuzDirecta", "comisión"],
        },
    ]


@pytest.fixture
def logistica_test_cases():
    """Test cases for logistics agent evaluation."""
    return [
        {
            "input": "Acaba de llegar Amazon con 3 paquetes",
            "expected_tool": "registrar_paquetes",
            "expected_contains": ["registrado", "comisión", "0.30"],
        },
        {
            "input": "¿Cuántos paquetes tengo sin recoger?",
            "expected_tool": "listar_paquetes_pendientes",
            "expected_contains": ["pendiente", "Amazon", "GLS"],
        },
    ]
