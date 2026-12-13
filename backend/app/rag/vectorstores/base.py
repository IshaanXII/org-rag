from dataclasses import dataclass
from typing import Protocol


class VectorStoreError(RuntimeError):
    pass


@dataclass
class ChunkRecord:
    doc_id: int
    chunk_index: int
    content: str
    embedding: list[float]
    filename: str
    department_slug: str
    department_name: str
    visibility: str


@dataclass
class RetrievedChunk:
    chunk_id: str
    document_id: int
    filename: str
    department_slug: str
    department_name: str
    chunk_index: int
    visibility: str
    content: str
    score: float


class VectorStore(Protocol):
    backend: str

    def add_chunks(self, department_slug: str, records: list[ChunkRecord]) -> None: ...

    def query(
        self,
        department_slug: str,
        query_embedding: list[float],
        top_k: int,
        allowed_visibilities: list[str],
    ) -> list[RetrievedChunk]: ...

    def delete_document(self, department_slug: str, document_id: int) -> None: ...

    def delete_department(self, department_slug: str) -> None: ...
