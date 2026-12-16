"""Ghi phiên bản hồ sơ: mỗi lần lưu tạo phiên bản mới (bất biến) và hiển thị ngay."""

import secrets
import uuid
from datetime import UTC, datetime

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.profiles.models import CardProfile, ProfileVersion
from app.modules.qr.models import QrCode


async def next_version_number(db: AsyncSession, profile_id: uuid.UUID) -> int:
    current = await db.scalar(
        select(func.max(ProfileVersion.version_number)).where(
            ProfileVersion.profile_id == profile_id
        )
    )
    return (current or 0) + 1


async def append_version(
    db: AsyncSession,
    profile: CardProfile,
    *,
    data: dict,
    source: str,
    actor_id: uuid.UUID | None,
    change_note: str | None = None,
    template_version_id: uuid.UUID | None = None,
    restored_from_id: uuid.UUID | None = None,
) -> ProfileVersion:
    """Thêm phiên bản mới, trỏ current_version_id tới nó và tăng lock_version.

    Gọi trong transaction đã khóa hàng card_profiles (SELECT ... FOR UPDATE).
    """
    version = ProfileVersion(
        profile_id=profile.id,
        version_number=await next_version_number(db, profile.id),
        data=data,
        template_version_id=template_version_id,
        source=source,
        restored_from_id=restored_from_id,
        change_note=change_note,
        created_by=actor_id,
    )
    db.add(version)
    await db.flush()
    profile.current_version_id = version.id
    if profile.lock_version is None:
        profile.lock_version = 0
    profile.lock_version += 1
    await db.flush()
    return version


async def issue_qr(db: AsyncSession, profile: CardProfile) -> QrCode:
    """QR ACTIVE ngay khi tạo hồ sơ (không phê duyệt). Token 128 bit ngẫu nhiên."""
    qr = QrCode(
        profile_id=profile.id,
        token=secrets.token_urlsafe(16),
        status="ACTIVE",
        activated_at=datetime.now(UTC),
    )
    db.add(qr)
    await db.flush()
    return qr


def _norm(group: str, value):
    """So sánh theo nghĩa: thiếu / rỗng là như nhau; thiếu cờ hiển thị = đang hiển thị."""
    if group == "visibility":
        v = value or {}
        return {"card": bool(v.get("card", True)), "public": bool(v.get("public", True))}
    return None if value in (None, "", [], {}) else value


def diff_data(old: dict, new: dict) -> list[dict]:
    """Danh sách thay đổi giữa 2 snapshot: [{group, field_key, old, new}]."""
    changes = []
    for group in ("personal", "business", "contact", "extra", "visibility"):
        a = (old or {}).get(group) or {}
        b = (new or {}).get(group) or {}
        for key in sorted(set(a) | set(b)):
            if _norm(group, a.get(key)) != _norm(group, b.get(key)):
                changes.append(
                    {"group": group, "field_key": key, "old": a.get(key), "new": b.get(key)}
                )
    return changes
