"""Cài đặt hệ thống: giá trị mặc định lấy từ biến môi trường, Super Admin ghi đè trong DB.

Mỗi khóa là một dòng trong bảng system_settings. Thiếu dòng ⇒ dùng mặc định.
"""

import uuid
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, field_validator
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.modules.system.models import SystemSetting

_URL_PREFIXES = ("http://", "https://")


def _clean_text(value: str | None) -> str | None:
    if value is None:
        return None
    value = value.strip()
    return value or None


class SystemSettings(BaseModel):
    """Giá trị hiệu lực của toàn bộ cài đặt."""

    # Địa chỉ gốc in trong QR: <public_base_url>/card/<token>.
    public_base_url: str
    # Số tháng giữ IP lượt quét QR (quyết định #8: 12 tháng).
    qr_scan_ip_retention_months: int = Field(ge=1, le=24)
    # Dung lượng ảnh upload tối đa (MB).
    max_upload_mb: int = Field(ge=1, le=20)
    # Thông báo trên trang QR của nhân viên đã nghỉ (bỏ trống ⇒ câu mặc định của giao diện).
    left_company_message: str | None = Field(None, max_length=500)
    # Thông tin liên hệ hiện trên trang QR bị khóa / không hợp lệ.
    support_contact: str | None = Field(None, max_length=255)


class SystemSettingsUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    public_base_url: str | None = Field(None, max_length=255)
    qr_scan_ip_retention_months: int | None = Field(None, ge=1, le=24)
    max_upload_mb: int | None = Field(None, ge=1, le=20)
    left_company_message: str | None = Field(None, max_length=500)
    support_contact: str | None = Field(None, max_length=255)

    @field_validator("public_base_url")
    @classmethod
    def _check_url(cls, v: str | None) -> str | None:
        v = _clean_text(v)
        if v is None:
            return None
        if not v.startswith(_URL_PREFIXES) or " " in v or "?" in v or "#" in v:
            raise ValueError("Địa chỉ phải bắt đầu bằng http:// hoặc https://")
        return v.rstrip("/")

    @field_validator("left_company_message", "support_contact")
    @classmethod
    def _strip(cls, v: str | None) -> str | None:
        return _clean_text(v)


# Khóa được phép bỏ trống (None = dùng mặc định của giao diện).
NULLABLE_KEYS = {"left_company_message", "support_contact"}


def defaults() -> dict[str, Any]:
    env = get_settings()
    return {
        "public_base_url": env.public_base_url.rstrip("/"),
        "qr_scan_ip_retention_months": env.qr_scan_ip_retention_months,
        "max_upload_mb": env.max_upload_mb,
        "left_company_message": None,
        "support_contact": None,
    }


async def stored_values(db: AsyncSession) -> dict[str, Any]:
    rows = (await db.execute(select(SystemSetting))).scalars().all()
    return {r.key: r.value for r in rows if r.key in SystemSettings.model_fields}


async def get_system_settings(db: AsyncSession) -> SystemSettings:
    values = defaults()
    for key, value in (await stored_values(db)).items():
        if value is not None or key in NULLABLE_KEYS:
            values[key] = value
    try:
        return SystemSettings(**values)
    except ValueError:
        # Dữ liệu trong DB hỏng ⇒ không làm sập hệ thống, quay về mặc định.
        return SystemSettings(**defaults())


async def update_system_settings(
    db: AsyncSession, changes: dict[str, Any], actor_id: uuid.UUID
) -> tuple[dict, dict]:
    """Ghi các khóa thay đổi. Trả (giá trị cũ, giá trị mới) của các khóa thực sự đổi."""
    current = (await get_system_settings(db)).model_dump()
    old, new = {}, {}
    for key, value in changes.items():
        if key not in NULLABLE_KEYS and value is None:
            continue  # khóa bắt buộc: None = giữ nguyên
        if current.get(key) == value:
            continue
        row = await db.get(SystemSetting, key)
        if row is None:
            db.add(SystemSetting(key=key, value=value, updated_by=actor_id))
        else:
            row.value = value
            row.updated_by = actor_id
        old[key], new[key] = current.get(key), value
    await db.flush()
    return old, new
