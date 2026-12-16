"""Nhật ký xử lý nghỉ việc theo từng công ty (W8)."""

import uuid
from datetime import date

from sqlalchemy import CheckConstraint, Date, ForeignKey, String
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base
from app.db.mixins import CreatedAtMixin, UUIDPkMixin, enum_check

OFFBOARDING_ACTIONS = (
    "QR_REVOKE",  # 1. Khóa QR ngay (REVOKED)
    "QR_SUSPEND",  # 1. Khóa QR ngay (SUSPENDED)
    "SHOW_LEFT_NOTICE",  # 2. Giữ QR, public_mode = LEFT_COMPANY
    "QR_EXPIRE_ON",  # 3. Duy trì QR tới ngày hết hạn
    "ARCHIVE_PROFILE",  # 4. Lưu trữ hồ sơ
    "REVOKE_EDIT",  # 5. Thu hồi quyền sửa
)


class OffboardingAction(UUIDPkMixin, CreatedAtMixin, Base):
    __tablename__ = "offboarding_actions"
    __table_args__ = (CheckConstraint(enum_check("action", OFFBOARDING_ACTIONS), name="action"),)

    membership_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("memberships.id"), nullable=False, index=True
    )
    profile_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("card_profiles.id")
    )
    action: Mapped[str] = mapped_column(String(30), nullable=False)
    reason: Mapped[str | None] = mapped_column(String(500))
    effective_date: Mapped[date] = mapped_column(Date, nullable=False)
    actor_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id"), nullable=False
    )
