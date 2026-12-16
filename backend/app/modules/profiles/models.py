"""Hồ sơ danh thiếp (tối đa 1/người/công ty) và phiên bản bất biến."""

import uuid

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    ForeignKey,
    ForeignKeyConstraint,
    Index,
    Integer,
    String,
    UniqueConstraint,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base
from app.db.mixins import CreatedAtMixin, TimestampMixin, UUIDPkMixin, enum_check

PROFILE_STATUSES = ("ACTIVE", "LOCKED", "ARCHIVED")
PUBLIC_MODES = ("NORMAL", "LEFT_COMPANY")
VERSION_SOURCES = ("CREATE", "EDIT", "ADMIN_EDIT", "ORG_SYNC", "RESTORE", "TEMPLATE_CHANGE")


class CardProfile(UUIDPkMixin, TimestampMixin, Base):
    __tablename__ = "card_profiles"
    __table_args__ = (
        # Quyết định #1: tối đa 1 hồ sơ mỗi người mỗi công ty.
        UniqueConstraint("membership_id"),
        # user_id, company_id phải khớp với membership (thay cho trigger).
        ForeignKeyConstraint(
            ["membership_id", "user_id", "company_id"],
            ["memberships.id", "memberships.user_id", "memberships.company_id"],
            name="fk_card_profiles_membership_consistent",
        ),
        ForeignKeyConstraint(
            ["company_id", "brand_id"],
            ["brands.company_id", "brands.id"],
            name="fk_card_profiles_brand_same_company",
        ),
        # Phiên bản hiện tại phải thuộc chính hồ sơ này.
        ForeignKeyConstraint(
            ["id", "current_version_id"],
            ["profile_versions.profile_id", "profile_versions.id"],
            name="fk_card_profiles_current_version_own",
            use_alter=True,
        ),
        Index("ix_card_profiles_company_id_status", "company_id", "status"),
        CheckConstraint(enum_check("status", PROFILE_STATUSES), name="status"),
        CheckConstraint(enum_check("public_mode", PUBLIC_MODES), name="public_mode"),
    )

    membership_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False)
    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id"), nullable=False, index=True
    )
    company_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("companies.id"), nullable=False
    )
    brand_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True))
    current_version_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True))
    status: Mapped[str] = mapped_column(String(20), nullable=False, server_default="ACTIVE")
    is_public: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default=text("true"))
    employee_can_edit: Mapped[bool] = mapped_column(
        Boolean, nullable=False, server_default=text("true")
    )
    public_mode: Mapped[str] = mapped_column(String(20), nullable=False, server_default="NORMAL")
    # Khóa lạc quan: client gửi lock_version, lệch ⇒ 409 PROFILE_VERSION_CONFLICT.
    lock_version: Mapped[int] = mapped_column(Integer, nullable=False, server_default="0")


class ProfileVersion(UUIDPkMixin, CreatedAtMixin, Base):
    """Phiên bản hồ sơ – chỉ thêm, không sửa (append-only)."""

    __tablename__ = "profile_versions"
    __table_args__ = (
        UniqueConstraint("profile_id", "version_number"),
        UniqueConstraint("profile_id", "id"),
        CheckConstraint(enum_check("source", VERSION_SOURCES), name="source"),
        CheckConstraint("version_number > 0", name="version_number_positive"),
    )

    profile_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("card_profiles.id"), nullable=False
    )
    version_number: Mapped[int] = mapped_column(Integer, nullable=False)
    data: Mapped[dict] = mapped_column(JSONB, nullable=False)
    template_version_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("card_template_versions.id"), index=True
    )
    source: Mapped[str] = mapped_column(String(20), nullable=False)
    restored_from_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("profile_versions.id")
    )
    change_note: Mapped[str | None] = mapped_column(String(500))
    created_by: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), ForeignKey("users.id"))
