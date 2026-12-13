import re

import psycopg2
from psycopg2 import sql

from ...config import settings
from .base import ChunkRecord, RetrievedChunk, VectorStoreError


def _vector_literal(values: list[float]) -> str:
    return "[" + ",".join(f"{value:.7f}" for value in values) + "]"


class PgVectorStore:
    backend = "pgvector"

    def __init__(self) -> None:
        self._embedded_server = None
        if settings.pg_embedded:
            try:
                import pgserver

                data_dir = settings.pg_embedded_path
                data_dir.mkdir(parents=True, exist_ok=True)
                self._embedded_server = pgserver.get_server(str(data_dir))
                self._dsn = self._embedded_server.get_uri()
            except Exception as exc:  # noqa: BLE001
                raise VectorStoreError(
                    f"Embedded PostgreSQL/pgvector could not be started: {exc}"
                ) from exc
        else:
            self._dsn = settings.pg_dsn

    def _connect(self):
        try:
            connection = psycopg2.connect(self._dsn, connect_timeout=5)
            connection.autocommit = True
            return connection
        except Exception as exc:  # noqa: BLE001
            raise VectorStoreError(f"PostgreSQL/pgvector is unavailable: {exc}") from exc

    def _table_name(self, department_slug: str) -> str:
        cleaned = re.sub(r"[^a-z0-9_]", "_", department_slug.lower())
        return f"chunks_{cleaned}"

    def _ensure_table(self, cursor, department_slug: str) -> str:
        table = self._table_name(department_slug)
        try:
            cursor.execute("CREATE EXTENSION IF NOT EXISTS vector")
            cursor.execute(
                sql.SQL(
                    """
                    CREATE TABLE IF NOT EXISTS {} (
                        id TEXT PRIMARY KEY,
                        document_id BIGINT NOT NULL,
                        filename TEXT NOT NULL,
                        chunk_index INTEGER NOT NULL,
                        visibility TEXT NOT NULL,
                        content TEXT NOT NULL,
                        embedding vector({}) NOT NULL
                    )
                    """
                ).format(
                    sql.Identifier(table),
                    sql.SQL(str(int(settings.embedding_dimensions))),
                )
            )
        except VectorStoreError:
            raise
        except Exception as exc:  # noqa: BLE001
            raise VectorStoreError(f"pgvector table setup failed: {exc}") from exc
        return table

    def add_chunks(self, department_slug: str, records: list[ChunkRecord]) -> None:
        if not records:
            return
        connection = self._connect()
        try:
            with connection.cursor() as cursor:
                table = self._ensure_table(cursor, department_slug)
                insert = sql.SQL(
                    """
                    INSERT INTO {} (id, document_id, filename, chunk_index, visibility, content, embedding)
                    VALUES (%s, %s, %s, %s, %s, %s, %s::vector)
                    ON CONFLICT (id) DO UPDATE SET
                        content = EXCLUDED.content,
                        embedding = EXCLUDED.embedding,
                        visibility = EXCLUDED.visibility
                    """
                ).format(sql.Identifier(table))
                for record in records:
                    cursor.execute(
                        insert,
                        (
                            f"{record.doc_id}:{record.chunk_index}",
                            record.doc_id,
                            record.filename,
                            record.chunk_index,
                            record.visibility,
                            record.content,
                            _vector_literal(record.embedding),
                        ),
                    )
        except VectorStoreError:
            raise
        except Exception as exc:  # noqa: BLE001
            raise VectorStoreError(f"pgvector write failed: {exc}") from exc
        finally:
            connection.close()

    def query(
        self,
        department_slug: str,
        query_embedding: list[float],
        top_k: int,
        allowed_visibilities: list[str],
    ) -> list[RetrievedChunk]:
        connection = self._connect()
        try:
            with connection.cursor() as cursor:
                table = self._ensure_table(cursor, department_slug)
                vector = _vector_literal(query_embedding)
                statement = sql.SQL(
                    """
                    SELECT id, document_id, filename, chunk_index, visibility, content,
                           1 - (embedding <=> %s::vector) AS score
                    FROM {}
                    WHERE visibility = ANY(%s)
                    ORDER BY embedding <=> %s::vector
                    LIMIT %s
                    """
                ).format(sql.Identifier(table))
                cursor.execute(statement, (vector, allowed_visibilities, vector, top_k))
                rows = cursor.fetchall()
        except VectorStoreError:
            raise
        except Exception as exc:  # noqa: BLE001
            raise VectorStoreError(f"pgvector query failed: {exc}") from exc
        finally:
            connection.close()

        chunks: list[RetrievedChunk] = []
        for row in rows:
            chunk_id, document_id, filename, chunk_index, visibility, content, score = row
            chunks.append(
                RetrievedChunk(
                    chunk_id=str(chunk_id),
                    document_id=int(document_id),
                    filename=str(filename),
                    department_slug=department_slug,
                    department_name=department_slug,
                    chunk_index=int(chunk_index),
                    visibility=str(visibility),
                    content=content,
                    score=round(max(0.0, min(1.0, float(score))), 4),
                )
            )
        return chunks

    def delete_document(self, department_slug: str, document_id: int) -> None:
        connection = self._connect()
        try:
            with connection.cursor() as cursor:
                table = self._ensure_table(cursor, department_slug)
                cursor.execute(
                    sql.SQL("DELETE FROM {} WHERE document_id = %s").format(
                        sql.Identifier(table)
                    ),
                    (document_id,),
                )
        except VectorStoreError:
            raise
        except Exception as exc:  # noqa: BLE001
            raise VectorStoreError(f"pgvector delete failed: {exc}") from exc
        finally:
            connection.close()

    def delete_department(self, department_slug: str) -> None:
        connection = self._connect()
        try:
            with connection.cursor() as cursor:
                table = self._table_name(department_slug)
                cursor.execute(sql.SQL("DROP TABLE IF EXISTS {}").format(sql.Identifier(table)))
        except Exception as exc:  # noqa: BLE001
            raise VectorStoreError(f"pgvector table delete failed: {exc}") from exc
        finally:
            connection.close()
