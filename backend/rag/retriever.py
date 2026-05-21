"""
DisaAgent - RAG Retriever
Queries Pinecone for relevant document chunks based on user questions.
"""

from typing import List, Optional
from langchain_pinecone import PineconeVectorStore
from pinecone import Pinecone

from config import get_settings
from rag.embeddings import get_embeddings


def get_vectorstore() -> PineconeVectorStore:
    """Get Pinecone vector store instance."""
    settings = get_settings()
    embeddings = get_embeddings()

    return PineconeVectorStore(
        index_name=settings.pinecone_index_name,
        embedding=embeddings,
    )


async def query_knowledge_base(
    query: str,
    top_k: int = 5,
    score_threshold: float = 0.0,
) -> List[dict]:
    """
    Query the Pinecone knowledge base for relevant documents.
    
    Args:
        query: User question
        top_k: Number of results to return
        score_threshold: Minimum similarity score (0-1)
    
    Returns:
        List of relevant document chunks with metadata
    """
    vectorstore = get_vectorstore()

    # Perform similarity search with scores
    results = vectorstore.similarity_search_with_score(
        query=query,
        k=top_k,
    )

    # Format results (include all, let the caller filter)
    formatted_results = []
    for doc, score in results:
        formatted_results.append({
            "content": doc.page_content,
            "metadata": doc.metadata,
            "score": round(float(score), 4),
            "source": doc.metadata.get("source", "unknown"),
        })

    return formatted_results


async def get_context_for_agent(query: str, max_context_length: int = 2000) -> str:
    """
    Get formatted context string for agent consumption.
    Retrieves relevant docs and formats them as context.
    
    Args:
        query: User question
        max_context_length: Maximum characters for context
    
    Returns:
        Formatted context string from knowledge base
    """
    results = await query_knowledge_base(query, top_k=3)

    if not results:
        return "No se encontró información relevante en la base de conocimiento."

    context_parts = []
    total_length = 0

    for result in results:
        content = result["content"]
        source = result["source"]
        entry = f"[Fuente: {source}]\n{content}\n"

        if total_length + len(entry) > max_context_length:
            break

        context_parts.append(entry)
        total_length += len(entry)

    return "\n---\n".join(context_parts)
