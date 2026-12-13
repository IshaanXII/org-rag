import uuid

from qdrant_client import QdrantClient
from qdrant_client.http import models as qm

from ...config import settings
from .base import ChunkRecord, RetrievedChunk, VectorStoreError

_NAMESPACE = uuid.UUID("a3e3f0c2-5f6b-4b0a-9d3e-2f6c8f1d4b7a")


class QdrantVectorStore:
    backend = "qdrant"

    def __init__(self) -> None:
        try:
            self._client = QdrantClient(
                url=settings.qdrant_url,
                api_key=settings.qdrant_api_key or None,
                timeout=10,
            )
        except Exception as exc:  # noqa: BLE001
            raise VectorStoreError(f"Qdrant client could not be created: {exc}") from exc

    def _collection_name(self, department_slug: str) -> str:
        return f"orgrag_{department_slug}".replace("-", "_")

    def _ensure_collection(self, department_slug: str) -> str:
        name = self._collection_name(department_slug)
        try:
            if not self._client.collection_exists(name):
                self._client.create_collection(
                    collection_name=name,
                    vectors_config=qm.VectorParams(
                        size=settings.embedding_dimensions,
                        distance=qm.Distance.COSINE,
                    ),
                )
            return name
        except Exception as exc:  # noqa: BLE001
            raise VectorStoreError(
                f"Qdrant is unavailable at {settings.qdrant_url}: {exc}"
            ) from exc

    def add_chunks(self, department_slug: str, records: list[ChunkRecord]) -> None:
        if not records:
            return
        name = self._ensure_collection(department_slug)
        points = [
            qm.PointStruct(
                id=str(uuid.uuid5(_NAMESPACE, f"{department_slug}:{record.doc_id}:{record.chunk_index}")),
                vector=record.embedding,
                payload={
                    "document_id": record.doc_id,
                    "filename": record.filename,
                    "department_slug": record.department_slug,
                    "department_name": record.department_name,
                    "chunk_index": record.chunk_index,
                    "visibility": record.visibility,
                    "content": record.content,
                },
            )
            for record in records
        ]
        try:
            self._client.upsert(collection_name=name, points=points, wait=True)
        except Exception as exc:  # noqa: BLE001
            raise VectorStoreError(f"Qdrant write failed: {exc}") from exc

    def query(
        self,
        department_slug: str,
        query_embedding: list[float],
        top_k: int,
        allowed_visibilities: list[str],
    ) -> list[RetrievedChunk]:
        name = self._ensure_collection(department_slug)
        query_filter = qm.Filter(
            must=[
                qm.FieldCondition(
                    key="visibility",
                    match=qm.MatchAny(any=allowed_visibilities),
                )
            ]
        )
        try:
            result = self._client.query_points(
                collection_name=name,
                query=query_embedding,
                query_filter=query_filter,
                limit=top_k,
                with_payload=True,
            )
        except Exception as exc:  # noqa: BLE001
            raise VectorStoreError(f"Qdrant query failed: {exc}") from exc

        chunks: list[RetrievedChunk] = []
        for point in result.points:
            payload = point.payload or {}
            content = str(payload.get("content", ""))
            if not content:
                continue
            chunks.append(
                RetrievedChunk(
                    chunk_id=str(point.id),
                    document_id=int(payload.get("document_id", 0)),
                    filename=str(payload.get("filename", "unknown")),
                    department_slug=str(payload.get("department_slug", department_slug)),
                    department_name=str(payload.get("department_name", department_slug)),
                    chunk_index=int(payload.get("chunk_index", 0)),
                    visibility=str(payload.get("visibility", "internal")),
                    content=content,
                    score=round(max(0.0, min(1.0, float(point.score))), 4),
                )
            )
        return chunks

    def delete_document(self, department_slug: str, document_id: int) -> None:
        name = self._collection_name(department_slug)
        try:
            if not self._client.collection_exists(name):
                return
            self._client.delete(
                collection_name=name,
                points_selector=qm.FilterSelector(
                    filter=qm.Filter(
                        must=[
                            qm.FieldCondition(
                                key="document_id",
                                match=qm.MatchValue(value=document_id),
                            )
                        ]
                    )
                ),
                wait=True,
            )
        except Exception as exc:  # noqa: BLE001
            raise VectorStoreError(f"Qdrant delete failed: {exc}") from exc

    def delete_department(self, department_slug: str) -> None:
        name = self._collection_name(department_slug)
        try:
            if self._client.collection_exists(name):
                self._client.delete_collection(name)
        except Exception as exc:  # noqa: BLE001
            raise VectorStoreError(f"Qdrant collection delete failed: {exc}") from exc
