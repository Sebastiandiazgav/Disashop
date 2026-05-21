"""
DisaAgent - Embeddings Configuration
Uses AWS Bedrock Titan Embeddings v2 for vector generation.
"""

from langchain_aws import BedrockEmbeddings
from config import get_settings


def get_embeddings():
    """
    Initialize AWS Bedrock Titan Embeddings.
    
    Model: amazon.titan-embed-text-v2:0
    Dimensions: 1024
    Max tokens: 8192
    """
    settings = get_settings()
    return BedrockEmbeddings(
        model_id="amazon.titan-embed-text-v2:0",
        region_name=settings.aws_bedrock_region,
    )
