"""Quan hệ nhân viên – công ty (1 bản ghi/người/công ty)."""

import uuid
from datetime import date

from sqlalchemy import (
    CheckConstraint,
    Date,
    ForeignKey,
    ForeignKeyConstraint,
    Index,
    String,
    UniqueConstraint,
    text,
)
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base
from app.db.mixins import TimestampMixin, UUIDPkMixin, enum_check

EMPLOYMENT_STATUSES = ("ACTIVE", "ON_LEAVE", "TERMINATED")


class Membership(UUIDPkMixin, TimestampMixin, Base):
    __tablename__ = "memberships"
    __table_args__ = (
        UniqueConstraint("user_id", "company_id"),
        # Cho card_profiles tham chiếu (membership_id, user_id, company_id) để
        # bảo đảm 3 cột denormalize luôn khớp.
        UniqueConstraint("id", "user_id", "company_id"),
        Index(
            "uq_memberships_company_id_employee_code",
            "company_id",
            "employee_code",
            unique=True,
            postgresql_where=text("employee_code IS NOT NULL"),
        ),
        ForeignKeyConstraint(
            ["company_id", "department_id"],
            ["departments.company_id", "departments.id"],
            name="fk_memberships_department_same_company",
        ),
        ForeignKeyConstraint(
            ["company_id", "position_id"],
            ["positions.company_id", "positions.id"],
            name="fk_memberships_position_same_company",
        ),
        CheckConstraint(enum_check("employment_status", EMPLOYMENT_STATUSES), name="status"),
        CheckConstraint(
            "end_date IS NULL OR start_date IS NULL OR end_date >= start_date", name="date_range"
        ),
    )

    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id"), nullable=False, index=True
    )
    company_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("companies.id"), nullable=False, index=True
    )
    role_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("roles.id"), nullable=False
    )
    department_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True))
    position_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True))
    employee_code: Mapped[str | None] = mapped_column(String(50))
    start_date: Mapped[date | None] = mapped_column(Date)
    end_date: Mapped[date | None] = mapped_column(Date)
    employment_status: Mapped[str] = mapped_column(
        String(20), nullable=False, server_default="ACTIVE"
    )
