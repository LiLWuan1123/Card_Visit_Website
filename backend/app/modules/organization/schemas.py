import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.modules.companies.schemas import CODE_PATTERN, _upper


class _Out(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    company_id: uuid.UUID
    code: str
    name: str
    status: str
    created_at: datetime
    updated_at: datetime


class BrandOut(_Out):
    logo_path: str | None


class DepartmentOut(_Out):
    parent_id: uuid.UUID | None


class PositionOut(_Out):
    name_en: str | None


class _Create(BaseModel):
    code: str = Field(min_length=1, max_length=50, pattern=CODE_PATTERN)
    name: str = Field(min_length=1, max_length=255)

    _code_upper = field_validator("code")(classmethod(lambda cls, v: _upper(v)))


class _Update(BaseModel):
    model_config = ConfigDict(extra="forbid")

    code: str | None = Field(None, min_length=1, max_length=50, pattern=CODE_PATTERN)
    name: str | None = Field(None, min_length=1, max_length=255)
    status: Literal["ACTIVE", "INACTIVE"] | None = None

    _code_upper = field_validator("code")(classmethod(lambda cls, v: _upper(v)))


class BrandCreate(_Create):
    logo_path: str | None = Field(None, max_length=500)


class BrandUpdate(_Update):
    logo_path: str | None = Field(None, max_length=500)


class DepartmentCreate(_Create):
    parent_id: uuid.UUID | None = None


class DepartmentUpdate(_Update):
    parent_id: uuid.UUID | None = None


class PositionCreate(_Create):
    name_en: str | None = Field(None, max_length=255)


class PositionUpdate(_Update):
    name_en: str | None = Field(None, max_length=255)
