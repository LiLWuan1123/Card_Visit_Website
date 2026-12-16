"""mẫu danh thiếp + xuất PDF (Đợt 6)

- card_templates: mô tả, thứ tự, người tạo, cờ `available_to_all` (mẫu chung dùng cho
  mọi công ty, hoặc chỉ công ty được cấp trong company_template_grants).
- card_template_versions: người tạo, ghi chú.
- companies: mẫu mặc định trỏ tới MẪU (default_template_id) thay vì một version cụ thể,
  để phát hành version mới không phải đặt lại mặc định.
- card_export_items: cố định version mẫu dùng khi xếp hàng (cùng với profile_version_id).
- card_exports: thời điểm xong, lỗi.
- 4 mẫu chung concept: Luxury Black & Gold, Corporate Blue, Minimal White, Modern Green.

Revision ID: 0005_templates_exports
Revises: 0004_qr_public_settings
Create Date: 2026-12-16 15:00:00+00:00
"""

import uuid
from collections.abc import Sequence
from datetime import UTC, datetime

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import JSONB, UUID

revision: str = "0005_templates_exports"
down_revision: str | None = "0004_qr_public_settings"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

_FRONT_FIELDS = ["position_name", "department_name", "phone", "work_email", "website"]
_BACK_FIELDS = ["company_name", "office_address", "website"]

# (code, name, description, front, back, qr)
CONCEPTS = [
    (
        "LUXURY_BLACK_GOLD",
        "Luxury Black & Gold",
        "Nền đen, chữ vàng ánh kim, font có chân, khung viền mảnh – sang trọng.",
        {
            "layout": "centered",
            "background": "#111111",
            "text_color": "#F3E5C0",
            "accent_color": "#C9A24A",
            "muted_color": "#B7A57A",
            "font_family": "serif",
            "show_logo": True,
            "show_avatar": False,
            "border": True,
            "fields": _FRONT_FIELDS,
        },
        {
            "layout": "qr_center",
            "background": "#111111",
            "text_color": "#F3E5C0",
            "accent_color": "#C9A24A",
            "muted_color": "#B7A57A",
            "font_family": "serif",
            "show_logo": True,
            "show_avatar": False,
            "border": True,
            "fields": ["company_name", "website"],
        },
        {
            "side": "back",
            "size_mm": 20,
            "dark_color": "#111111",
            "light_color": "#F3E5C0",
            "caption": "Quét để xem danh thiếp",
        },
    ),
    (
        "CORPORATE_BLUE",
        "Corporate Blue",
        "Dải xanh navy phía trên, nền trắng, chữ không chân – chuyên nghiệp.",
        {
            "layout": "band",
            "background": "#FFFFFF",
            "text_color": "#0F172A",
            "accent_color": "#0B3D91",
            "muted_color": "#475569",
            "font_family": "sans",
            "show_logo": True,
            "show_avatar": False,
            "border": False,
            "fields": _FRONT_FIELDS,
        },
        {
            "layout": "qr_right",
            "background": "#0B3D91",
            "text_color": "#FFFFFF",
            "accent_color": "#7FB2FF",
            "muted_color": "#C7D7F5",
            "font_family": "sans",
            "show_logo": True,
            "show_avatar": False,
            "border": False,
            "fields": _BACK_FIELDS,
        },
        {
            "side": "back",
            "size_mm": 20,
            "dark_color": "#0B3D91",
            "light_color": "#FFFFFF",
            "caption": None,
        },
    ),
    (
        "MINIMAL_WHITE",
        "Minimal White",
        "Nền trắng tối giản, chữ đen, một đường nhấn mảnh.",
        {
            "layout": "classic",
            "background": "#FFFFFF",
            "text_color": "#111827",
            "accent_color": "#111827",
            "muted_color": "#6B7280",
            "font_family": "sans",
            "show_logo": True,
            "show_avatar": False,
            "border": False,
            "fields": _FRONT_FIELDS,
        },
        {
            "layout": "qr_right",
            "background": "#FFFFFF",
            "text_color": "#111827",
            "accent_color": "#111827",
            "muted_color": "#6B7280",
            "font_family": "sans",
            "show_logo": True,
            "show_avatar": False,
            "border": False,
            "fields": _BACK_FIELDS,
        },
        {
            "side": "back",
            "size_mm": 20,
            "dark_color": "#000000",
            "light_color": "#FFFFFF",
            "caption": None,
        },
    ),
    (
        "MODERN_GREEN",
        "Modern Green",
        "Mảng xanh lục bên trái, có ảnh đại diện, hiện đại – trẻ trung.",
        {
            "layout": "split",
            "background": "#FFFFFF",
            "text_color": "#0F2E2A",
            "accent_color": "#0F766E",
            "muted_color": "#4B635F",
            "font_family": "sans",
            "show_logo": True,
            "show_avatar": True,
            "border": False,
            "fields": _FRONT_FIELDS,
        },
        {
            "layout": "qr_center",
            "background": "#0F766E",
            "text_color": "#FFFFFF",
            "accent_color": "#99F6E4",
            "muted_color": "#CCFBF1",
            "font_family": "sans",
            "show_logo": True,
            "show_avatar": False,
            "border": False,
            "fields": ["company_name", "website"],
        },
        {
            "side": "back",
            "size_mm": 20,
            "dark_color": "#0F2E2A",
            "light_color": "#FFFFFF",
            "caption": "Quét để lưu liên hệ",
        },
    ),
]


