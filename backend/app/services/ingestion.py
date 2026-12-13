from pathlib import Path

from .. import models
from ..rag.chunking import chunk_text
from ..rag.embeddings import embed_texts
from ..rag.extract import ExtractionError, extract_text
from ..rag.vectorstores.base import ChunkRecord, VectorStoreError
from ..rag.vectorstores.factory import get_vector_store

MAX_CHUNKS_PER_DOCUMENT = 400


class IngestionError(RuntimeError):
    pass


def ingest_path(
    db,
    *,
    department: models.Department,
    stored_path: str,
    filename: str,
    content_type: str,
    visibility: str,
    uploaded_by_id: int | None = None,
) -> models.Document:
    path = Path(stored_path)
    try:
        data = path.read_bytes()
    except OSError as exc:
        raise IngestionError(f"Could not read uploaded file: {exc}") from exc

    text = extract_text(filename, data)
    chunks = chunk_text(text)
    if not chunks:
        raise ExtractionError("The document did not produce any text chunks.")

    if len(chunks) > MAX_CHUNKS_PER_DOCUMENT:
        raise IngestionError(
            f"Document produced {len(chunks)} chunks, above the {MAX_CHUNKS_PER_DOCUMENT} chunk "
            "limit. Split the document into smaller files."
        )

    embeddings = embed_texts(chunks)
    if len(embeddings) != len(chunks):
        raise IngestionError("Embedding generation returned an unexpected result.")

    document = models.Document(
        department_id=department.id,
        filename=filename,
        stored_path=str(path),
        content_type=content_type or "",
        size_bytes=len(data),
        visibility=visibility,
        chunk_count=len(chunks),
        uploaded_by_id=uploaded_by_id,
    )
    db.add(document)
    db.flush()

    records = [
        ChunkRecord(
            doc_id=document.id,
            chunk_index=index,
            content=chunk,
            embedding=embedding,
            filename=filename,
            department_slug=department.slug,
            department_name=department.name,
            visibility=visibility,
        )
        for index, (chunk, embedding) in enumerate(zip(chunks, embeddings, strict=True))
    ]

    store = get_vector_store(department.backend)
    store.add_chunks(department.slug, records)
    return document
