"""profile fields: thứ tự hiển thị + trường hệ thống mặc định

Thêm field_definitions.sort_order và nạp bộ trường hệ thống theo
database-design.md mục 5 (nhóm personal / business / contact / extra).

Revision ID: 0003_profile_fields
Revises: 0002_session_rotation
Create Date: 2026-12-16 10:00:00+00:00
"""

import uuid
from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import JSONB, UUID

revision: str = "0003_profile_fields"
down_revision: str | None = "0002_session_rotation"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

# (field_key, group, type, source, vi, en, validation_rules)
SYSTEM_FIELDS = [
    ("full_name", "PERSONAL", "TEXT", "PROFILE", "Họ và tên", "Full name", {"max_length": 150}),
    (
        "display_name",
        "PERSONAL",
        "TEXT",
        "PROFILE",
        "Tên hiển thị",
        "Display name",
        {"max_length": 150},
    ),
    ("avatar_path", "PERSONAL", "IMAGE", "PROFILE", "Ảnh đại diện", "Avatar", {}),
    ("company_name", "BUSINESS", "TEXT", "COMPANY", "Công ty", "Company", {}),
    ("brand_name", "BUSINESS", "TEXT", "COMPANY", "Thương hiệu", "Brand", {}),
    ("department_name", "BUSINESS", "TEXT", "MEMBERSHIP", "Phòng ban", "Department", {}),
    ("position_name", "BUSINESS", "TEXT", "MEMBERSHIP", "Chức danh", "Position", {}),
    ("employee_code", "BUSINESS", "TEXT", "MEMBERSHIP", "Mã nhân viên", "Employee code", {}),
    ("office_address", "BUSINESS", "TEXT", "COMPANY", "Địa chỉ văn phòng", "Office address", {}),
    ("phone", "CONTACT", "PHONE", "PROFILE", "Điện thoại", "Phone", {}),
    ("work_email", "CONTACT", "EMAIL", "PROFILE", "Email công việc", "Work email", {}),
    ("website", "CONTACT", "URL", "PROFILE", "Website", "Website", {}),
    ("zalo", "CONTACT", "PHONE", "PROFILE", "Zalo", "Zalo", {}),
    ("linkedin", "CONTACT", "URL", "PROFILE", "LinkedIn", "LinkedIn", {}),
    ("facebook", "CONTACT", "URL", "PROFILE", "Facebook", "Facebook", {}),
    ("whatsapp", "CONTACT", "PHONE", "PROFILE", "WhatsApp", "WhatsApp", {}),
    ("google_maps", "CONTACT", "URL", "PROFILE", "Google Maps", "Google Maps", {}),
    ("bio", "EXTRA", "TEXTAREA", "PROFILE", "Giới thiệu", "About", {"max_length": 1000}),
    ("expertise", "EXTRA", "MULTI_TEXT", "PROFILE", "Chuyên môn", "Expertise", {"max_items": 10}),
    ("services", "EXTRA", "MULTI_TEXT", "PROFILE", "Dịch vụ", "Services", {"max_items": 10}),
    ("links", "EXTRA", "LINKS", "PROFILE", "Liên kết khác", "Other links", {"max_items": 10}),
]


def upgrade() -> None:
    op.add_column(
        "field_definitions",
        sa.Column("sort_order", sa.Integer(), server_default="0", nullable=False),
    )
    table = sa.table(
        "field_definitions",
        sa.column("id", UUID(as_uuid=True)),
        sa.column("field_key", sa.String),
        sa.column("group_code", sa.String),
        sa.column("field_type", sa.String),
        sa.column("source", sa.String),
        sa.column("label_i18n", JSONB),
        sa.column("validation_rules", JSONB),
        sa.column("is_system", sa.Boolean),
        sa.column("sort_order", sa.Integer),
    )
    op.bulk_insert(
        table,
        [
            {
                "id": uuid.uuid4(),
                "field_key": key,
                "group_code": group,
                "field_type": ftype,
                "source": source,
                "label_i18n": {"vi": vi, "en": en},
                "validation_rules": rules,
                "is_system": True,
                "sort_order": (i + 1) * 10,
            }
            for i, (key, group, ftype, source, vi, en, rules) in enumerate(SYSTEM_FIELDS)
        ],
    )


def downgrade() -> None:
    keys = ", ".join(f"'{f[0]}'" for f in SYSTEM_FIELDS)
    op.execute(
        "DELETE FROM company_field_settings WHERE field_id IN "
        f"(SELECT id FROM field_definitions WHERE field_key IN ({keys}))"
    )
    op.execute(f"DELETE FROM field_definitions WHERE field_key IN ({keys})")
    op.drop_column("field_definitions", "sort_order")
