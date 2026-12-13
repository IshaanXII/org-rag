from datetime import datetime, timedelta, timezone

from fastapi import Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer
from jose import JWTError, jwt
from passlib.context import CryptContext
from sqlalchemy.orm import Session

from . import models
from .config import settings
from .db import get_db

pwd_context = CryptContext(schemes=["pbkdf2_sha256"], deprecated="auto")
oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/api/auth/login")


def hash_password(password: str) -> str:
    return pwd_context.hash(password)


def verify_password(password: str, hashed: str) -> bool:
    return pwd_context.verify(password, hashed)


def create_access_token(subject: str) -> str:
    expire = datetime.now(timezone.utc) + timedelta(minutes=settings.access_token_expire_minutes)
    payload = {"sub": subject, "exp": expire}
    return jwt.encode(payload, settings.secret_key, algorithm="HS256")


def get_current_user(
    token: str = Depends(oauth2_scheme), db: Session = Depends(get_db)
) -> models.User:
    credentials_error = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Could not validate credentials",
        headers={"WWW-Authenticate": "Bearer"},
    )
    try:
        payload = jwt.decode(token, settings.secret_key, algorithms=["HS256"])
        user_id = int(payload.get("sub", 0))
    except (JWTError, TypeError, ValueError):
        raise credentials_error

    user = db.get(models.User, user_id)
    if user is None or not user.is_active:
        raise credentials_error
    return user


def require_admin(user: models.User = Depends(get_current_user)) -> models.User:
    if user.role != "admin":
        raise HTTPException(status_code=403, detail="Administrator access required")
    return user


def is_department_member(user: models.User, department: models.Department) -> bool:
    return user.role == "admin" or any(d.id == department.id for d in user.departments)


def allowed_visibilities(user: models.User, department: models.Department) -> list[str]:
    visibilities = ["public", "internal"]
    if is_department_member(user, department):
        visibilities.append("department")
    return visibilities


def accessible_department_ids(user: models.User, departments: list[models.Department]) -> set[int]:
    if user.role == "admin":
        return {department.id for department in departments}
    member_ids = {department.id for department in user.departments}
    return {department.id for department in departments if department.id in member_ids}


def to_user_out(user: models.User):
    from .schemas import UserOut

    return UserOut(
        id=user.id,
        email=user.email,
        full_name=user.full_name,
        role=user.role,
        is_active=user.is_active,
        departments=[
            {"id": department.id, "name": department.name, "slug": department.slug}
            for department in sorted(user.departments, key=lambda d: d.name)
        ],
    )
