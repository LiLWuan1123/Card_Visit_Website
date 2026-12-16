import uuid

from pydantic import BaseModel, ConfigDict, EmailStr, Field


class LoginRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=1, max_length=128)


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    expires_in: int
    password_change_required: bool


class ChangePasswordRequest(BaseModel):
    current_password: str = Field(min_length=1, max_length=128)
    new_password: str = Field(min_length=1, max_length=128)


class MeCompany(BaseModel):
    id: uuid.UUID
    code: str
    name: str
    display_name: str | None
    logo_path: str | None
    status: str
    membership_id: uuid.UUID
    role_code: str
    employment_status: str
    permissions: list[str]


class MeResponse(BaseModel):
    id: uuid.UUID
    email: str
    full_name: str
    phone: str | None
    avatar_path: str | None
    is_super_admin: bool
    preferred_locale: str
    must_change_password: bool
    # Quyền toàn hệ thống (Super Admin: mọi mã quyền; Nhân viên: rỗng).
    permissions: list[str]
    # Công ty mình có membership còn hiệu lực (Nhân viên chỉ chọn được trong danh sách này).
    companies: list[MeCompany]


class UpdateMeRequest(BaseModel):
    """Email không có ở đây: chỉ Super Admin đổi được email đăng nhập."""

    model_config = ConfigDict(extra="forbid")

    full_name: str | None = Field(None, min_length=1, max_length=150)
    phone: str | None = Field(None, max_length=30)
    avatar_path: str | None = Field(None, max_length=500)
    preferred_locale: str | None = Field(None, pattern="^(vi|en)$")
