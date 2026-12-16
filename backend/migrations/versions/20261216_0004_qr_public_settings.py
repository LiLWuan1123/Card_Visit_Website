"""qr + trang công khai + cài đặt hệ thống

- Bảng system_settings (khóa/giá trị JSONB) cho màn hình Cài đặt hệ thống.
- Index phục vụ job đánh dấu QR hết hạn và job xóa IP lượt quét.

Revision ID: 0004_qr_public_settings
Revises: 0003_profile_fields
Create Date: 2026-12-16 12:00:00+00:00
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import JSONB, UUID

revision: str = "0004_qr_public_settings"
down_revision: str | None = "0003_profile_fields"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "system_settings",
        sa.Column("key", sa.String(100), nullable=False),
        sa.Column("value", JSONB(), nullable=True),
        sa.Column(
            "updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.Column(
            "updated_by",
            UUID(as_uuid=True),
            sa.ForeignKey("users.id", name="fk_system_settings_updated_by_users"),
            nullable=True,
        ),
        sa.PrimaryKeyConstraint("key", name=op.f("pk_system_settings")),
    )
    op.create_index(
        "ix_qr_codes_expires_at_live",
        "qr_codes",
        ["expires_at"],
        postgresql_where=sa.text(
            "expires_at IS NOT NULL AND status IN ('INACTIVE', 'ACTIVE', 'SUSPENDED')"
        ),
    )
    op.create_index(
        "ix_qr_scans_scanned_at_with_ip",
        "qr_scans",
        ["scanned_at"],
        postgresql_where=sa.text("ip_address IS NOT NULL"),
    )


def downgrade() -> None:
    op.drop_index("ix_qr_scans_scanned_at_with_ip", table_name="qr_scans")
    op.drop_index("ix_qr_codes_expires_at_live", table_name="qr_codes")
    op.drop_table("system_settings")
