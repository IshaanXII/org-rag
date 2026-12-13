import argparse
import logging
import shutil
import sys
import uuid
from pathlib import Path

from sqlalchemy import select

from . import models
from .config import settings
from .db import Base, SessionLocal, engine
from .rag.embeddings import EmbeddingError
from .rag.extract import ExtractionError, SUPPORTED_EXTENSIONS
from .rag.vectorstores.base import VectorStoreError
from .rag.vectorstores.factory import get_vector_store
from .seed import seed_core
from .services.ingestion import IngestionError, ingest_path


def gather_files(paths: list[str]) -> list[Path]:
    files: list[Path] = []
    for raw in paths:
        path = Path(raw)
        if path.is_dir():
            files.extend(
                sorted(
                    candidate
                    for candidate in path.rglob("*")
                    if candidate.is_file() and candidate.suffix.lower() in SUPPORTED_EXTENSIONS
                )
            )
        elif path.is_file():
            files.append(path)
        else:
            print(f"Skipping missing path: {path}")
    return files


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Bulk-ingest documents into a department knowledge base."
    )
    parser.add_argument("--department", required=True, help="Department slug, e.g. hr")
    parser.add_argument(
        "--visibility",
        default="internal",
        choices=["public", "internal", "department"],
        help="Access level applied to every ingested document.",
    )
    parser.add_argument(
        "--uploader",
        default=None,
        help="Email of the user recorded as uploader (optional).",
    )
    parser.add_argument(
        "--force",
        action="store_true",
        help="Re-ingest files whose names already exist in the department.",
    )
    parser.add_argument("paths", nargs="+", help="Files or directories to ingest.")
    args = parser.parse_args()

    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    Base.metadata.create_all(bind=engine)
    with SessionLocal() as db:
        seed_core(db)
        department = db.scalar(
            select(models.Department).where(models.Department.slug == args.department.lower())
        )
        if department is None:
            print(f"Unknown department '{args.department}'.", file=sys.stderr)
            sys.exit(2)

        uploader = None
        if args.uploader:
            uploader = db.scalar(
                select(models.User).where(models.User.email == args.uploader.strip().lower())
            )
            if uploader is None:
                print(f"Unknown uploader '{args.uploader}'.", file=sys.stderr)
                sys.exit(2)

        files = gather_files(args.paths)
        if not files:
            print("No supported files found (PDF, DOCX, TXT, MD).", file=sys.stderr)
            sys.exit(2)

        succeeded = 0
        failed = 0
        for path in files:
            name = path.name[:200]
            existing = db.scalar(
                select(models.Document).where(
                    models.Document.department_id == department.id,
                    models.Document.filename == name,
                )
            )
            if existing and not args.force:
                print(f"Skipping '{name}' (already ingested; use --force to replace).")
                continue

            if existing is not None:
                try:
                    get_vector_store(department.backend).delete_document(
                        department.slug, existing.id
                    )
                except VectorStoreError as exc:
                    print(f"Failed to replace '{name}': {exc}", file=sys.stderr)
                    failed += 1
                    continue
                if existing.stored_path:
                    Path(existing.stored_path).unlink(missing_ok=True)
                db.delete(existing)
                db.commit()

            stored_path = settings.uploads_path / f"{uuid.uuid4().hex}{path.suffix.lower()}"
            try:
                shutil.copyfile(path, stored_path)
            except OSError as exc:
                print(f"Failed to copy '{name}': {exc}", file=sys.stderr)
                failed += 1
                continue

            document = None
            try:
                document = ingest_path(
                    db,
                    department=department,
                    stored_path=str(stored_path),
                    filename=name,
                    content_type="",
                    visibility=args.visibility,
                    uploaded_by_id=uploader.id if uploader else None,
                )
                db.commit()
                print(
                    f"Ingested '{name}' into {department.name} as {args.visibility} "
                    f"({document.chunk_count} chunks)."
                )
                succeeded += 1
            except (ExtractionError, EmbeddingError, VectorStoreError, IngestionError) as exc:
                db.rollback()
                stored_path.unlink(missing_ok=True)
                print(f"Failed '{name}': {exc}", file=sys.stderr)
                if document is not None:
                    try:
                        get_vector_store(department.backend).delete_document(
                            department.slug, document.id
                        )
                    except Exception:  # noqa: BLE001
                        pass
                failed += 1

        print(f"Done. {succeeded} succeeded, {failed} failed. Data directory: {settings.data_dir}")
        if failed:
            sys.exit(1)


if __name__ == "__main__":
    main()
