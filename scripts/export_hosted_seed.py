"""Export the live demo corpus with its embeddings for the Render demo profile.

Run this inside the running app container after the sample documents have been
ingested. The resulting JSON is bundled into the image so the hosted demo can
seed all three vector stores without spending Gemini embedding quota on startup.
"""

from __future__ import annotations

import json
from collections import defaultdict
from pathlib import Path

from sqlalchemy import select

from app import models
from app.config import settings
from app.db import SessionLocal
from app.rag.vectorstores.factory import get_vector_store

OUTPUT = Path(__file__).resolve().parent.parent / "app" / "hosted_seed.json"


def _vector_values(value) -> list[float]:
    if hasattr(value, "tolist"):
        value = value.tolist()
    return [round(float(item), 7) for item in value]


def _chroma_chunks(department_slug: str, document_id: int) -> list[dict]:
    store = get_vector_store("chroma")
    collection = store._client.get_collection(f"dept_{department_slug}".replace("-", "_"))
    result = collection.get(
        where={"document_id": document_id},
        include=["documents", "metadatas", "embeddings"],
    )
    chunks = []
    documents = result.get("documents")
    metadatas = result.get("metadatas")
    embeddings = result.get("embeddings")
    if documents is None or metadatas is None or embeddings is None:
        return chunks
    for content, meta, embedding in zip(documents, metadatas, embeddings, strict=False):
        if not content or not meta:
            continue
        chunks.append(
            {
                "chunk_index": int(meta.get("chunk_index", 0)),
                "content": content,
                "embedding": _vector_values(embedding),
            }
        )
    return sorted(chunks, key=lambda item: item["chunk_index"])


def _qdrant_chunks(department_slug: str, document_id: int) -> list[dict]:
    store = get_vector_store("qdrant")
    collection = f"orgrag_{department_slug}".replace("-", "_")
    points, _ = store._client.scroll(
        collection_name=collection,
        scroll_filter={
            "must": [
                {"key": "document_id", "match": {"value": document_id}},
            ]
        },
        limit=1000,
        with_payload=True,
        with_vectors=True,
    )
    chunks = []
    for point in points:
        payload = point.payload or {}
        content = payload.get("content")
        if not content:
            continue
        chunks.append(
            {
                "chunk_index": int(payload.get("chunk_index", 0)),
                "content": str(content),
                "embedding": _vector_values(point.vector),
            }
        )
    return sorted(chunks, key=lambda item: item["chunk_index"])


def _pgvector_chunks(department_slug: str, document_id: int) -> list[dict]:
    store = get_vector_store("pgvector")
    table = store._table_name(department_slug)
    connection = store._connect()
    try:
        with connection.cursor() as cursor:
            cursor.execute(
                f"SELECT chunk_index, content, embedding::text "
                f"FROM {table} WHERE document_id = %s ORDER BY chunk_index",
                (document_id,),
            )
            rows = cursor.fetchall()
    finally:
        connection.close()
    chunks = []
    for chunk_index, content, embedding in rows:
        values = json.loads(embedding)
        chunks.append(
            {
                "chunk_index": int(chunk_index),
                "content": content,
                "embedding": [round(float(item), 7) for item in values],
            }
        )
    return chunks


def main() -> None:
    with SessionLocal() as db:
        documents = db.scalars(
            select(models.Document).order_by(models.Document.department_id, models.Document.id)
        ).all()
        exported = []
        for document in documents:
            department = document.department
            if department.backend == "chroma":
                chunks = _chroma_chunks(department.slug, document.id)
            elif department.backend == "qdrant":
                chunks = _qdrant_chunks(department.slug, document.id)
            elif department.backend == "pgvector":
                chunks = _pgvector_chunks(department.slug, document.id)
            else:
                raise RuntimeError(f"Unsupported backend: {department.backend}")
            if len(chunks) != document.chunk_count:
                raise RuntimeError(
                    f"{department.slug}/{document.filename}: expected {document.chunk_count} "
                    f"chunks, found {len(chunks)}"
                )
            for chunk in chunks:
                if len(chunk["embedding"]) != settings.embedding_dimensions:
                    raise RuntimeError(
                        f"{document.filename}: expected {settings.embedding_dimensions} dimensions, "
                        f"found {len(chunk['embedding'])}"
                    )
            exported.append(
                {
                    "department_slug": department.slug,
                    "filename": document.filename,
                    "visibility": document.visibility,
                    "content_type": document.content_type,
                    "size_bytes": document.size_bytes,
                    "chunk_count": document.chunk_count,
                    "chunks": chunks,
                }
            )

    payload = {
        "description": "Precomputed demo corpus for the hosted Render profile.",
        "embedding_model": settings.openai_embedding_model,
        "dimensions": settings.embedding_dimensions,
        "documents": exported,
    }
    OUTPUT.write_text(json.dumps(payload, separators=(",", ":")), encoding="utf-8")
    print(
        f"Wrote {OUTPUT} with {len(exported)} documents and "
        f"{sum(item['chunk_count'] for item in exported)} chunks."
    )


if __name__ == "__main__":
    main()
