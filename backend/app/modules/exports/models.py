"""Lịch sử xuất PDF / in hàng loạt."""

import uuid
from datetime import datetime

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, Index, Integer, String
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base
from app.db.mixins import TimestampMixin, UUIDPkMixin, enum_check

EXPORT_TYPES = ("SINGLE", "BATCH")
EXPORT_STATUSES = ("QUEUED", "RUNNING", "DONE", "FAILED")
EXPORT_ITEM_STATUSES = ("OK", "SKIPPED", "FAILED")


class CardExport(UUIDPkMixin, TimestampMixin, Base):
    __tablename__ = "card_exports"
    __table_args__ = (
        Index("ix_card_exports_company_id_created_at", "company_id", "created_at"),
        CheckConstraint(enum_check("export_type", EXPORT_TYPES), name="export_type"),
        CheckConstraint(enum_check("status", EXPORT_STATUSES), name="status"),
    )

    company_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("companies.id"), nullable=False
    )
    export_type: Mapped[str] = mapped_column(String(20), nullable=False)
    filters: Mapped[dict] = mapped_column(JSONB, nullable=False, server_default="{}")
    print_settings: Mapped[dict] = mapped_column(JSONB, nullable=False, server_default="{}")
    status: Mapped[str] = mapped_column(String(20), nullable=False, server_default="QUEUED")
    total_records: Mapped[int] = mapped_column(Integer, nullable=False, server_default="0")
    success_records: Mapped[int] = mapped_column(Integer, nullable=False, server_default="0")
    failed_records: Mapped[int] = mapped_column(Integer, nullable=False, server_default="0")
    skipped_records: Mapped[int] = mapped_column(Integer, nullable=False, server_default="0")
    # Mẫu áp cho cả lô (None = mỗi hồ sơ dùng mẫu của mình).
    template_version_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("card_template_versions.id")
    )
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    error_message: Mapped[str | None] = mapped_column(String(500))
    file_path: Mapped[str | None] = mapped_column(String(500))
    created_by: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id"), nullable=False
    )


class CardExportItem(UUIDPkMixin, TimestampMixin, Base):
    __tablename__ = "card_export_items"
    __table_args__ = (CheckConstraint(enum_check("status", EXPORT_ITEM_STATUSES), name="status"),)

    export_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("card_exports.id"), nullable=False, index=True
    )
    profile_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("card_profiles.id"), nullable=False
    )
    # Cố định phiên bản tại thời điểm xếp hàng (X12).
    profile_version_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("profile_versions.id"), nullable=False
    )
    template_version_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("card_template_versions.id")
    )
    full_name: Mapped[str | None] = mapped_column(String(255))
    status: Mapped[str | None] = mapped_column(String(20))
    error_code: Mapped[str | None] = mapped_column(String(50))
