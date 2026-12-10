
"""Shared, lazily created service objects used by the API routes."""

import threading
from functools import lru_cache
from pathlib import Path

from app.config import settings
from app.embeddings import FastEmbedEmbedder
from app.llm_gateway import GatewayLLM
from app.qa import GeminiLLM
from app.vector_store import VectorStore


# Qdrant local mode is a single-process store: serialize access to it.
store_lock = threading.Lock()


@lru_cache
def get_embedder() -> FastEmbedEmbedder:
    return FastEmbedEmbedder()


@lru_cache
def get_store() -> VectorStore:
    Path(settings.QDRANT_PATH).mkdir(parents=True, exist_ok=True)

    return VectorStore(
        settings.EMBEDDING_DIMENSION,
        path=settings.QDRANT_PATH,
        collection=settings.QDRANT_COLLECTION,
    )


@lru_cache
def get_gateway_llm() -> GatewayLLM:
    return GatewayLLM()


@lru_cache
def get_gemini_llm() -> GeminiLLM:
    return GeminiLLM()


# Default LLM used by existing API routes.
@lru_cache
def get_llm() -> GatewayLLM:
    return get_gateway_llm()
