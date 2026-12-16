"""Tài khoản người dùng (duy nhất toàn hệ thống), phiên đăng nhập, lịch sử đăng nhập."""

import uuid
from datetime import datetime

from sqlalchemy import (
    BigInteger,
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Identity,
    Index,
    Integer,
    String,
    text,
)
from sqlalchemy.dialects.postgresql import CITEXT, INET, UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base
from app.db.mixins import CreatedAtMixin, TimestampMixin, UUIDPkMixin, enum_check

USER_STATUSES = ("ACTIVE", "LOCKED", "DISABLED")
LOCALES = ("vi", "en")


class User(UUIDPkMixin, TimestampMixin, Base):
    __tablename__ = "users"
    __table_args__ = (
        CheckConstraint(enum_check("status", USER_STATUSES), name="status"),
        CheckConstraint(enum_check("preferred_locale", LOCALES), name="preferred_locale"),
    )

    email: Mapped[str] = mapped_column(CITEXT, unique=True, nullable=False)
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    full_name: Mapped[str] = mapped_column(String(150), nullable=False)
    phone: Mapped[str | None] = mapped_column(String(30))
    avatar_path: Mapped[str | None] = mapped_column(String(500))
    is_super_admin: Mapped[bool] = mapped_column(
        Boolean, nullable=False, server_default=text("false")
    )
    status: Mapped[str] = mapped_column(String(20), nullable=False, server_default="ACTIVE")
    must_change_password: Mapped[bool] = mapped_column(
        Boolean, nullable=False, server_default=text("true")
    )
    # Tăng khi khóa tài khoản / reset mật khẩu / đổi email để vô hiệu access token ngay.
    token_version: Mapped[int] = mapped_column(Integer, nullable=False, server_default="0")
    preferred_locale: Mapped[str] = mapped_column(String(5), nullable=False, server_default="vi")
    failed_login_count: Mapped[int] = mapped_column(Integer, nullable=False, server_default="0")
    locked_until: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    last_login_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class UserSession(UUIDPkMixin, TimestampMixin, Base):
    """Phiên đăng nhập; refresh token chỉ lưu dạng hash."""

    __tablename__ = "user_sessions"
    __table_args__ = (Index("ix_user_sessions_user_id_active", "user_id", "revoked_at"),)

    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id"), nullable=False
    )
    refresh_token_hash: Mapped[str] = mapped_column(String(128), unique=True, nullable=False)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    ip_address: Mapped[str | None] = mapped_column(INET)
    user_agent: Mapped[str | None] = mapped_column(String(500))
    # Hash refresh token liền trước + lúc xoay vòng: token cũ gửi lại trong vài giây
    # (2 tab refresh cùng lúc) không bị coi là đánh cắp.
    previous_token_hash: Mapped[str | None] = mapped_column(String(128))
    rotated_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class LoginHistory(CreatedAtMixin, Base):
    """Lịch sử đăng nhập (append-only)."""

    __tablename__ = "login_history"
    __table_args__ = (
        Index("ix_login_history_user_id_created_at", "user_id", text("created_at DESC")),
    )

    id: Mapped[int] = mapped_column(BigInteger, Identity(always=True), primary_key=True)
    user_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), ForeignKey("users.id"))
    email_attempted: Mapped[str] = mapped_column(CITEXT, nullable=False)
    success: Mapped[bool] = mapped_column(Boolean, nullable=False)
    failure_reason: Mapped[str | None] = mapped_column(String(50))
    ip_address: Mapped[str | None] = mapped_column(INET)
    user_agent: Mapped[str | None] = mapped_column(String(500))


__all__ = ["User", "UserSession", "LoginHistory"]
