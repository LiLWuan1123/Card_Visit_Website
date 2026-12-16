"""Định nghĩa trường động toàn hệ thống + cấu hình riêng mỗi công ty."""

import uuid

from sqlalchemy import Boolean, CheckConstraint, ForeignKey, Integer, String, text
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base
from app.db.mixins import TimestampMixin, UUIDPkMixin, enum_check

FIELD_GROUPS = ("PERSONAL", "BUSINESS", "CONTACT", "EXTRA")
FIELD_TYPES = (
    "TEXT",
    "TEXTAREA",
    "EMAIL",
    "PHONE",
    "URL",
    "IMAGE",
    "SELECT",
    "MULTI_TEXT",
    "LINKS",
)
FIELD_SOURCES = ("PROFILE", "MEMBERSHIP", "COMPANY")


class FieldDefinition(UUIDPkMixin, TimestampMixin, Base):
    __tablename__ = "field_definitions"
    __table_args__ = (
        CheckConstraint(enum_check("group_code", FIELD_GROUPS), name="group_code"),
        CheckConstraint(enum_check("field_type", FIELD_TYPES), name="field_type"),
        CheckConstraint(enum_check("source", FIELD_SOURCES), name="source"),
    )

    field_key: Mapped[str] = mapped_column(String(100), unique=True, nullable=False)
    group_code: Mapped[str] = mapped_column(String(20), nullable=False)
    field_type: Mapped[str] = mapped_column(String(20), nullable=False)
    source: Mapped[str] = mapped_column(String(20), nullable=False, server_default="PROFILE")
    label_i18n: Mapped[dict] = mapped_column(JSONB, nullable=False, server_default="{}")
    validation_rules: Mapped[dict] = mapped_column(JSONB, nullable=False, server_default="{}")
    is_system: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default=text("false"))
    # Thứ tự mặc định khi công ty chưa cấu hình display_order.
    sort_order: Mapped[int] = mapped_column(Integer, nullable=False, server_default="0")


class CompanyFieldSetting(TimestampMixin, Base):
    __tablename__ = "company_field_settings"

    company_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("companies.id"), primary_key=True
    )
    field_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("field_definitions.id"), primary_key=True
    )
    is_enabled: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default=text("true"))
    is_required: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default=text("false"))
    visible_on_card: Mapped[bool] = mapped_column(
        Boolean, nullable=False, server_default=text("true")
    )
    visible_on_public_page: Mapped[bool] = mapped_column(
        Boolean, nullable=False, server_default=text("true")
    )
    employee_can_edit: Mapped[bool] = mapped_column(
        Boolean, nullable=False, server_default=text("true")
    )
    display_order: Mapped[int] = mapped_column(Integer, nullable=False, server_default="0")
    default_value: Mapped[dict | None] = mapped_column(JSONB)
