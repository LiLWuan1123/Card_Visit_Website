import uuid
from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, EmailStr, Field

EmploymentStatus = Literal["ACTIVE", "ON_LEAVE", "TERMINATED"]


class MemberOut(BaseModel):
    id: uuid.UUID
    company_id: uuid.UUID
    user_id: uuid.UUID
    email: str
    full_name: str
    phone: str | None
    user_status: str
    role_id: uuid.UUID
    role_code: str
    department_id: uuid.UUID | None
    department_name: str | None
    position_id: uuid.UUID | None
    position_name: str | None
    employee_code: str | None
    start_date: date | None
    end_date: date | None
    employment_status: str
    has_profile: bool
    created_at: datetime


class MemberCreate(BaseModel):
    """Thêm nhân viên: email chưa có tài khoản ⇒ tạo mới (cần full_name);
    email đã có ⇒ liên kết tài khoản sẵn có (không đổi mật khẩu)."""

    email: EmailStr
    full_name: str | None = Field(None, min_length=1, max_length=150)
    phone: str | None = Field(None, max_length=30)
    department_id: uuid.UUID | None = None
    position_id: uuid.UUID | None = None
    employee_code: str | None = Field(None, max_length=50)
    start_date: date | None = None


class MemberCreated(BaseModel):
    member: MemberOut
    created_user: bool
    # Chỉ có khi tạo tài khoản mới; hiển thị 1 lần để Super Admin trao cho nhân viên.
    temp_password: str | None = None


class MemberUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    department_id: uuid.UUID | None = None
    position_id: uuid.UUID | None = None
    employee_code: str | None = Field(None, max_length=50)
    start_date: date | None = None
    end_date: date | None = None
    employment_status: EmploymentStatus | None = None


class MemberRoleUpdate(BaseModel):
    role_id: uuid.UUID