def upgrade() -> None:
    # ---- card_templates
    op.add_column("card_templates", sa.Column("description", sa.String(500), nullable=True))
    op.add_column(
        "card_templates",
        sa.Column("available_to_all", sa.Boolean(), server_default=sa.text("true"), nullable=False),
    )
    op.add_column(
        "card_templates", sa.Column("sort_order", sa.Integer(), server_default="0", nullable=False)
    )
    op.add_column(
        "card_templates",
        sa.Column(
            "created_by",
            UUID(as_uuid=True),
            sa.ForeignKey("users.id", name="fk_card_templates_created_by_users"),
            nullable=True,
        ),
    )
    # ---- card_template_versions
    op.add_column("card_template_versions", sa.Column("change_note", sa.String(500), nullable=True))
    op.add_column(
        "card_template_versions",
        sa.Column(
            "created_by",
            UUID(as_uuid=True),
            sa.ForeignKey("users.id", name="fk_card_template_versions_created_by_users"),
            nullable=True,
        ),
    )
    # Mỗi mẫu tối đa 1 bản nháp.
    op.create_index(
        "uq_card_template_versions_one_draft",
        "card_template_versions",
        ["template_id"],
        unique=True,
        postgresql_where=sa.text("published_at IS NULL"),
    )
    # ---- companies: mặc định theo mẫu
    op.drop_constraint(
        "fk_companies_default_template_version_id_card_template_versions",
        "companies",
        type_="foreignkey",
    )
    op.drop_column("companies", "default_template_version_id")
    op.add_column(
        "companies",
        sa.Column(
            "default_template_id",
            UUID(as_uuid=True),
            sa.ForeignKey(
                "card_templates.id", name="fk_companies_default_template_id_card_templates"
            ),
            nullable=True,
        ),
    )
    # ---- exports
    op.add_column(
        "card_export_items",
        sa.Column(
            "template_version_id",
            UUID(as_uuid=True),
            sa.ForeignKey(
                "card_template_versions.id",
                name="fk_card_export_items_template_version_id_card_template_versions",
            ),
            nullable=True,
        ),
    )
    op.add_column("card_export_items", sa.Column("full_name", sa.String(255), nullable=True))
    op.add_column(
        "card_exports", sa.Column("finished_at", sa.DateTime(timezone=True), nullable=True)
    )
    op.add_column("card_exports", sa.Column("error_message", sa.String(500), nullable=True))
    op.add_column(
        "card_exports",
        sa.Column("skipped_records", sa.Integer(), server_default="0", nullable=False),
    )
    op.add_column(
        "card_exports",
        sa.Column(
            "template_version_id",
            UUID(as_uuid=True),
            sa.ForeignKey(
                "card_template_versions.id",
                name="fk_card_exports_template_version_id_card_template_versions",
            ),
            nullable=True,
        ),
    )
    # Báo cáo mức dùng mẫu.
    op.create_index(
        "ix_profile_versions_template_version_id", "profile_versions", ["template_version_id"]
    )

    # ---- 4 mẫu chung concept, mỗi mẫu có version 1 đã phát hành
    templates = sa.table(
        "card_templates",
        sa.column("id", UUID(as_uuid=True)),
        sa.column("scope", sa.String),
        sa.column("code", sa.String),
        sa.column("name", sa.String),
        sa.column("description", sa.String),
        sa.column("status", sa.String),
        sa.column("sort_order", sa.Integer),
        sa.column("available_to_all", sa.Boolean),
    )
    versions = sa.table(
        "card_template_versions",
        sa.column("id", UUID(as_uuid=True)),
        sa.column("template_id", UUID(as_uuid=True)),
        sa.column("version_number", sa.Integer),
        sa.column("front_config", JSONB),
        sa.column("back_config", JSONB),
        sa.column("qr_config", JSONB),
        sa.column("published_at", sa.DateTime(timezone=True)),
        sa.column("change_note", sa.String),
    )
    now = datetime.now(UTC)
    t_rows, v_rows, links = [], [], []
    for i, (code, name, desc, front, back, qr) in enumerate(CONCEPTS):
        tid, vid = uuid.uuid4(), uuid.uuid4()
        t_rows.append(
            {
                "id": tid,
                "scope": "SYSTEM",
                "code": code,
                "name": name,
                "description": desc,
                "status": "ACTIVE",
                "sort_order": (i + 1) * 10,
                "available_to_all": True,
            }
        )
        v_rows.append(
            {
                "id": vid,
                "template_id": tid,
                "version_number": 1,
                "front_config": front,
                "back_config": back,
                "qr_config": qr,
                "published_at": now,
                "change_note": "Mẫu concept ban đầu",
            }
        )
        links.append((tid, vid))
    op.bulk_insert(templates, t_rows)
    op.bulk_insert(versions, v_rows)
    for tid, vid in links:
        op.execute(
            sa.text("UPDATE card_templates SET current_version_id = :v WHERE id = :t").bindparams(
                v=vid, t=tid
            )
        )


