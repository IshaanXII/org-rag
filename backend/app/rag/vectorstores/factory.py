from functools import lru_cache

from ...config import settings
from .chroma_store import ChromaVectorStore
from .pgvector_store import PgVectorStore
from .qdrant_store import QdrantVectorStore

SUPPORTED_BACKENDS = ("chroma", "qdrant", "pgvector")


@lru_cache
def get_vector_store(backend: str):
    if backend == "chroma":
        return ChromaVectorStore(settings.chroma_path)
    if backend == "qdrant":
        return QdrantVectorStore()
    if backend == "pgvector":
        return PgVectorStore()
    raise ValueError(f"Unsupported vector backend '{backend}'")
