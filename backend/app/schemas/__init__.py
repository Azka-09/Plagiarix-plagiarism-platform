from datetime import datetime
from typing import Generic, Literal, TypeVar

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator

T = TypeVar("T")

RoleName = Literal["admin", "teacher", "student"]
AnalysisTypeName = Literal["document", "cross_lingual", "code", "combined"]


class Page(BaseModel, Generic[T]):
    items: list[T]
    total: int
    page: int
    page_size: int


class RegisterRequest(BaseModel):
    email: EmailStr
    full_name: str = Field(min_length=2, max_length=120)
    password: str = Field(min_length=8, max_length=128)

    @field_validator("password")
    @classmethod
    def strong_password(cls, value: str) -> str:
        if not any(c.isdigit() for c in value) or not any(c.isalpha() for c in value):
            raise ValueError("Password must contain letters and numbers.")
        return value

    @field_validator("full_name")
    @classmethod
    def strip_name(cls, value: str) -> str:
        return value.strip()


class LoginRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=1, max_length=128)


class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    email: str
    full_name: str
    role: RoleName
    is_active: bool
    created_at: datetime
    last_login_at: datetime | None = None


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"  # noqa: S105
    user: UserOut


class UserUpdate(BaseModel):
    role: RoleName | None = None
    is_active: bool | None = None
    full_name: str | None = Field(default=None, min_length=2, max_length=120)


class StartAnalysisRequest(BaseModel):
    submission_id: int


class CompareRequest(BaseModel):
    left_id: int
    right_id: int


class DatasetUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=2, max_length=200)
    description: str | None = Field(default=None, max_length=2000)
    is_active: bool | None = None


class RuntimeSettings(BaseModel):
    semantic_threshold: float = Field(ge=0.3, le=0.99)
    lexical_threshold: float = Field(ge=0.2, le=0.99)
    code_threshold: float = Field(ge=0.2, le=0.99)
    retrieval_top_k: int = Field(ge=1, le=50)
    max_followup_rounds: int = Field(ge=0, le=5)
