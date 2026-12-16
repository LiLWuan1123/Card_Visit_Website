"""Công ty (tenant)."""

import uuid

from sqlalchemy import CheckConstraint, ForeignKey, String
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base
from app.db.mixins import TimestampMixin, UUIDPkMixin, enum_check

COMPANY_STATUSES = ("ACTIVE", "INACTIVE")


class Company(UUIDPkMixin, TimestampMixin, Base):
    __tablename__ = "companies"
    __table_args__ = (CheckConstraint(enum_check("status", COMPANY_STATUSES), name="status"),)

    code: Mapped[str] = mapped_column(String(50), unique=True, nullable=False)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    display_name: Mapped[str | None] = mapped_column(String(255))
    logo_path: Mapped[str | None] = mapped_column(String(500))
    website: Mapped[str | None] = mapped_column(String(255))
    email: Mapped[str | None] = mapped_column(String(255))
    phone: Mapped[str | None] = mapped_column(String(30))
    address: Mapped[str | None] = mapped_column(String(500))
    tax_code: Mapped[str | None] = mapped_column(String(30))
    brand_settings: Mapped[dict] = mapped_column(JSONB, nullable=False, server_default="{}")
    # Mẫu mặc định (theo mẫu, luôn dùng version mới nhất đã phát hành).
    default_template_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey(
            "card_templates.id",
            use_alter=True,
            name="fk_companies_default_template_id_card_templates",
        ),
    )
    status: Mapped[str] = mapped_column(String(20), nullable=False, server_default="ACTIVE")
