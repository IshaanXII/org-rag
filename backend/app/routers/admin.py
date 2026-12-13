from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from .. import models, schemas
from ..db import get_db
from ..security import hash_password, require_admin, to_user_out

router = APIRouter(prefix="/admin", tags=["admin"])


def _resolve_departments(db: Session, department_ids: list[int]) -> list[models.Department]:
    unique_ids = sorted(set(department_ids))
    if not unique_ids:
        return []
    departments = db.scalars(
        select(models.Department).where(models.Department.id.in_(unique_ids))
    ).all()
    if len(departments) != len(unique_ids):
        raise HTTPException(status_code=400, detail="One or more departments do not exist")
    return list(departments)


@router.get("/users", response_model=list[schemas.UserOut])
def list_users(
    admin: models.User = Depends(require_admin), db: Session = Depends(get_db)
):
    users = db.scalars(select(models.User).order_by(models.User.full_name)).all()
    return [to_user_out(user) for user in users]


@router.post("/users", response_model=schemas.UserOut, status_code=status.HTTP_201_CREATED)
def create_user(
    payload: schemas.UserCreate,
    admin: models.User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    email = payload.email.strip().lower()
    if db.scalar(select(models.User).where(models.User.email == email)):
        raise HTTPException(status_code=409, detail="A user with this email already exists")

    departments = _resolve_departments(db, payload.department_ids)
    user = models.User(
        email=email,
        full_name=payload.full_name.strip(),
        hashed_password=hash_password(payload.password),
        role=payload.role,
        departments=departments,
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    return to_user_out(user)


@router.patch("/users/{user_id}", response_model=schemas.UserOut)
def update_user(
    user_id: int,
    payload: schemas.UserUpdate,
    admin: models.User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    user = db.get(models.User, user_id)
    if user is None:
        raise HTTPException(status_code=404, detail="User not found")

    if user.id == admin.id:
        if payload.role is not None and payload.role != "admin":
            raise HTTPException(status_code=400, detail="You cannot remove your own admin role")
        if payload.is_active is False:
            raise HTTPException(status_code=400, detail="You cannot deactivate your own account")

    if payload.role is not None:
        user.role = payload.role
    if payload.is_active is not None:
        user.is_active = payload.is_active
    if payload.department_ids is not None:
        user.departments = _resolve_departments(db, payload.department_ids)
    if payload.password:
        user.hashed_password = hash_password(payload.password)

    db.commit()
    db.refresh(user)
    return to_user_out(user)
