import uuid
from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator


class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    email: str
    full_name: str
    phone: str | None
    avatar_path: str | None
    is_super_admin: bool
    status: str
    must_change_password: bool
    preferred_locale: str
    locked_until: datetime | None
    last_login_at: datetime | None
    created_at: datetime


class UserMembershipOut(BaseModel):
    membership_id: uuid.UUID
    company_id: uuid.UUID
    company_code: str
    company_name: str
    role_code: str
    employment_status: str
    department_name: str | None
    position_name: str | None
    employee_code: str | None
    start_date: date | None
    end_date: date | None


class UserDetail(UserOut):
    memberships: list[UserMembershipOut] = []


class UserCreate(BaseModel):
    email: EmailStr
    full_name: str = Field(min_length=1, max_length=150)
    phone: str | None = Field(None, max_length=30)
    is_super_admin: bool = False
    preferred_locale: Literal["vi", "en"] = "vi"


class UserCreated(BaseModel):
    user: UserDetail
    # Mật khẩu tạm chỉ trả về một lần; người dùng phải đổi ở lần đăng nhập đầu.
    temp_password: str


class UserUpdate(BaseModel):
    """Email đổi qua PATCH /users/{id}/email."""

    model_config = ConfigDict(extra="forbid")

    full_name: str | None = Field(None, min_length=1, max_length=150)
    phone: str | None = Field(None, max_length=30)
    avatar_path: str | None = Field(None, max_length=500)
    preferred_locale: Literal["vi", "en"] | None = None
    is_super_admin: bool | None = None


class UserStatusUpdate(BaseModel):
    status: Literal["ACTIVE", "LOCKED", "DISABLED"]
    reason: str | None = Field(None, max_length=500)


class EmailChange(BaseModel):
    email: EmailStr


class TempPasswordResponse(BaseModel):
    temp_password: str


class LoginHistoryOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    email_attempted: str
    success: bool
    failure_reason: str | None
    ip_address: str | None
    user_agent: str | None
    created_at: datetime

    @field_validator("ip_address", mode="before")
    @classmethod
    def _ip_to_str(cls, v):
        return str(v) if v is not None else None


class LookupResponse(BaseModel):
    exists: bool
    user: UserOut | None = None
