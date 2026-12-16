"""initial schema

Toàn bộ schema lõi theo database-design.md (Đợt 1, bản 1.1) + dữ liệu tham chiếu
(vai trò EMPLOYEE và danh sách mã quyền theo permission-matrix.md).

Revision ID: 0001_initial
Revises:
Create Date: 2026-12-16 08:08:40.655427+00:00
"""

import uuid
from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0001_initial"
down_revision: str | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


# Dữ liệu tham chiếu theo permission-matrix.md (bản 1.1). Super Admin là cờ
# users.is_super_admin nên không cần vai trò riêng; vai trò EMPLOYEE gán cho membership.
PERMISSIONS = [
    ("system.company.manage", "Tạo/sửa/ngừng công ty, thông tin thương hiệu"),
    ("system.user.manage", "Tạo, sửa, khóa/mở tài khoản"),
    ("system.user.reset_password", "Đặt lại mật khẩu"),
    ("system.user.change_email", "Đổi email đăng nhập"),
    ("system.role.manage", "Vai trò & quyền"),
    ("system.settings.manage", "Cấu hình toàn cục"),
    ("system.audit.view", "Nhật ký hoạt động"),
    ("org.manage", "Thương hiệu, phòng ban, chức danh"),
    ("member.manage", "Thêm/liên kết nhân viên, sửa phòng ban/chức danh"),
    ("member.offboard", "Xử lý nghỉ việc"),
    ("field.configure", "Cấu hình trường hồ sơ"),
    ("profile.view_any", "Xem mọi hồ sơ"),
    ("profile.edit_any", "Sửa mọi hồ sơ"),
    ("profile.manage", "Khóa/mở/lưu trữ, bật tắt công khai & quyền sửa"),
    ("profile.own.create", "Tạo hồ sơ của mình (1/công ty)"),
    ("profile.own.edit", "Sửa hồ sơ của mình"),
    ("qr.view_own", "Xem/tải QR của mình"),
    ("qr.manage", "Kích hoạt/tạm khóa/thu hồi/cấp lại QR"),
    ("qr.scan_stats", "Thống kê lượt quét"),
    ("template.manage", "Quản lý mẫu danh thiếp"),
    ("template.use", "Chọn mẫu được phép cho hồ sơ của mình"),
    ("export.manage", "In/xuất PDF hàng loạt"),
    ("export.own", "Tải PDF danh thiếp của mình"),
    ("report.view", "Báo cáo"),
]
EMPLOYEE_PERMISSIONS = ["profile.own.create", "profile.own.edit", "qr.view_own", "template.use"]


def seed_reference_data() -> None:
    op.execute(
        "INSERT INTO roles (id, code, name, is_system) "
        "VALUES (gen_random_uuid(), 'EMPLOYEE', 'Nhân viên', true)"
    )
    permissions = sa.table(
        "permissions",
        sa.column("id", sa.UUID()),
        sa.column("code", sa.String()),
        sa.column("name", sa.String()),
    )
    op.bulk_insert(
        permissions,
        [{"id": uuid.uuid4(), "code": code, "name": name} for code, name in PERMISSIONS],
    )
    codes = ", ".join(f"'{c}'" for c in EMPLOYEE_PERMISSIONS)
    op.execute(
        "INSERT INTO role_permissions (role_id, permission_id) "
        "SELECT r.id, p.id FROM roles r CROSS JOIN permissions p "
        f"WHERE r.code = 'EMPLOYEE' AND p.code IN ({codes})"
    )


