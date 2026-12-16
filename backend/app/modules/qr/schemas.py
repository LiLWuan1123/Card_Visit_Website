import uuid
from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

QrStatus = Literal["INACTIVE", "ACTIVE", "SUSPENDED", "EXPIRED", "REVOKED"]


class QrOut(BaseModel):
    id: uuid.UUID
    token: str
    # Trạng thái thực tế (đã tính expires_at), dùng để hiển thị.
    status: QrStatus
    stored_status: QrStatus
    public_url: str
    activated_at: datetime | None
    expires_at: datetime | None
    suspended_at: datetime | None
    revoked_at: datetime | None
    status_reason: str | None
    created_at: datetime


class ProfileQrOut(BaseModel):
    profile_id: uuid.UUID
    current: QrOut | None
    # Các QR trước đây (đã thu hồi / hết hạn). Chỉ Super Admin thấy.
    history: list[QrOut]
    can_manage: bool


class QrListItem(QrOut):
    profile_id: uuid.UUID
    company_id: uuid.UUID
    full_name: str | None
    user_email: str
    employee_code: str | None
    department_name: str | None
    employment_status: str
    profile_status: str
    public_mode: str
    scan_count: int
    last_scanned_at: datetime | None


class QrReason(BaseModel):
    model_config = ConfigDict(extra="forbid")

    reason: str | None = Field(None, max_length=500)


class QrRevoke(BaseModel):
    model_config = ConfigDict(extra="forbid")

    reason: str = Field(min_length=1, max_length=500)


class QrReissue(BaseModel):
    model_config = ConfigDict(extra="forbid")

    activate: bool = True


class QrExpiry(BaseModel):
    model_config = ConfigDict(extra="forbid")

    # None = bỏ hạn.
    expires_at: datetime | None


class ScanDay(BaseModel):
    date: date
    count: int


class ScanItem(BaseModel):
    id: int
    scanned_at: datetime
    ip_address: str | None
    user_agent: str | None
    referer: str | None
    outcome: str
    token_tail: str


class ScanStats(BaseModel):
    total: int
    last_30_days: int
    unique_ips_30_days: int
    by_outcome: dict[str, int]
    by_day: list[ScanDay]
    ip_retention_months: int
    items: list[ScanItem]
    page: int
    page_size: int
    items_total: int
