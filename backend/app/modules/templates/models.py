"""Mẫu danh thiếp (chung hoặc riêng công ty) và phiên bản mẫu (Đợt 6 dùng)."""

import uuid
from datetime import datetime

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    Integer,
    String,
    UniqueConstraint,
)
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base
from app.db.mixins import CreatedAtMixin, TimestampMixin, UUIDPkMixin, enum_check

TEMPLATE_SCOPES = ("SYSTEM", "COMPANY")
TEMPLATE_STATUSES = ("DRAFT", "ACTIVE", "RETIRED")


class CardTemplate(UUIDPkMixin, TimestampMixin, Base):
    __tablename__ = "card_templates"
    __table_args__ = (
        UniqueConstraint("company_id", "code", postgresql_nulls_not_distinct=True),
        CheckConstraint(enum_check("scope", TEMPLATE_SCOPES), name="scope"),
        CheckConstraint(enum_check("status", TEMPLATE_STATUSES), name="status"),
        CheckConstraint(
            "(scope = 'SYSTEM' AND company_id IS NULL) OR "
            "(scope = 'COMPANY' AND company_id IS NOT NULL)",
            name="scope_company",
        ),
    )

    company_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("companies.id"), index=True
    )
    scope: Mapped[str] = mapped_column(String(20), nullable=False)
    code: Mapped[str] = mapped_column(String(50), nullable=False)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    current_version_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey(
            "card_template_versions.id",
            use_alter=True,
            name="fk_card_templates_current_version_id_card_template_versions",
        ),
    )
    status: Mapped[str] = mapped_column(String(20), nullable=False, server_default="DRAFT")


class CardTemplateVersion(UUIDPkMixin, CreatedAtMixin, Base):
    """Bất biến sau khi published_at được đặt."""

    __tablename__ = "card_template_versions"
    __table_args__ = (UniqueConstraint("template_id", "version_number"),)

    template_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("card_templates.id"), nullable=False
    )
    version_number: Mapped[int] = mapped_column(Integer, nullable=False)
    front_config: Mapped[dict] = mapped_column(JSONB, nullable=False, server_default="{}")
    back_config: Mapped[dict] = mapped_column(JSONB, nullable=False, server_default="{}")
    qr_config: Mapped[dict] = mapped_column(JSONB, nullable=False, server_default="{}")
    preview_image_path: Mapped[str | None] = mapped_column(String(500))
    published_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class CompanyTemplateGrant(CreatedAtMixin, Base):
    """Cấp quyền dùng mẫu chung cho công ty."""

    __tablename__ = "company_template_grants"

    company_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("companies.id"), primary_key=True
    )
    template_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("card_templates.id"), primary_key=True
    )