def downgrade() -> None:
    codes = ", ".join(f"'{c[0]}'" for c in CONCEPTS)
    op.drop_index("ix_profile_versions_template_version_id", table_name="profile_versions")
    op.drop_column("card_exports", "template_version_id")
    op.drop_column("card_exports", "skipped_records")
    op.drop_column("card_exports", "error_message")
    op.drop_column("card_exports", "finished_at")
    op.drop_column("card_export_items", "full_name")
    op.drop_column("card_export_items", "template_version_id")
    op.drop_column("companies", "default_template_id")
    op.add_column(
        "companies", sa.Column("default_template_version_id", UUID(as_uuid=True), nullable=True)
    )
    op.create_foreign_key(
        "fk_companies_default_template_version_id_card_template_versions",
        "companies",
        "card_template_versions",
        ["default_template_version_id"],
        ["id"],
        use_alter=True,
    )
    op.drop_index("uq_card_template_versions_one_draft", table_name="card_template_versions")
    op.drop_column("card_template_versions", "created_by")
    op.drop_column("card_template_versions", "change_note")
    # Gỡ 4 mẫu concept nếu chưa được hồ sơ nào dùng.
    op.execute(
        "UPDATE card_templates SET current_version_id = NULL "
        f"WHERE scope = 'SYSTEM' AND code IN ({codes}) AND NOT EXISTS ("
        "SELECT 1 FROM profile_versions pv JOIN card_template_versions v "
        "ON v.id = pv.template_version_id WHERE v.template_id = card_templates.id)"
    )
    op.execute(
        "DELETE FROM card_template_versions WHERE template_id IN (SELECT id FROM card_templates "
        f"WHERE scope = 'SYSTEM' AND code IN ({codes}) AND current_version_id IS NULL)"
    )
    op.execute(
        "DELETE FROM card_templates WHERE scope = 'SYSTEM' "
        f"AND code IN ({codes}) AND current_version_id IS NULL"
    )
    op.drop_column("card_templates", "created_by")
    op.drop_column("card_templates", "sort_order")
    op.drop_column("card_templates", "available_to_all")
    op.drop_column("card_templates", "description")
