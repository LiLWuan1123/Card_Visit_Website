import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

CODE_PATTERN = r"^[A-Za-z0-9][A-Za-z0-9_.-]*$"


def _upper(v: str | None) -> str | None:
    return v.strip().upper() if isinstance(v, str) else v


class CompanyOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    code: str
    name: str
    display_name: str | None
    logo_path: str | None
    website: str | None
    email: str | None
    phone: str | None
    address: str | None
    tax_code: str | None
    brand_settings: dict
    status: str
    created_at: datetime
    updated_at: datetime


class CompanyListItem(CompanyOut):
    member_count: int = 0


class CompanyBase(BaseModel):
    name: str | None = Field(None, min_length=1, max_length=255)
    display_name: str | None = Field(None, max_length=255)
    logo_path: str | None = Field(None, max_length=500)
    website: str | None = Field(None, max_length=255)
    email: str | None = Field(None, max_length=255)
    phone: str | None = Field(None, max_length=30)
    address: str | None = Field(None, max_length=500)
    tax_code: str | None = Field(None, max_length=30)
    # Cấu hình thương hiệu: màu chính/phụ, font... (frontend tự định nghĩa khóa).
    brand_settings: dict | None = None


class CompanyCreate(CompanyBase):
    code: str = Field(min_length=1, max_length=50, pattern=CODE_PATTERN)
    name: str = Field(min_length=1, max_length=255)

    _code_upper = field_validator("code")(classmethod(lambda cls, v: _upper(v)))


class CompanyUpdate(CompanyBase):
    model_config = ConfigDict(extra="forbid")

    code: str | None = Field(None, min_length=1, max_length=50, pattern=CODE_PATTERN)

    _code_upper = field_validator("code")(classmethod(lambda cls, v: _upper(v)))


class StatusUpdate(BaseModel):
    status: Literal["ACTIVE", "INACTIVE"]
