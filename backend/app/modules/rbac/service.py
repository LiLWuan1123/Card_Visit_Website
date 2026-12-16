"""Tính quyền: Super Admin có mọi quyền; Nhân viên theo vai trò của membership."""

import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.rbac.models import Permission, Role, RolePermission

DEFAULT_ROLE_CODE = "EMPLOYEE"


async def all_permission_codes(db: AsyncSession) -> list[str]:
    return list((await db.scalars(select(Permission.code).order_by(Permission.code))).all())


async def role_permission_codes(db: AsyncSession, role_ids: list[uuid.UUID]) -> dict:
    """{role_id: [mã quyền]} cho nhiều vai trò trong 1 query."""
    result: dict[uuid.UUID, list[str]] = {rid: [] for rid in role_ids}
    if not role_ids:
        return result
    rows = await db.execute(
        select(RolePermission.role_id, Permission.code)
        .join(Permission, Permission.id == RolePermission.permission_id)
        .where(RolePermission.role_id.in_(role_ids))
        .order_by(Permission.code)
    )
    for role_id, code in rows:
        result[role_id].append(code)
    return result


async def default_role(db: AsyncSession) -> Role:
    role = await db.scalar(select(Role).where(Role.code == DEFAULT_ROLE_CODE))
    if role is None:  # pragma: no cover - migration 0001 luôn tạo vai trò này
        raise RuntimeError("Thiếu vai trò EMPLOYEE, hãy chạy alembic upgrade head")
    return role
