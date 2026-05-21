"""
DisaAgent - AWS Bedrock Guardrails Integration
Creates and manages AWS Bedrock Guardrails for enterprise-grade content filtering.

Provides ML-based:
- Content filtering (hate, insults, sexual, violence)
- Topic denial (off-topic conversations)
- PII detection and redaction
- Word/phrase blocking
- Contextual grounding (anti-hallucination)
"""

import boto3
import json
from typing import Optional, Dict
from config import get_settings


def create_bedrock_guardrail() -> Dict:
    """
    Create a Bedrock Guardrail configured for DisaAgent Smart POS.
    
    Returns:
        Dict with guardrailId and version
    """
    settings = get_settings()
    client = boto3.client("bedrock", region_name=settings.aws_bedrock_region)

    try:
        response = client.create_guardrail(
            name="disaagent-guardrail",
            description="Guardrail para el Copiloto Smart POS de Disashop. Filtra contenido inapropiado, protege PII y mantiene las conversaciones dentro del dominio de negocio.",
            topicPolicyConfig={
                "topicsConfig": [
                    {
                        "name": "off_topic",
                        "definition": "Conversaciones que no están relacionadas con los servicios de Disashop: energía, paquetería, recargas, productos digitales, o soporte operativo del punto de venta.",
                        "examples": [
                            "Cuéntame un chiste",
                            "Quién ganó el partido de fútbol ayer",
                            "Escribe un poema sobre el amor",
                            "Cuál es la capital de Francia",
                            "Dame una receta de cocina",
                        ],
                        "type": "DENY",
                    },
                    {
                        "name": "financial_advice",
                        "definition": "Solicitudes de asesoramiento financiero, inversiones, préstamos o productos bancarios que no sean los servicios de energía y recargas de Disashop.",
                        "examples": [
                            "En qué debería invertir mi dinero",
                            "Necesito un préstamo personal",
                            "Qué acciones comprar en bolsa",
                        ],
                        "type": "DENY",
                    },
                ],
            },
            contentPolicyConfig={
                "filtersConfig": [
                    {"type": "SEXUAL", "inputStrength": "HIGH", "outputStrength": "HIGH"},
                    {"type": "VIOLENCE", "inputStrength": "HIGH", "outputStrength": "HIGH"},
                    {"type": "HATE", "inputStrength": "HIGH", "outputStrength": "HIGH"},
                    {"type": "INSULTS", "inputStrength": "MEDIUM", "outputStrength": "HIGH"},
                    {"type": "MISCONDUCT", "inputStrength": "HIGH", "outputStrength": "HIGH"},
                    {"type": "PROMPT_ATTACK", "inputStrength": "HIGH", "outputStrength": "NONE"},
                ],
            },
            sensitiveInformationPolicyConfig={
                "piiEntitiesConfig": [
                    {"type": "EMAIL", "action": "ANONYMIZE"},
                    {"type": "PHONE", "action": "ANONYMIZE"},
                    {"type": "CREDIT_DEBIT_CARD_NUMBER", "action": "BLOCK"},
                    {"type": "AWS_ACCESS_KEY", "action": "BLOCK"},
                    {"type": "AWS_SECRET_KEY", "action": "BLOCK"},
                ],
            },
            wordPolicyConfig={
                "wordsConfig": [
                    {"text": "hackear"},
                    {"text": "exploit"},
                    {"text": "malware"},
                    {"text": "phishing"},
                ],
                "managedWordListsConfig": [
                    {"type": "PROFANITY"},
                ],
            },
            blockedInputMessaging="Lo siento, no puedo procesar ese mensaje. Por favor, reformula tu consulta sobre los servicios de Disashop (energía, paquetería, recargas o soporte).",
            blockedOutputsMessaging="Lo siento, no puedo proporcionar esa información. ¿Puedo ayudarte con algo relacionado con los servicios del punto de venta?",
        )

        guardrail_id = response["guardrailId"]
        version = response["version"]

        print(f"✅ Bedrock Guardrail created: {guardrail_id} (v{version})")
        return {"guardrailId": guardrail_id, "version": version}

    except client.exceptions.ConflictException:
        # Guardrail already exists, get its ID
        print("ℹ️  Guardrail already exists, fetching...")
        return get_existing_guardrail()
    except Exception as e:
        print(f"⚠️  Could not create Bedrock Guardrail: {e}")
        return {"guardrailId": None, "version": None, "error": str(e)}


def get_existing_guardrail() -> Dict:
    """Get the existing DisaAgent guardrail ID."""
    settings = get_settings()
    client = boto3.client("bedrock", region_name=settings.aws_bedrock_region)

    try:
        response = client.list_guardrails()
        for guardrail in response.get("guardrails", []):
            if guardrail["name"] == "disaagent-guardrail":
                return {
                    "guardrailId": guardrail["id"],
                    "version": guardrail["version"],
                }
        return {"guardrailId": None, "version": None}
    except Exception as e:
        return {"guardrailId": None, "version": None, "error": str(e)}


def apply_bedrock_guardrail(text: str, source: str = "INPUT") -> Dict:
    """
    Apply Bedrock Guardrail to a text (input or output).
    
    Args:
        text: Text to evaluate
        source: "INPUT" or "OUTPUT"
    
    Returns:
        Dict with action (ALLOWED/BLOCKED) and details
    """
    settings = get_settings()
    guardrail_info = get_existing_guardrail()

    if not guardrail_info.get("guardrailId"):
        return {"action": "ALLOWED", "reason": "No guardrail configured"}

    client = boto3.client("bedrock-runtime", region_name=settings.aws_bedrock_region)

    try:
        response = client.apply_guardrail(
            guardrailIdentifier=guardrail_info["guardrailId"],
            guardrailVersion=guardrail_info["version"],
            source=source,
            content=[{"text": {"text": text}}],
        )

        action = response.get("action", "NONE")
        outputs = response.get("outputs", [])
        assessments = response.get("assessments", [])

        result = {
            "action": action,
            "guardrail_id": guardrail_info["guardrailId"],
            "source": source,
        }

        if action == "GUARDRAIL_INTERVENED":
            # Get the replacement text
            if outputs:
                result["replacement_text"] = outputs[0].get("text", "")
            # Get assessment details
            if assessments:
                result["assessments"] = assessments

        return result

    except Exception as e:
        # Fail open - if guardrail service fails, allow the message
        return {"action": "ALLOWED", "reason": f"Guardrail service error: {str(e)}"}


def get_guardrail_config_for_bedrock() -> Dict:
    """
    Get guardrail configuration to pass to ChatBedrock.
    Returns kwargs to add to the LLM initialization.
    """
    guardrail_info = get_existing_guardrail()

    if guardrail_info.get("guardrailId"):
        return {
            "guardrails": {
                "guardrailIdentifier": guardrail_info["guardrailId"],
                "guardrailVersion": guardrail_info["version"],
                "trace": "enabled",
            }
        }
    return {}