def upgrade() -> None:
    op.execute("CREATE EXTENSION IF NOT EXISTS citext")

    op.create_table(
        "companies",
        sa.Column("code", sa.String(length=50), nullable=False),
        sa.Column("name", sa.String(length=255), nullable=False),
        sa.Column("display_name", sa.String(length=255), nullable=True),
        sa.Column("logo_path", sa.String(length=500), nullable=True),
        sa.Column("website", sa.String(length=255), nullable=True),
        sa.Column("email", sa.String(length=255), nullable=True),
        sa.Column("phone", sa.String(length=30), nullable=True),
        sa.Column("address", sa.String(length=500), nullable=True),
        sa.Column("tax_code", sa.String(length=30), nullable=True),
        sa.Column(
            "brand_settings",
            postgresql.JSONB(astext_type=sa.Text()),
            server_default="{}",
            nullable=False,
        ),
        sa.Column("default_template_version_id", sa.UUID(), nullable=True),
        sa.Column("status", sa.String(length=20), server_default="ACTIVE", nullable=False),
        sa.Column("id", sa.UUID(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint("status IN ('ACTIVE', 'INACTIVE')", name=op.f("ck_companies_status")),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_companies")),
        sa.UniqueConstraint("code", name=op.f("uq_companies_code")),
    )
    op.create_table(
        "field_definitions",
        sa.Column("field_key", sa.String(length=100), nullable=False),
        sa.Column("group_code", sa.String(length=20), nullable=False),
        sa.Column("field_type", sa.String(length=20), nullable=False),
        sa.Column("source", sa.String(length=20), server_default="PROFILE", nullable=False),
        sa.Column(
            "label_i18n",
            postgresql.JSONB(astext_type=sa.Text()),
            server_default="{}",
            nullable=False,
        ),
        sa.Column(
            "validation_rules",
            postgresql.JSONB(astext_type=sa.Text()),
            server_default="{}",
            nullable=False,
        ),
        sa.Column("is_system", sa.Boolean(), server_default=sa.text("false"), nullable=False),
        sa.Column("id", sa.UUID(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "field_type IN ('TEXT', 'TEXTAREA', 'EMAIL', 'PHONE', 'URL', 'IMAGE', 'SELECT', 'MULTI_TEXT', 'LINKS')",
            name=op.f("ck_field_definitions_field_type"),
        ),
        sa.CheckConstraint(
            "group_code IN ('PERSONAL', 'BUSINESS', 'CONTACT', 'EXTRA')",
            name=op.f("ck_field_definitions_group_code"),
        ),
        sa.CheckConstraint(
            "source IN ('PROFILE', 'MEMBERSHIP', 'COMPANY')",
            name=op.f("ck_field_definitions_source"),
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_field_definitions")),
        sa.UniqueConstraint("field_key", name=op.f("uq_field_definitions_field_key")),
    )
    op.create_table(
        "permissions",
        sa.Column("code", sa.String(length=100), nullable=False),
        sa.Column("name", sa.String(length=255), nullable=False),
        sa.Column("id", sa.UUID(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_permissions")),
        sa.UniqueConstraint("code", name=op.f("uq_permissions_code")),
    )
    op.create_table(
        "roles",
        sa.Column("code", sa.String(length=50), nullable=False),
        sa.Column("name", sa.String(length=255), nullable=False),
        sa.Column("is_system", sa.Boolean(), server_default=sa.text("false"), nullable=False),
        sa.Column("id", sa.UUID(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_roles")),
        sa.UniqueConstraint("code", name=op.f("uq_roles_code")),
    )
    op.create_table(
        "users",
        sa.Column("email", postgresql.CITEXT(), nullable=False),
        sa.Column("password_hash", sa.String(length=255), nullable=False),
        sa.Column("full_name", sa.String(length=150), nullable=False),
        sa.Column("phone", sa.String(length=30), nullable=True),
        sa.Column("avatar_path", sa.String(length=500), nullable=True),
        sa.Column("is_super_admin", sa.Boolean(), server_default=sa.text("false"), nullable=False),
        sa.Column("status", sa.String(length=20), server_default="ACTIVE", nullable=False),
        sa.Column(
            "must_change_password", sa.Boolean(), server_default=sa.text("true"), nullable=False
        ),
        sa.Column("token_version", sa.Integer(), server_default="0", nullable=False),
        sa.Column("preferred_locale", sa.String(length=5), server_default="vi", nullable=False),
        sa.Column("failed_login_count", sa.Integer(), server_default="0", nullable=False),
        sa.Column("locked_until", sa.DateTime(timezone=True), nullable=True),
        sa.Column("last_login_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("id", sa.UUID(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "preferred_locale IN ('vi', 'en')", name=op.f("ck_users_preferred_locale")
        ),
        sa.CheckConstraint(
            "status IN ('ACTIVE', 'LOCKED', 'DISABLED')", name=op.f("ck_users_status")
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_users")),
        sa.UniqueConstraint("email", name=op.f("uq_users_email")),
    )
    op.create_table(
        "audit_logs",
        sa.Column("actor_id", sa.UUID(), nullable=True),
        sa.Column("company_id", sa.UUID(), nullable=True),
        sa.Column("action", sa.String(length=100), nullable=False),
        sa.Column("entity_type", sa.String(length=50), nullable=False),
        sa.Column("entity_id", sa.UUID(), nullable=True),
        sa.Column("old_data", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("new_data", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("ip_address", postgresql.INET(), nullable=True),
        sa.Column("user_agent", sa.String(length=500), nullable=True),
        sa.Column("request_id", sa.String(length=64), nullable=True),
        sa.Column("id", sa.UUID(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["actor_id"], ["users.id"], name=op.f("fk_audit_logs_actor_id_users")
        ),
        sa.ForeignKeyConstraint(
            ["company_id"], ["companies.id"], name=op.f("fk_audit_logs_company_id_companies")
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_audit_logs")),
    )
    op.create_index(
        "ix_audit_logs_actor_id_created_at", "audit_logs", ["actor_id", "created_at"], unique=False
    )
    op.create_index(
        "ix_audit_logs_company_id_created_at",
        "audit_logs",
        ["company_id", "created_at"],
        unique=False,
    )
    op.create_index(
        "ix_audit_logs_entity_type_entity_id",
        "audit_logs",
        ["entity_type", "entity_id"],
        unique=False,
    )
    op.create_table(
        "brands",
        sa.Column("company_id", sa.UUID(), nullable=False),
        sa.Column("code", sa.String(length=50), nullable=False),
        sa.Column("name", sa.String(length=255), nullable=False),
        sa.Column("logo_path", sa.String(length=500), nullable=True),
        sa.Column("status", sa.String(length=20), server_default="ACTIVE", nullable=False),
        sa.Column("id", sa.UUID(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint("status IN ('ACTIVE', 'INACTIVE')", name=op.f("ck_brands_status")),
        sa.ForeignKeyConstraint(
            ["company_id"], ["companies.id"], name=op.f("fk_brands_company_id_companies")
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_brands")),
        sa.UniqueConstraint("company_id", "code", name=op.f("uq_brands_company_id_code")),
        sa.UniqueConstraint("company_id", "id", name=op.f("uq_brands_company_id_id")),
    )
    op.create_index(op.f("ix_brands_company_id"), "brands", ["company_id"], unique=False)
    op.create_table(
        "card_exports",
        sa.Column("company_id", sa.UUID(), nullable=False),
        sa.Column("export_type", sa.String(length=20), nullable=False),
        sa.Column(
            "filters", postgresql.JSONB(astext_type=sa.Text()), server_default="{}", nullable=False
        ),
        sa.Column(
            "print_settings",
            postgresql.JSONB(astext_type=sa.Text()),
            server_default="{}",
            nullable=False,
        ),
        sa.Column("status", sa.String(length=20), server_default="QUEUED", nullable=False),
        sa.Column("total_records", sa.Integer(), server_default="0", nullable=False),
        sa.Column("success_records", sa.Integer(), server_default="0", nullable=False),
        sa.Column("failed_records", sa.Integer(), server_default="0", nullable=False),
        sa.Column("file_path", sa.String(length=500), nullable=True),
        sa.Column("created_by", sa.UUID(), nullable=False),
        sa.Column("id", sa.UUID(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "export_type IN ('SINGLE', 'BATCH')", name=op.f("ck_card_exports_export_type")
        ),
        sa.CheckConstraint(
            "status IN ('QUEUED', 'RUNNING', 'DONE', 'FAILED')", name=op.f("ck_card_exports_status")
        ),
        sa.ForeignKeyConstraint(
            ["company_id"], ["companies.id"], name=op.f("fk_card_exports_company_id_companies")
        ),
        sa.ForeignKeyConstraint(
            ["created_by"], ["users.id"], name=op.f("fk_card_exports_created_by_users")
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_card_exports")),
    )
    op.create_index(
        "ix_card_exports_company_id_created_at",
        "card_exports",
        ["company_id", "created_at"],
        unique=False,
    )
    op.create_table(
        "card_templates",
        sa.Column("company_id", sa.UUID(), nullable=True),
        sa.Column("scope", sa.String(length=20), nullable=False),
        sa.Column("code", sa.String(length=50), nullable=False),
        sa.Column("name", sa.String(length=255), nullable=False),
        sa.Column("current_version_id", sa.UUID(), nullable=True),
        sa.Column("status", sa.String(length=20), server_default="DRAFT", nullable=False),
        sa.Column("id", sa.UUID(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "(scope = 'SYSTEM' AND company_id IS NULL) OR (scope = 'COMPANY' AND company_id IS NOT NULL)",
            name=op.f("ck_card_templates_scope_company"),
        ),
        sa.CheckConstraint("scope IN ('SYSTEM', 'COMPANY')", name=op.f("ck_card_templates_scope")),
        sa.CheckConstraint(
            "status IN ('DRAFT', 'ACTIVE', 'RETIRED')", name=op.f("ck_card_templates_status")
        ),
        sa.ForeignKeyConstraint(
            ["company_id"], ["companies.id"], name=op.f("fk_card_templates_company_id_companies")
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_card_templates")),
        sa.UniqueConstraint(
            "company_id",
            "code",
            name=op.f("uq_card_templates_company_id_code"),
            postgresql_nulls_not_distinct=True,
        ),
    )
    op.create_index(
        op.f("ix_card_templates_company_id"), "card_templates", ["company_id"], unique=False
    )
    op.create_table(
        "company_field_settings",
        sa.Column("company_id", sa.UUID(), nullable=False),
        sa.Column("field_id", sa.UUID(), nullable=False),
        sa.Column("is_enabled", sa.Boolean(), server_default=sa.text("true"), nullable=False),
        sa.Column("is_required", sa.Boolean(), server_default=sa.text("false"), nullable=False),
        sa.Column("visible_on_card", sa.Boolean(), server_default=sa.text("true"), nullable=False),
        sa.Column(
            "visible_on_public_page", sa.Boolean(), server_default=sa.text("true"), nullable=False
        ),
        sa.Column(
            "employee_can_edit", sa.Boolean(), server_default=sa.text("true"), nullable=False
        ),
        sa.Column("display_order", sa.Integer(), server_default="0", nullable=False),
        sa.Column("default_value", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["company_id"],
            ["companies.id"],
            name=op.f("fk_company_field_settings_company_id_companies"),
        ),
        sa.ForeignKeyConstraint(
            ["field_id"],
            ["field_definitions.id"],
            name=op.f("fk_company_field_settings_field_id_field_definitions"),
        ),
        sa.PrimaryKeyConstraint("company_id", "field_id", name=op.f("pk_company_field_settings")),
    )
    op.create_table(
        "departments",
        sa.Column("company_id", sa.UUID(), nullable=False),
        sa.Column("parent_id", sa.UUID(), nullable=True),
        sa.Column("code", sa.String(length=50), nullable=False),
        sa.Column("name", sa.String(length=255), nullable=False),
        sa.Column("status", sa.String(length=20), server_default="ACTIVE", nullable=False),
        sa.Column("id", sa.UUID(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint("status IN ('ACTIVE', 'INACTIVE')", name=op.f("ck_departments_status")),
        sa.CheckConstraint(
            "parent_id IS NULL OR parent_id <> id", name=op.f("ck_departments_not_self_parent")
        ),
        sa.ForeignKeyConstraint(
            ["company_id", "parent_id"],
            ["departments.company_id", "departments.id"],
            name="fk_departments_parent_same_company",
        ),
        sa.ForeignKeyConstraint(
            ["company_id"], ["companies.id"], name=op.f("fk_departments_company_id_companies")
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_departments")),
        sa.UniqueConstraint("company_id", "code", name=op.f("uq_departments_company_id_code")),
        sa.UniqueConstraint("company_id", "id", name=op.f("uq_departments_company_id_id")),
    )
    op.create_index(op.f("ix_departments_company_id"), "departments", ["company_id"], unique=False)
    op.create_table(
        "login_history",
        sa.Column("id", sa.BigInteger(), sa.Identity(always=True), nullable=False),
        sa.Column("user_id", sa.UUID(), nullable=True),
        sa.Column("email_attempted", postgresql.CITEXT(), nullable=False),
        sa.Column("success", sa.Boolean(), nullable=False),
        sa.Column("failure_reason", sa.String(length=50), nullable=True),
        sa.Column("ip_address", postgresql.INET(), nullable=True),
        sa.Column("user_agent", sa.String(length=500), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["user_id"], ["users.id"], name=op.f("fk_login_history_user_id_users")
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_login_history")),
    )
    op.create_index(
        "ix_login_history_user_id_created_at",
        "login_history",
        ["user_id", sa.literal_column("created_at DESC")],
        unique=False,
    )
    op.create_table(
        "positions",
        sa.Column("company_id", sa.UUID(), nullable=False),
        sa.Column("code", sa.String(length=50), nullable=False),
        sa.Column("name", sa.String(length=255), nullable=False),
        sa.Column("name_en", sa.String(length=255), nullable=True),
        sa.Column("status", sa.String(length=20), server_default="ACTIVE", nullable=False),
        sa.Column("id", sa.UUID(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint("status IN ('ACTIVE', 'INACTIVE')", name=op.f("ck_positions_status")),
        sa.ForeignKeyConstraint(
            ["company_id"], ["companies.id"], name=op.f("fk_positions_company_id_companies")
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_positions")),
        sa.UniqueConstraint("company_id", "code", name=op.f("uq_positions_company_id_code")),
        sa.UniqueConstraint("company_id", "id", name=op.f("uq_positions_company_id_id")),
    )
    op.create_index(op.f("ix_positions_company_id"), "positions", ["company_id"], unique=False)
    op.create_table(
        "role_permissions",
        sa.Column("role_id", sa.UUID(), nullable=False),
        sa.Column("permission_id", sa.UUID(), nullable=False),
        sa.ForeignKeyConstraint(
            ["permission_id"],
            ["permissions.id"],
            name=op.f("fk_role_permissions_permission_id_permissions"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["role_id"],
            ["roles.id"],
            name=op.f("fk_role_permissions_role_id_roles"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("role_id", "permission_id", name=op.f("pk_role_permissions")),
    )
    op.create_table(
        "user_sessions",
        sa.Column("user_id", sa.UUID(), nullable=False),
        sa.Column("refresh_token_hash", sa.String(length=128), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("revoked_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("ip_address", postgresql.INET(), nullable=True),
        sa.Column("user_agent", sa.String(length=500), nullable=True),
        sa.Column("id", sa.UUID(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["user_id"], ["users.id"], name=op.f("fk_user_sessions_user_id_users")
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_user_sessions")),
        sa.UniqueConstraint("refresh_token_hash", name=op.f("uq_user_sessions_refresh_token_hash")),
    )
    op.create_index(
        "ix_user_sessions_user_id_active", "user_sessions", ["user_id", "revoked_at"], unique=False
    )
    op.create_table(
        "card_template_versions",
        sa.Column("template_id", sa.UUID(), nullable=False),
        sa.Column("version_number", sa.Integer(), nullable=False),
        sa.Column(
            "front_config",
            postgresql.JSONB(astext_type=sa.Text()),
            server_default="{}",
            nullable=False,
        ),
        sa.Column(
            "back_config",
            postgresql.JSONB(astext_type=sa.Text()),
            server_default="{}",
            nullable=False,
        ),
        sa.Column(
            "qr_config",
            postgresql.JSONB(astext_type=sa.Text()),
            server_default="{}",
            nullable=False,
        ),
        sa.Column("preview_image_path", sa.String(length=500), nullable=True),
        sa.Column("published_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("id", sa.UUID(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["template_id"],
            ["card_templates.id"],
            name=op.f("fk_card_template_versions_template_id_card_templates"),
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_card_template_versions")),
        sa.UniqueConstraint(
            "template_id",
            "version_number",
            name=op.f("uq_card_template_versions_template_id_version_number"),
        ),
    )
    op.create_table(
        "company_template_grants",
        sa.Column("company_id", sa.UUID(), nullable=False),
        sa.Column("template_id", sa.UUID(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["company_id"],
            ["companies.id"],
            name=op.f("fk_company_template_grants_company_id_companies"),
        ),
        sa.ForeignKeyConstraint(
            ["template_id"],
            ["card_templates.id"],
            name=op.f("fk_company_template_grants_template_id_card_templates"),
        ),
        sa.PrimaryKeyConstraint(
            "company_id", "template_id", name=op.f("pk_company_template_grants")
        ),
    )
    op.create_table(
        "memberships",
        sa.Column("user_id", sa.UUID(), nullable=False),
        sa.Column("company_id", sa.UUID(), nullable=False),
        sa.Column("role_id", sa.UUID(), nullable=False),
        sa.Column("department_id", sa.UUID(), nullable=True),
        sa.Column("position_id", sa.UUID(), nullable=True),
        sa.Column("employee_code", sa.String(length=50), nullable=True),
        sa.Column("start_date", sa.Date(), nullable=True),
        sa.Column("end_date", sa.Date(), nullable=True),
        sa.Column(
            "employment_status", sa.String(length=20), server_default="ACTIVE", nullable=False
        ),
        sa.Column("id", sa.UUID(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "employment_status IN ('ACTIVE', 'ON_LEAVE', 'TERMINATED')",
            name=op.f("ck_memberships_status"),
        ),
        sa.CheckConstraint(
            "end_date IS NULL OR start_date IS NULL OR end_date >= start_date",
            name=op.f("ck_memberships_date_range"),
        ),
        sa.ForeignKeyConstraint(
            ["company_id", "department_id"],
            ["departments.company_id", "departments.id"],
            name="fk_memberships_department_same_company",
        ),
        sa.ForeignKeyConstraint(
            ["company_id", "position_id"],
            ["positions.company_id", "positions.id"],
            name="fk_memberships_position_same_company",
        ),
        sa.ForeignKeyConstraint(
            ["company_id"], ["companies.id"], name=op.f("fk_memberships_company_id_companies")
        ),
        sa.ForeignKeyConstraint(
            ["role_id"], ["roles.id"], name=op.f("fk_memberships_role_id_roles")
        ),
        sa.ForeignKeyConstraint(
            ["user_id"], ["users.id"], name=op.f("fk_memberships_user_id_users")
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_memberships")),
        sa.UniqueConstraint(
            "id", "user_id", "company_id", name=op.f("uq_memberships_id_user_id_company_id")
        ),
        sa.UniqueConstraint(
            "user_id", "company_id", name=op.f("uq_memberships_user_id_company_id")
        ),
    )
    op.create_index(op.f("ix_memberships_company_id"), "memberships", ["company_id"], unique=False)
    op.create_index(op.f("ix_memberships_user_id"), "memberships", ["user_id"], unique=False)
    op.create_index(
        "uq_memberships_company_id_employee_code",
        "memberships",
        ["company_id", "employee_code"],
        unique=True,
        postgresql_where=sa.text("employee_code IS NOT NULL"),
    )
    op.create_table(
        "card_profiles",
        sa.Column("membership_id", sa.UUID(), nullable=False),
        sa.Column("user_id", sa.UUID(), nullable=False),
        sa.Column("company_id", sa.UUID(), nullable=False),
        sa.Column("brand_id", sa.UUID(), nullable=True),
        sa.Column("current_version_id", sa.UUID(), nullable=True),
        sa.Column("status", sa.String(length=20), server_default="ACTIVE", nullable=False),
        sa.Column("is_public", sa.Boolean(), server_default=sa.text("true"), nullable=False),
        sa.Column(
            "employee_can_edit", sa.Boolean(), server_default=sa.text("true"), nullable=False
        ),
        sa.Column("public_mode", sa.String(length=20), server_default="NORMAL", nullable=False),
        sa.Column("lock_version", sa.Integer(), server_default="0", nullable=False),
        sa.Column("id", sa.UUID(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "public_mode IN ('NORMAL', 'LEFT_COMPANY')", name=op.f("ck_card_profiles_public_mode")
        ),
        sa.CheckConstraint(
            "status IN ('ACTIVE', 'LOCKED', 'ARCHIVED')", name=op.f("ck_card_profiles_status")
        ),
        sa.ForeignKeyConstraint(
            ["company_id", "brand_id"],
            ["brands.company_id", "brands.id"],
            name="fk_card_profiles_brand_same_company",
        ),
        sa.ForeignKeyConstraint(
            ["company_id"], ["companies.id"], name=op.f("fk_card_profiles_company_id_companies")
        ),
        sa.ForeignKeyConstraint(
            ["membership_id", "user_id", "company_id"],
            ["memberships.id", "memberships.user_id", "memberships.company_id"],
            name="fk_card_profiles_membership_consistent",
        ),
        sa.ForeignKeyConstraint(
            ["user_id"], ["users.id"], name=op.f("fk_card_profiles_user_id_users")
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_card_profiles")),
        sa.UniqueConstraint("membership_id", name=op.f("uq_card_profiles_membership_id")),
    )
    op.create_index(
        "ix_card_profiles_company_id_status",
        "card_profiles",
        ["company_id", "status"],
        unique=False,
    )
    op.create_index(op.f("ix_card_profiles_user_id"), "card_profiles", ["user_id"], unique=False)
    op.create_table(
        "offboarding_actions",
        sa.Column("membership_id", sa.UUID(), nullable=False),
        sa.Column("profile_id", sa.UUID(), nullable=True),
        sa.Column("action", sa.String(length=30), nullable=False),
        sa.Column("reason", sa.String(length=500), nullable=True),
        sa.Column("effective_date", sa.Date(), nullable=False),
        sa.Column("actor_id", sa.UUID(), nullable=False),
        sa.Column("id", sa.UUID(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "action IN ('QR_REVOKE', 'QR_SUSPEND', 'SHOW_LEFT_NOTICE', 'QR_EXPIRE_ON', 'ARCHIVE_PROFILE', 'REVOKE_EDIT')",
            name=op.f("ck_offboarding_actions_action"),
        ),
        sa.ForeignKeyConstraint(
            ["actor_id"], ["users.id"], name=op.f("fk_offboarding_actions_actor_id_users")
        ),
        sa.ForeignKeyConstraint(
            ["membership_id"],
            ["memberships.id"],
            name=op.f("fk_offboarding_actions_membership_id_memberships"),
        ),
        sa.ForeignKeyConstraint(
            ["profile_id"],
            ["card_profiles.id"],
            name=op.f("fk_offboarding_actions_profile_id_card_profiles"),
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_offboarding_actions")),
    )
    op.create_index(
        op.f("ix_offboarding_actions_membership_id"),
        "offboarding_actions",
        ["membership_id"],
        unique=False,
    )
    op.create_table(
        "profile_versions",
        sa.Column("profile_id", sa.UUID(), nullable=False),
        sa.Column("version_number", sa.Integer(), nullable=False),
        sa.Column("data", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("template_version_id", sa.UUID(), nullable=True),
        sa.Column("source", sa.String(length=20), nullable=False),
        sa.Column("restored_from_id", sa.UUID(), nullable=True),
        sa.Column("change_note", sa.String(length=500), nullable=True),
        sa.Column("created_by", sa.UUID(), nullable=True),
        sa.Column("id", sa.UUID(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "source IN ('CREATE', 'EDIT', 'ADMIN_EDIT', 'ORG_SYNC', 'RESTORE', 'TEMPLATE_CHANGE')",
            name=op.f("ck_profile_versions_source"),
        ),
        sa.CheckConstraint(
            "version_number > 0", name=op.f("ck_profile_versions_version_number_positive")
        ),
        sa.ForeignKeyConstraint(
            ["created_by"], ["users.id"], name=op.f("fk_profile_versions_created_by_users")
        ),
        sa.ForeignKeyConstraint(
            ["profile_id"],
            ["card_profiles.id"],
            name=op.f("fk_profile_versions_profile_id_card_profiles"),
        ),
        sa.ForeignKeyConstraint(
            ["restored_from_id"],
            ["profile_versions.id"],
            name=op.f("fk_profile_versions_restored_from_id_profile_versions"),
        ),
        sa.ForeignKeyConstraint(
            ["template_version_id"],
            ["card_template_versions.id"],
            name=op.f("fk_profile_versions_template_version_id_card_template_versions"),
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_profile_versions")),
        sa.UniqueConstraint("profile_id", "id", name=op.f("uq_profile_versions_profile_id_id")),
        sa.UniqueConstraint(
            "profile_id",
            "version_number",
            name=op.f("uq_profile_versions_profile_id_version_number"),
        ),
    )
    op.create_table(
        "qr_codes",
        sa.Column("profile_id", sa.UUID(), nullable=False),
        sa.Column("token", sa.String(length=64), nullable=False),
        sa.Column("status", sa.String(length=20), server_default="ACTIVE", nullable=False),
        sa.Column("activated_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("suspended_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("revoked_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("status_reason", sa.String(length=500), nullable=True),
        sa.Column("id", sa.UUID(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "status IN ('INACTIVE', 'ACTIVE', 'SUSPENDED', 'EXPIRED', 'REVOKED')",
            name=op.f("ck_qr_codes_status"),
        ),
        sa.ForeignKeyConstraint(
            ["profile_id"], ["card_profiles.id"], name=op.f("fk_qr_codes_profile_id_card_profiles")
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_qr_codes")),
        sa.UniqueConstraint("token", name=op.f("uq_qr_codes_token")),
    )
    op.create_index(op.f("ix_qr_codes_profile_id"), "qr_codes", ["profile_id"], unique=False)
    op.create_index(
        "uq_qr_codes_profile_id_live",
        "qr_codes",
        ["profile_id"],
        unique=True,
        postgresql_where=sa.text("status IN ('INACTIVE', 'ACTIVE', 'SUSPENDED')"),
    )
    op.create_table(
        "card_export_items",
        sa.Column("export_id", sa.UUID(), nullable=False),
        sa.Column("profile_id", sa.UUID(), nullable=False),
        sa.Column("profile_version_id", sa.UUID(), nullable=False),
        sa.Column("status", sa.String(length=20), nullable=True),
        sa.Column("error_code", sa.String(length=50), nullable=True),
        sa.Column("id", sa.UUID(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "status IN ('OK', 'SKIPPED', 'FAILED')", name=op.f("ck_card_export_items_status")
        ),
        sa.ForeignKeyConstraint(
            ["export_id"],
            ["card_exports.id"],
            name=op.f("fk_card_export_items_export_id_card_exports"),
        ),
        sa.ForeignKeyConstraint(
            ["profile_id"],
            ["card_profiles.id"],
            name=op.f("fk_card_export_items_profile_id_card_profiles"),
        ),
        sa.ForeignKeyConstraint(
            ["profile_version_id"],
            ["profile_versions.id"],
            name=op.f("fk_card_export_items_profile_version_id_profile_versions"),
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_card_export_items")),
    )
    op.create_index(
        op.f("ix_card_export_items_export_id"), "card_export_items", ["export_id"], unique=False
    )
    op.create_table(
        "qr_scans",
        sa.Column("id", sa.BigInteger(), sa.Identity(always=True), nullable=False),
        sa.Column("qr_code_id", sa.UUID(), nullable=False),
        sa.Column("company_id", sa.UUID(), nullable=False),
        sa.Column(
            "scanned_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("ip_address", postgresql.INET(), nullable=True),
        sa.Column("user_agent", sa.String(length=500), nullable=True),
        sa.Column("referer", sa.String(length=500), nullable=True),
        sa.Column("outcome", sa.String(length=20), nullable=False),
        sa.CheckConstraint(
            "outcome IN ('SHOWN', 'BLOCKED', 'LEFT_NOTICE')", name=op.f("ck_qr_scans_outcome")
        ),
        sa.ForeignKeyConstraint(
            ["qr_code_id"], ["qr_codes.id"], name=op.f("fk_qr_scans_qr_code_id_qr_codes")
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_qr_scans")),
    )
    op.create_index(
        "ix_qr_scans_company_id_scanned_at", "qr_scans", ["company_id", "scanned_at"], unique=False
    )
    op.create_index(
        "ix_qr_scans_qr_code_id_scanned_at",
        "qr_scans",
        ["qr_code_id", sa.literal_column("scanned_at DESC")],
        unique=False,
    )

    # Khóa ngoại vòng (bảng tham chiếu lẫn nhau) thêm sau khi đủ bảng.
    op.create_foreign_key(
        "fk_companies_default_template_version_id_card_template_versions",
        "companies",
        "card_template_versions",
        ["default_template_version_id"],
        ["id"],
    )
    op.create_foreign_key(
        "fk_card_templates_current_version_id_card_template_versions",
        "card_templates",
        "card_template_versions",
        ["current_version_id"],
        ["id"],
    )
    op.create_foreign_key(
        "fk_card_profiles_current_version_own",
        "card_profiles",
        "profile_versions",
        ["id", "current_version_id"],
        ["profile_id", "id"],
    )

    seed_reference_data()


def downgrade() -> None:
    op.drop_constraint(
        "fk_companies_default_template_version_id_card_template_versions",
        "companies",
        type_="foreignkey",
    )
    op.drop_constraint(
        "fk_card_templates_current_version_id_card_template_versions",
        "card_templates",
        type_="foreignkey",
    )
    op.drop_constraint("fk_card_profiles_current_version_own", "card_profiles", type_="foreignkey")
    op.drop_index("ix_qr_scans_qr_code_id_scanned_at", table_name="qr_scans")
    op.drop_index("ix_qr_scans_company_id_scanned_at", table_name="qr_scans")
    op.drop_table("qr_scans")
    op.drop_index(op.f("ix_card_export_items_export_id"), table_name="card_export_items")
    op.drop_table("card_export_items")
    op.drop_index(
        "uq_qr_codes_profile_id_live",
        table_name="qr_codes",
        postgresql_where=sa.text("status IN ('INACTIVE', 'ACTIVE', 'SUSPENDED')"),
    )
    op.drop_index(op.f("ix_qr_codes_profile_id"), table_name="qr_codes")
    op.drop_table("qr_codes")
    op.drop_table("profile_versions")
    op.drop_index(op.f("ix_offboarding_actions_membership_id"), table_name="offboarding_actions")
    op.drop_table("offboarding_actions")
    op.drop_index(op.f("ix_card_profiles_user_id"), table_name="card_profiles")
    op.drop_index("ix_card_profiles_company_id_status", table_name="card_profiles")
    op.drop_table("card_profiles")
    op.drop_index(
        "uq_memberships_company_id_employee_code",
        table_name="memberships",
        postgresql_where=sa.text("employee_code IS NOT NULL"),
    )
    op.drop_index(op.f("ix_memberships_user_id"), table_name="memberships")
    op.drop_index(op.f("ix_memberships_company_id"), table_name="memberships")
    op.drop_table("memberships")
    op.drop_table("company_template_grants")
    op.drop_table("card_template_versions")
    op.drop_index("ix_user_sessions_user_id_active", table_name="user_sessions")
    op.drop_table("user_sessions")
    op.drop_table("role_permissions")
    op.drop_index(op.f("ix_positions_company_id"), table_name="positions")
    op.drop_table("positions")
    op.drop_index("ix_login_history_user_id_created_at", table_name="login_history")
    op.drop_table("login_history")
    op.drop_index(op.f("ix_departments_company_id"), table_name="departments")
    op.drop_table("departments")
    op.drop_table("company_field_settings")
    op.drop_index(op.f("ix_card_templates_company_id"), table_name="card_templates")
    op.drop_table("card_templates")
    op.drop_index("ix_card_exports_company_id_created_at", table_name="card_exports")
    op.drop_table("card_exports")
    op.drop_index(op.f("ix_brands_company_id"), table_name="brands")
    op.drop_table("brands")
    op.drop_index("ix_audit_logs_entity_type_entity_id", table_name="audit_logs")
    op.drop_index("ix_audit_logs_company_id_created_at", table_name="audit_logs")
    op.drop_index("ix_audit_logs_actor_id_created_at", table_name="audit_logs")
    op.drop_table("audit_logs")
    op.drop_table("users")
    op.drop_table("roles")
    op.drop_table("permissions")
    op.drop_table("field_definitions")
    op.drop_table("companies")
