import uuid
from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

ProfileStatus = Literal["ACTIVE", "LOCKED", "ARCHIVED"]


class ProfileData(BaseModel):
    """Dữ liệu người dùng nhập. Nhóm business do hệ thống điền từ tổ chức."""

    model_config = ConfigDict(extra="ignore")

    personal: dict[str, Any] = Field(default_factory=dict)
    contact: dict[str, Any] = Field(default_factory=dict)
    extra: dict[str, Any] = Field(default_factory=dict)
    visibility: dict[str, dict[str, bool]] = Field(default_factory=dict)


class ProfileCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    company_id: uuid.UUID
    # Chỉ Super Admin: tạo hộ nhân viên. Bỏ trống ⇒ tạo cho chính mình.
    user_id: uuid.UUID | None = None
    brand_id: uuid.UUID | None = None
    # Mẫu danh thiếp (version mới nhất của một mẫu công ty được dùng). Bỏ trống ⇒ mẫu mặc định.
    template_version_id: uuid.UUID | None = None
    data: ProfileData
    change_note: str | None = Field(None, max_length=500)


class ProfileUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    lock_version: int
    brand_id: uuid.UUID | None = None
    # Không gửi ⇒ giữ mẫu hiện tại.
    template_version_id: uuid.UUID | None = None
    data: ProfileData
    change_note: str | None = Field(None, max_length=500)


class TemplateChange(BaseModel):
    model_config = ConfigDict(extra="forbid")

    lock_version: int
    template_version_id: uuid.UUID
    change_note: str | None = Field(None, max_length=500)


class ProfileTemplateInfo(BaseModel):
    """Mẫu hồ sơ đang dùng. `is_default`: hồ sơ chưa chọn mẫu, dùng mẫu mặc định công ty."""

    template_id: uuid.UUID
    template_name: str
    template_status: str
    version_id: uuid.UUID
    version_number: int
    is_default: bool
    # Mẫu đã có version mới hơn (hồ sơ vẫn giữ version cũ cho tới khi đổi).
    latest_version_id: uuid.UUID | None
    latest_version_number: int | None


class ProfileSettingsUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    is_public: bool | None = None
    employee_can_edit: bool | None = None
    brand_id: uuid.UUID | None = None


class ProfileStatusUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    status: ProfileStatus
    reason: str | None = Field(None, max_length=500)


class RestoreRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    lock_version: int
    change_note: str | None = Field(None, max_length=500)


class QrBrief(BaseModel):
    id: uuid.UUID
    token: str
    status: str
    expires_at: datetime | None


class VersionSummary(BaseModel):
    id: uuid.UUID
    version_number: int
    source: str
    change_note: str | None
    created_at: datetime
    created_by: uuid.UUID | None
    created_by_name: str | None
    restored_from_id: uuid.UUID | None
    restored_from_number: int | None
    is_current: bool


class VersionDetail(VersionSummary):
    data: dict
    template_version_id: uuid.UUID | None


class ProfileSummary(BaseModel):
    id: uuid.UUID
    company_id: uuid.UUID
    company_name: str
    user_id: uuid.UUID
    user_email: str
    full_name: str | None
    department_name: str | None
    position_name: str | None
    employee_code: str | None
    employment_status: str
    status: str
    is_public: bool
    employee_can_edit: bool
    public_mode: str
    version_number: int | None
    updated_at: datetime
    qr: QrBrief | None


class ProfileDetail(ProfileSummary):
    membership_id: uuid.UUID
    brand_id: uuid.UUID | None
    lock_version: int
    created_at: datetime
    can_edit: bool
    can_change_template: bool
    can_download_pdf: bool
    template: ProfileTemplateInfo | None
    current_version: VersionDetail | None


class ProfileOption(BaseModel):
    """Công ty người dùng chưa có hồ sơ (để tạo mới) + dữ liệu điền sẵn."""

    company_id: uuid.UUID
    company_name: str
    membership_id: uuid.UUID
    prefill: dict


class FieldChange(BaseModel):
    group: str
    field_key: str
    old: Any
    new: Any


class VersionCompare(BaseModel):
    from_version: VersionSummary
    to_version: VersionSummary
    changes: list[FieldChange]
