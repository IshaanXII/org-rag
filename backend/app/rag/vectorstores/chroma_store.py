from pathlib import Path

import chromadb
from chromadb.config import Settings as ChromaSettings

from ...config import settings
from .base import ChunkRecord, RetrievedChunk, VectorStoreError


class ChromaVectorStore:
    backend = "chroma"

    def __init__(self, path: Path | None = None) -> None:
        self._path = Path(path) if path else settings.chroma_path
        self._path.mkdir(parents=True, exist_ok=True)
        try:
            self._client = chromadb.PersistentClient(
                path=str(self._path),
                settings=ChromaSettings(anonymized_telemetry=False),
            )
        except Exception as exc:  # noqa: BLE001
            raise VectorStoreError(f"ChromaDB could not be initialised: {exc}") from exc

    def _collection(self, department_slug: str):
        try:
            return self._client.get_or_create_collection(
                name=f"dept_{department_slug}".replace("-", "_"),
                metadata={"hnsw:space": "cosine"},
            )
        except Exception as exc:  # noqa: BLE001
            raise VectorStoreError(f"ChromaDB collection error: {exc}") from exc

    def add_chunks(self, department_slug: str, records: list[ChunkRecord]) -> None:
        if not records:
            return
        collection = self._collection(department_slug)
        try:
            batch_size = 256
            for start in range(0, len(records), batch_size):
                batch = records[start : start + batch_size]
                collection.add(
                    ids=[f"{record.doc_id}:{record.chunk_index}" for record in batch],
                    embeddings=[record.embedding for record in batch],
                    documents=[record.content for record in batch],
                    metadatas=[
                        {
                            "document_id": record.doc_id,
                            "filename": record.filename,
                            "department_slug": record.department_slug,
                            "department_name": record.department_name,
                            "chunk_index": record.chunk_index,
                            "visibility": record.visibility,
                        }
                        for record in batch
                    ],
                )
        except Exception as exc:  # noqa: BLE001
            raise VectorStoreError(f"ChromaDB write failed: {exc}") from exc

    def query(
        self,
        department_slug: str,
        query_embedding: list[float],
        top_k: int,
        allowed_visibilities: list[str],
    ) -> list[RetrievedChunk]:
        collection = self._collection(department_slug)
        try:
            result = collection.query(
                query_embeddings=[query_embedding],
                n_results=top_k,
                where={"visibility": {"$in": allowed_visibilities}},
                include=["documents", "metadatas", "distances"],
            )
        except Exception as exc:  # noqa: BLE001
            raise VectorStoreError(f"ChromaDB query failed: {exc}") from exc

        documents = (result.get("documents") or [[]])[0]
        metadatas = (result.get("metadatas") or [[]])[0]
        distances = (result.get("distances") or [[]])[0]
        ids = (result.get("ids") or [[]])[0]

        chunks: list[RetrievedChunk] = []
        for chunk_id, content, meta, distance in zip(ids, documents, metadatas, distances, strict=False):
            if not content or not meta:
                continue
            chunks.append(
                RetrievedChunk(
                    chunk_id=str(chunk_id),
                    document_id=int(meta.get("document_id", 0)),
                    filename=str(meta.get("filename", "unknown")),
                    department_slug=str(meta.get("department_slug", department_slug)),
                    department_name=str(meta.get("department_name", department_slug)),
                    chunk_index=int(meta.get("chunk_index", 0)),
                    visibility=str(meta.get("visibility", "internal")),
                    content=content,
                    score=round(max(0.0, min(1.0, 1.0 - float(distance))), 4),
                )
            )
        return chunks

    def delete_document(self, department_slug: str, document_id: int) -> None:
        try:
            collection = self._collection(department_slug)
            collection.delete(where={"document_id": document_id})
        except Exception as exc:  # noqa: BLE001
            raise VectorStoreError(f"ChromaDB delete failed: {exc}") from exc

    def delete_department(self, department_slug: str) -> None:
        try:
            name = f"dept_{department_slug}".replace("-", "_")
            self._client.delete_collection(name)
        except Exception:  # noqa: BLE001 - deleting a missing collection is fine
            return
