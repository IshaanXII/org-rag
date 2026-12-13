from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

Visibility = Literal["public", "internal", "department"]
VectorBackend = Literal["chroma", "qdrant", "pgvector"]
Role = Literal["admin", "employee"]


class DepartmentRef(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    slug: str


class UserOut(BaseModel):
    id: int
    email: str
    full_name: str
    role: Role
    is_active: bool
    departments: list[DepartmentRef]


class TokenWithUser(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserOut


class DepartmentOut(BaseModel):
    id: int
    name: str
    slug: str
    description: str
    backend: VectorBackend
    document_count: int
    is_member: bool


class DepartmentCreate(BaseModel):
    name: str = Field(min_length=2, max_length=120)
    description: str = Field(default="", max_length=1000)
    backend: VectorBackend = "chroma"


class DocumentOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    department_id: int
    filename: str
    content_type: str
    size_bytes: int
    visibility: Visibility
    chunk_count: int
    created_at: datetime


class UserCreate(BaseModel):
    email: str = Field(pattern=r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
    full_name: str = Field(min_length=2, max_length=120)
    password: str = Field(min_length=8, max_length=128)
    role: Role = "employee"
    department_ids: list[int] = Field(default_factory=list)


class UserUpdate(BaseModel):
    role: Role | None = None
    is_active: bool | None = None
    department_ids: list[int] | None = None
    password: str | None = Field(default=None, min_length=8, max_length=128)


class PasswordChange(BaseModel):
    current_password: str = Field(min_length=1, max_length=128)
    new_password: str = Field(min_length=8, max_length=128)


class ChatRequest(BaseModel):
    message: str = Field(min_length=1, max_length=4000)
    conversation_id: int | None = None
    department_slugs: list[str] | None = None


class SourceOut(BaseModel):
    n: int
    chunk_id: str
    document_id: int
    department: str
    department_slug: str
    filename: str
    chunk_index: int
    visibility: Visibility
    snippet: str
    score: float


class ChatResponse(BaseModel):
    conversation_id: int
    answer: str
    sources: list[SourceOut]
    agents_used: list[str]
    warnings: list[str] = Field(default_factory=list)


class MessageOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    role: str
    content: str
    sources: list[SourceOut] | None = None
    agents_used: list[str] | None = None
    warnings: list[str] | None = None
    created_at: datetime


class ConversationOut(BaseModel):
    id: int
    title: str
    created_at: datetime
    updated_at: datetime
    message_count: int


class ConversationDetail(BaseModel):
    id: int
    title: str
    messages: list[MessageOut]


class HealthOut(BaseModel):
    status: str
    app: str
    version: str
