"""Hosted demo profile used by the free Render deployment.

The hosted profile runs all three vector stores inside one container:

* ChromaDB in embedded persistent mode
* Qdrant in embedded local mode
* PostgreSQL + pgvector through the ``pgserver`` pip package

Render's free filesystem is ephemeral, so the demo corpus is bundled with
precomputed embeddings and reloaded on startup. No Gemini ingestion calls are
needed merely to boot the site.
"""

from __future__ import annotations

import json
import logging
import shutil
from pathlib import Path

from sqlalchemy import func, select

from . import models
from .config import HOSTED_SEED_PATH, settings
from .rag.vectorstores.base import ChunkRecord, VectorStoreError
from .rag.vectorstores.factory import get_vector_store
from .seed import seed_demo_users

logger = logging.getLogger(__name__)


def reset_hosted_data() -> None:
    """Delete ephemeral demo data before the first database connection."""
    if not settings.hosted_demo:
        return
    paths: set[Path] = {
        settings.data_dir,
        settings.chroma_path,
        settings.pg_embedded_path,
    }
    if settings.qdrant_local_path:
        paths.add(Path(settings.qdrant_local_path))
    for path in paths:
        resolved = path.resolve()
        if resolved == resolved.parent or len(resolved.parts) < 3:
            raise RuntimeError(f"Refusing to remove unsafe hosted data path: {resolved}")
        if resolved.exists():
            shutil.rmtree(resolved, ignore_errors=True)
    settings.ensure_dirs()


def _clear_vector_stores(db) -> None:
    for department in db.scalars(select(models.Department)).all():
        try:
            get_vector_store(department.backend).delete_department(department.slug)
        except VectorStoreError as exc:
            logger.warning("Could not clear %s store for hosted demo: %s", department.slug, exc)


def seed_hosted_demo(db) -> None:
    """Seed demo users and the bundled corpus when the demo database is empty."""
    seed_demo_users(db)
    existing = db.scalar(select(func.count(models.Document.id)))
    if existing:
        logger.info("Hosted demo already has %s documents; skipping corpus seed.", existing)
        return

    if not HOSTED_SEED_PATH.exists():
        raise RuntimeError(f"Hosted seed file is missing: {HOSTED_SEED_PATH}")
    payload = json.loads(HOSTED_SEED_PATH.read_text(encoding="utf-8"))
    if int(payload.get("dimensions", 0)) != settings.embedding_dimensions:
        raise RuntimeError(
            "Hosted seed dimensions do not match EMBEDDING_DIMENSIONS "
            f"({payload.get('dimensions')} != {settings.embedding_dimensions})."
        )

    _clear_vector_stores(db)
    admin = db.scalar(select(models.User).where(models.User.email == settings.admin_email.lower()))
    seeded_documents = 0
    seeded_chunks = 0
    for item in payload["documents"]:
        department = db.scalar(
            select(models.Department).where(models.Department.slug == item["department_slug"])
        )
        if department is None:
            raise RuntimeError(f"Unknown department in hosted seed: {item['department_slug']}")
        chunks = item["chunks"]
        document = models.Document(
            department_id=department.id,
            filename=item["filename"],
            stored_path="",
            content_type=item.get("content_type", ""),
            size_bytes=int(item.get("size_bytes", 0)),
            visibility=item["visibility"],
            chunk_count=len(chunks),
            uploaded_by_id=admin.id if admin else None,
        )
        db.add(document)
        db.flush()

        records = [
            ChunkRecord(
                doc_id=document.id,
                chunk_index=int(chunk["chunk_index"]),
                content=chunk["content"],
                embedding=[float(value) for value in chunk["embedding"]],
                filename=document.filename,
                department_slug=department.slug,
                department_name=department.name,
                visibility=document.visibility,
            )
            for chunk in chunks
        ]
        get_vector_store(department.backend).add_chunks(department.slug, records)
        seeded_documents += 1
        seeded_chunks += len(records)

    db.commit()
    logger.info(
        "Hosted demo seeded %s documents and %s chunks across Chroma, Qdrant and pgvector.",
        seeded_documents,
        seeded_chunks,
    )
