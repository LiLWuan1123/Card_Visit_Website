"""Vòng đời QR (độc lập với hồ sơ) và sinh ảnh QR.

Trạng thái: INACTIVE, ACTIVE, SUSPENDED (còn hiệu lực, quay lại được), EXPIRED, REVOKED.
- REVOKED là trạng thái cuối: muốn dùng lại phải cấp QR mới (token mới).
- EXPIRED: đặt lại hạn mới (hoặc bỏ hạn) ⇒ QR hoạt động lại, giữ nguyên token đã in.
- Hết hạn được kiểm tra trực tiếp theo expires_at (X10), không chờ job worker.
"""

import io
import secrets
import uuid
from datetime import UTC, datetime

import segno
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import BusinessRuleError, ConflictError, NotFoundError
from app.modules.profiles.models import CardProfile
from app.modules.qr.models import QR_LIVE_STATUSES, QrCode


def now_utc() -> datetime:
    return datetime.now(UTC)


def new_token() -> str:
    """128 bit ngẫu nhiên, an toàn để in công khai (không đoán được)."""
    return secrets.token_urlsafe(16)


def public_url(base_url: str, token: str) -> str:
    return f"{base_url.rstrip('/')}/card/{token}"


def effective_status(qr: QrCode, now: datetime | None = None) -> str:
    """Trạng thái thực tế: QR còn hiệu lực nhưng đã quá expires_at ⇒ EXPIRED."""
    now = now or now_utc()
    if qr.status in QR_LIVE_STATUSES and qr.expires_at is not None and qr.expires_at <= now:
        return "EXPIRED"
    return qr.status


def qr_not_found() -> NotFoundError:
    return NotFoundError("Hồ sơ chưa có mã QR", code="QR_NOT_FOUND")


async def latest_qr(db: AsyncSession, profile_id: uuid.UUID, *, for_update: bool = False):
    """QR mới nhất của hồ sơ (QR còn hiệu lực nếu có, vì mỗi hồ sơ tối đa 1 QR hiệu lực)."""
    stmt = (
        select(QrCode)
        .where(QrCode.profile_id == profile_id)
        .order_by(QrCode.created_at.desc(), QrCode.id.desc())
        .limit(1)
    )
    if for_update:
        stmt = stmt.with_for_update()
    return await db.scalar(stmt)


async def profile_qrs(db: AsyncSession, profile_id: uuid.UUID) -> list[QrCode]:
    stmt = (
        select(QrCode)
        .where(QrCode.profile_id == profile_id)
        .order_by(QrCode.created_at.desc(), QrCode.id.desc())
    )
    return list((await db.execute(stmt)).scalars().all())


def _invalid(message: str, current: str) -> ConflictError:
    return ConflictError(message, code="QR_INVALID_TRANSITION", details={"status": current})


def _expire_if_due(qr: QrCode, now: datetime) -> None:
    """Ghi nhận trạng thái EXPIRED nếu đã quá hạn (trước khi đổi trạng thái khác)."""
    if effective_status(qr, now) == "EXPIRED" and qr.status != "EXPIRED":
        qr.status = "EXPIRED"


def activate(qr: QrCode) -> None:
    now = now_utc()
    _expire_if_due(qr, now)
    if qr.status == "EXPIRED":
        raise BusinessRuleError(
            "QR đã hết hạn: hãy đặt ngày hết hạn mới hoặc bỏ hạn", code="QR_EXPIRED"
        )
    if qr.status not in ("INACTIVE", "SUSPENDED"):
        raise _invalid("Chỉ kích hoạt được QR chưa kích hoạt hoặc đang tạm khóa", qr.status)
    qr.status = "ACTIVE"
    qr.activated_at = now
    qr.suspended_at = None
    qr.status_reason = None


def suspend(qr: QrCode, reason: str | None) -> None:
    now = now_utc()
    _expire_if_due(qr, now)
    if qr.status not in ("INACTIVE", "ACTIVE"):
        raise _invalid("Chỉ tạm khóa được QR đang hoạt động", qr.status)
    qr.status = "SUSPENDED"
    qr.suspended_at = now
    qr.status_reason = reason


def revoke(qr: QrCode, reason: str | None) -> None:
    if qr.status == "REVOKED":
        raise _invalid("QR đã bị thu hồi", qr.status)
    qr.status = "REVOKED"
    qr.revoked_at = now_utc()
    qr.status_reason = reason


def set_expiry(qr: QrCode, expires_at: datetime | None) -> None:
    now = now_utc()
    if qr.status == "REVOKED":
        raise _invalid("QR đã bị thu hồi", qr.status)
    if expires_at is not None:
        if expires_at.tzinfo is None:
            expires_at = expires_at.replace(tzinfo=UTC)
        if expires_at <= now:
            raise BusinessRuleError("Ngày hết hạn phải ở tương lai", code="QR_EXPIRY_IN_PAST")
    was_expired = effective_status(qr, now) == "EXPIRED"
    qr.expires_at = expires_at
    if was_expired:
        # Gia hạn QR đã hết hạn ⇒ hoạt động lại, giữ nguyên token đã in.
        qr.status = "ACTIVE"
        qr.activated_at = now
        qr.status_reason = None


async def reissue(db: AsyncSession, profile: CardProfile, *, activate_now: bool = True) -> QrCode:
    """Cấp QR mới (token mới). Chỉ khi hồ sơ không còn QR hiệu lực."""
    current = await latest_qr(db, profile.id, for_update=True)
    if current is not None:
        now = now_utc()
        if effective_status(current, now) == "EXPIRED" and current.status != "EXPIRED":
            current.status = "EXPIRED"
            await db.flush()
        if current.status in QR_LIVE_STATUSES:
            raise ConflictError(
                "Hồ sơ còn QR hiệu lực: hãy thu hồi QR cũ trước khi cấp QR mới",
                code="QR_STILL_LIVE",
            )
    qr = QrCode(
        profile_id=profile.id,
        token=new_token(),
        status="ACTIVE" if activate_now else "INACTIVE",
        activated_at=now_utc() if activate_now else None,
    )
    db.add(qr)
    await db.flush()
    return qr


# ---------------------------------------------------------------- ảnh QR

QR_IMAGE_FORMATS = ("png", "svg")


def render_qr(url: str, fmt: str, size: int, border: int = 4) -> tuple[bytes, str]:
    """Sinh ảnh QR. `size` là cạnh ảnh mong muốn (px), làm tròn theo số module."""
    qr = segno.make(url, error="m", micro=False)
    modules = qr.symbol_size(scale=1, border=border)[0]
    scale = max(1, round(size / modules))
    buf = io.BytesIO()
    if fmt == "svg":
        qr.save(buf, kind="svg", scale=scale, border=border, xmldecl=True, svgclass=None)
        return buf.getvalue(), "image/svg+xml"
    qr.save(buf, kind="png", scale=scale, border=border)
    return buf.getvalue(), "image/png"
