import re
import unicodedata
import uuid
from pathlib import Path

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from .. import models, schemas
from ..config import settings
from ..db import get_db
from ..rag.embeddings import EmbeddingError
from ..rag.extract import ExtractionError, is_supported
from ..rag.vectorstores.base import VectorStoreError
from ..rag.vectorstores.factory import SUPPORTED_BACKENDS, get_vector_store
from ..security import get_current_user, is_department_member, require_admin
from ..services.ingestion import IngestionError, ingest_path

router = APIRouter(tags=["departments"])

VISIBILITIES = {"public", "internal", "department"}


def slugify(value: str) -> str:
    normalized = unicodedata.normalize("NFKD", value).encode("ascii", "ignore").decode("ascii")
    slug = re.sub(r"[^a-zA-Z0-9]+", "-", normalized).strip("-").lower()
    return slug or uuid.uuid4().hex[:8]


def _document_counts(db: Session) -> dict[int, int]:
    rows = db.execute(
        select(models.Document.department_id, func.count(models.Document.id)).group_by(
            models.Document.department_id
        )
    ).all()
    return {department_id: count for department_id, count in rows}


def _department_out(department, count: int, user: models.User) -> schemas.DepartmentOut:
    return schemas.DepartmentOut(
        id=department.id,
        name=department.name,
        slug=department.slug,
        description=department.description,
        backend=department.backend,
        document_count=count,
        is_member=is_department_member(user, department),
    )


@router.get("/departments", response_model=list[schemas.DepartmentOut])
def list_departments(
    user: models.User = Depends(get_current_user), db: Session = Depends(get_db)
):
    departments = db.scalars(select(models.Department).order_by(models.Department.name)).all()
    counts = _document_counts(db)
    return [
        _department_out(department, counts.get(department.id, 0), user)
        for department in departments
    ]


@router.post(
    "/departments",
    response_model=schemas.DepartmentOut,
    status_code=status.HTTP_201_CREATED,
)
def create_department(
    payload: schemas.DepartmentCreate,
    user: models.User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    base_slug = slugify(payload.name)
    slug = base_slug
    counter = 2
    while db.scalar(select(models.Department).where(models.Department.slug == slug)):
        slug = f"{base_slug}-{counter}"
        counter += 1

    department = models.Department(
        name=payload.name.strip(),
        slug=slug,
        description=payload.description.strip(),
        backend=payload.backend,
    )
    db.add(department)
    db.commit()
    db.refresh(department)
    return _department_out(department, 0, user)


@router.delete("/departments/{department_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_department(
    department_id: int,
    user: models.User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    department = db.get(models.Department, department_id)
    if department is None:
        raise HTTPException(status_code=404, detail="Department not found")

    if department.backend not in SUPPORTED_BACKENDS:
        raise HTTPException(status_code=400, detail="Department has an invalid vector backend")

    try:
        get_vector_store(department.backend).delete_department(department.slug)
    except VectorStoreError as exc:
        raise HTTPException(
            status_code=502,
            detail=f"Could not remove the department's vector store: {exc}",
        ) from exc

    for document in department.documents:
        try:
            Path(document.stored_path).unlink(missing_ok=True)
        except OSError:
            pass

    db.delete(department)
    db.commit()


@router.post(
    "/departments/{department_id}/documents",
    response_model=schemas.DocumentOut,
    status_code=status.HTTP_201_CREATED,
)
async def upload_document(
    department_id: int,
    file: UploadFile = File(...),
    visibility: str = Form("internal"),
    user: models.User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    department = db.get(models.Department, department_id)
    if department is None:
        raise HTTPException(status_code=404, detail="Department not found")
    if visibility not in VISIBILITIES:
        raise HTTPException(status_code=422, detail="Visibility must be public, internal, or department.")

    original_name = Path(file.filename or "document.txt").name[:200]
    if not is_supported(original_name):
        raise HTTPException(
            status_code=415,
            detail="Unsupported file type. Upload a PDF, DOCX, TXT, or MD file.",
        )

    data = await file.read()
    max_bytes = settings.max_upload_mb * 1024 * 1024
    if len(data) > max_bytes:
        raise HTTPException(
            status_code=413,
            detail=f"File exceeds the {settings.max_upload_mb} MB upload limit.",
        )
    if not data:
        raise HTTPException(status_code=422, detail="The uploaded file is empty.")

    suffix = Path(original_name).suffix.lower()
    stored_path = settings.uploads_path / f"{uuid.uuid4().hex}{suffix}"

    try:
        stored_path.write_bytes(data)
    except OSError as exc:
        raise HTTPException(status_code=500, detail=f"Could not store the uploaded file: {exc}") from exc

    document = None
    try:
        document = ingest_path(
            db,
            department=department,
            stored_path=str(stored_path),
            filename=original_name,
            content_type=file.content_type or "",
            visibility=visibility,
            uploaded_by_id=user.id,
        )
        db.commit()
        db.refresh(document)
        return document
    except ExtractionError as exc:
        db.rollback()
        stored_path.unlink(missing_ok=True)
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except (EmbeddingError, VectorStoreError, IngestionError) as exc:
        db.rollback()
        stored_path.unlink(missing_ok=True)
        if document is not None:
            try:
                get_vector_store(department.backend).delete_document(department.slug, document.id)
            except VectorStoreError:
                pass
        raise HTTPException(status_code=502, detail=str(exc)) from exc


@router.get(
    "/departments/{department_id}/documents",
    response_model=list[schemas.DocumentOut],
)
def list_documents(
    department_id: int,
    user: models.User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    department = db.get(models.Department, department_id)
    if department is None:
        raise HTTPException(status_code=404, detail="Department not found")
    return db.scalars(
        select(models.Document)
        .where(models.Document.department_id == department_id)
        .order_by(models.Document.created_at.desc())
    ).all()


@router.delete("/documents/{document_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_document(
    document_id: int,
    user: models.User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    document = db.get(models.Document, document_id)
    if document is None:
        raise HTTPException(status_code=404, detail="Document not found")

    department = document.department
    try:
        get_vector_store(department.backend).delete_document(department.slug, document.id)
    except VectorStoreError as exc:
        raise HTTPException(
            status_code=502,
            detail=f"Could not remove document vectors: {exc}",
        ) from exc

    try:
        Path(document.stored_path).unlink(missing_ok=True)
    except OSError:
        pass

    db.delete(document)
    db.commit()
