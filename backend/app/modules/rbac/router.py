"""/roles, /permissions (chỉ Super Admin).

Super Admin là cờ users.is_super_admin, không phải một vai trò.
"""

import uuid

from fastapi import APIRouter
from pydantic import BaseModel, ConfigDict
from sqlalchemy import delete, select

from app.api.deps import DB, Meta, SuperAdmin
from app.core.errors import BusinessRuleError, NotFoundError
from app.modules.audit import service as audit
from app.modules.rbac.models import Permission, Role, RolePermission
from app.modules.rbac.service import role_permission_codes

router = APIRouter(tags=["rbac"])


class PermissionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    code: str
    name: str


class RoleOut(BaseModel):
    id: uuid.UUID
    code: str
    name: str
    is_system: bool
    permissions: list[str]


class RolePermissionsUpdate(BaseModel):
    permissions: list[str]


async def _role_out(db: DB, role: Role) -> RoleOut:
    codes = (await role_permission_codes(db, [role.id]))[role.id]
    return RoleOut(
        id=role.id, code=role.code, name=role.name, is_system=role.is_system, permissions=codes
    )


@router.get("/roles", response_model=list[RoleOut])
async def list_roles(admin: SuperAdmin, db: DB) -> list[RoleOut]:
    roles = (await db.scalars(select(Role).order_by(Role.code))).all()
    perms = await role_permission_codes(db, [r.id for r in roles])
    return [
        RoleOut(id=r.id, code=r.code, name=r.name, is_system=r.is_system, permissions=perms[r.id])
        for r in roles
    ]


@router.get("/permissions", response_model=list[PermissionOut])
async def list_permissions(admin: SuperAdmin, db: DB) -> list[Permission]:
    return list((await db.scalars(select(Permission).order_by(Permission.code))).all())


@router.put("/roles/{role_id}/permissions", response_model=RoleOut)
async def set_role_permissions(
    role_id: uuid.UUID, body: RolePermissionsUpdate, admin: SuperAdmin, db: DB, meta: Meta
) -> RoleOut:
    role = await db.get(Role, role_id)
    if role is None:
        raise NotFoundError("Không tìm thấy vai trò", code="ROLE_NOT_FOUND")
    wanted = sorted(set(body.permissions))
    perms = (await db.scalars(select(Permission).where(Permission.code.in_(wanted)))).all()
    unknown = sorted(set(wanted) - {p.code for p in perms})
    if unknown:
        raise BusinessRuleError(
            "Mã quyền không tồn tại", code="UNKNOWN_PERMISSION", details={"codes": unknown}
        )
    old = (await role_permission_codes(db, [role.id]))[role.id]
    await db.execute(delete(RolePermission).where(RolePermission.role_id == role.id))
    db.add_all([RolePermission(role_id=role.id, permission_id=p.id) for p in perms])
    await audit.record(
        db,
        actor_id=admin.user_id,
        action="role.permissions",
        entity_type="role",
        entity_id=role.id,
        old_data={"permissions": old},
        new_data={"permissions": wanted},
        meta=meta,
    )
    await db.commit()
    return await _role_out(db, role)
