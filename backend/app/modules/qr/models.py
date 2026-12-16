"""Mã QR (vòng đời độc lập với hồ sơ) và lượt quét."""

import uuid
from datetime import datetime

from sqlalchemy import (
    BigInteger,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Identity,
    Index,
    String,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import INET, UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base
from app.db.mixins import TimestampMixin, UUIDPkMixin, enum_check

QR_STATUSES = ("INACTIVE", "ACTIVE", "SUSPENDED", "EXPIRED", "REVOKED")
QR_LIVE_STATUSES = ("INACTIVE", "ACTIVE", "SUSPENDED")
SCAN_OUTCOMES = ("SHOWN", "BLOCKED", "LEFT_NOTICE")


class QrCode(UUIDPkMixin, TimestampMixin, Base):
    __tablename__ = "qr_codes"
    __table_args__ = (
        # Mỗi hồ sơ chỉ có 1 QR còn hiệu lực (giả định 11.2-2).
        Index(
            "uq_qr_codes_profile_id_live",
            "profile_id",
            unique=True,
            postgresql_where=text("status IN ('INACTIVE', 'ACTIVE', 'SUSPENDED')"),
        ),
        # Job đánh dấu QR hết hạn (worker) quét theo cột này.
        Index(
            "ix_qr_codes_expires_at_live",
            "expires_at",
            postgresql_where=text(
                "expires_at IS NOT NULL AND status IN ('INACTIVE', 'ACTIVE', 'SUSPENDED')"
            ),
        ),
        CheckConstraint(enum_check("status", QR_STATUSES), name="status"),
    )

    profile_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("card_profiles.id"), nullable=False, index=True
    )
    # 128 bit ngẫu nhiên: secrets.token_urlsafe(16) → 22 ký tự.
    token: Mapped[str] = mapped_column(String(64), unique=True, nullable=False)
    status: Mapped[str] = mapped_column(String(20), nullable=False, server_default="ACTIVE")
    activated_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    suspended_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    status_reason: Mapped[str | None] = mapped_column(String(500))


class QrScan(Base):
    """Lượt quét QR (append-only). IP bị gỡ sau N tháng, số lượt giữ lại."""

    __tablename__ = "qr_scans"
    __table_args__ = (
        Index("ix_qr_scans_qr_code_id_scanned_at", "qr_code_id", text("scanned_at DESC")),
        Index("ix_qr_scans_company_id_scanned_at", "company_id", "scanned_at"),
        # Job xóa IP quá hạn lưu (quyết định #8).
        Index(
            "ix_qr_scans_scanned_at_with_ip",
            "scanned_at",
            postgresql_where=text("ip_address IS NOT NULL"),
        ),
        CheckConstraint(enum_check("outcome", SCAN_OUTCOMES), name="outcome"),
    )

    id: Mapped[int] = mapped_column(BigInteger, Identity(always=True), primary_key=True)
    qr_code_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("qr_codes.id"), nullable=False
    )
    company_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False)
    scanned_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    ip_address: Mapped[str | None] = mapped_column(INET)
    user_agent: Mapped[str | None] = mapped_column(String(500))
    referer: Mapped[str | None] = mapped_column(String(500))
    outcome: Mapped[str] = mapped_column(String(20), nullable=False)
