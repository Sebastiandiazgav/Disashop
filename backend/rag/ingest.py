"""
DisaAgent - Document Ingestion Pipeline
Loads documents from /data/manuales/ and indexes them in Pinecone.
"""

import os
from pathlib import Path
from typing import List

from langchain_community.document_loaders import DirectoryLoader, TextLoader
from langchain_text_splitters import RecursiveCharacterTextSplitter
from langchain_pinecone import PineconeVectorStore
from pinecone import Pinecone, ServerlessSpec

from config import get_settings
from rag.embeddings import get_embeddings


def initialize_pinecone_index():
    """
    Create Pinecone index if it doesn't exist.
    Uses serverless spec for cost efficiency.
    """
    settings = get_settings()
    pc = Pinecone(api_key=settings.pinecone_api_key)

    index_name = settings.pinecone_index_name

    # Check if index exists
    existing_indexes = [idx.name for idx in pc.list_indexes()]

    if index_name not in existing_indexes:
        print(f"📦 Creating Pinecone index: {index_name}")
        pc.create_index(
            name=index_name,
            dimension=1024,  # Titan Embeddings v2 dimension
            metric="cosine",
            spec=ServerlessSpec(
                cloud="aws",
                region="us-east-1",
            ),
        )
        print(f"✅ Index '{index_name}' created successfully")
    else:
        print(f"✅ Index '{index_name}' already exists")

    return pc.Index(index_name)


def load_documents(data_dir: str = None) -> List:
    """
    Load all markdown documents from the manuales directory.
    """
    if data_dir is None:
        data_dir = str(Path(__file__).parent.parent / "data" / "manuales")

    print(f"📄 Loading documents from: {data_dir}")

    loader = DirectoryLoader(
        data_dir,
        glob="**/*.md",
        loader_cls=TextLoader,
        loader_kwargs={"encoding": "utf-8"},
    )

    documents = loader.load()
    print(f"   Found {len(documents)} documents")
    return documents


def split_documents(documents: List, chunk_size: int = 500, chunk_overlap: int = 100) -> List:
    """
    Split documents into chunks for embedding.
    
    Args:
        documents: List of loaded documents
        chunk_size: Maximum characters per chunk
        chunk_overlap: Overlap between chunks for context continuity
    """
    splitter = RecursiveCharacterTextSplitter(
        chunk_size=chunk_size,
        chunk_overlap=chunk_overlap,
        separators=["\n## ", "\n### ", "\n\n", "\n", ". ", " "],
    )

    chunks = splitter.split_documents(documents)
    print(f"   Split into {len(chunks)} chunks (size={chunk_size}, overlap={chunk_overlap})")
    return chunks


def ingest_to_pinecone(chunks: List = None):
    """
    Main ingestion pipeline: Load → Split → Embed → Store in Pinecone.
    """
    settings = get_settings()

    print("🚀 Starting document ingestion pipeline...")
    print("=" * 50)

    # Step 1: Initialize Pinecone
    initialize_pinecone_index()

    # Step 2: Load documents
    if chunks is None:
        documents = load_documents()
        chunks = split_documents(documents)

    # Step 3: Get embeddings model
    embeddings = get_embeddings()

    # Step 4: Store in Pinecone
    print(f"📤 Uploading {len(chunks)} chunks to Pinecone...")

    vectorstore = PineconeVectorStore.from_documents(
        documents=chunks,
        embedding=embeddings,
        index_name=settings.pinecone_index_name,
    )

    print(f"✅ Ingestion complete! {len(chunks)} chunks indexed in Pinecone")
    print("=" * 50)

    return vectorstore


if __name__ == "__main__":
    """Run ingestion as standalone script."""
    import sys
    sys.path.insert(0, str(Path(__file__).parent.parent))

    from dotenv import load_dotenv
    load_dotenv(Path(__file__).parent.parent.parent / ".env")

    ingest_to_pinecone()
