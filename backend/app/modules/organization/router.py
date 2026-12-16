"""Thương hiệu, phòng ban, chức danh của một công ty (chỉ Super Admin).

Ba loại có cùng mẫu API: GET/POST /companies/{id}/<loại>, PATCH /companies/{id}/<loại>/{item_id}.
Không xóa cứng: "ngừng" = PATCH status INACTIVE.
"""

import uuid
from typing import Literal

from fastapi import APIRouter, Query, status
from pydantic import BaseModel
from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import DB, Meta, SuperAdmin
from app.core.errors import BusinessRuleError, ConflictError, NotFoundError
from app.modules.audit import service as audit
from app.modules.companies.router import get_company_or_404
from app.modules.organization.models import Brand, Department, Position
from app.modules.organization.schemas import (
    BrandCreate,
    BrandOut,
    BrandUpdate,
    DepartmentCreate,
    DepartmentOut,
    DepartmentUpdate,
    PositionCreate,
    PositionOut,
    PositionUpdate,
)
from app.modules.profiles.org_sync import sync_profiles

router = APIRouter(prefix="/companies/{company_id}", tags=["organization"])

# Đổi các trường này ⇒ nhóm business của hồ sơ thay đổi.
_SYNC_FIELDS = {"name"}


async def _validate_department_parent(
    db: AsyncSession, company_id: uuid.UUID, dept_id: uuid.UUID | None, parent_id: uuid.UUID
) -> None:
    parent = await db.get(Department, parent_id)
    if parent is None or parent.company_id != company_id:
        raise BusinessRuleError("Phòng ban cha không hợp lệ", code="INVALID_PARENT_DEPARTMENT")
    # Chặn vòng lặp: đi ngược lên các cấp cha của parent mới.
    seen: set[uuid.UUID] = set()
    node: Department | None = parent
    while node is not None:
        if node.id == dept_id or node.id in seen:
            raise BusinessRuleError(
                "Không thể chọn phòng ban con làm phòng ban cha", code="DEPARTMENT_CYCLE"
            )
        seen.add(node.id)
        node = await db.get(Department, node.parent_id) if node.parent_id else None


def _register(
    *,
    path: str,
    model: type,
    entity: str,
    out: type[BaseModel],
    create: type[BaseModel],
    update: type[BaseModel],
    fields: tuple[str, ...],
    order_by,
) -> None:
    not_found_code = f"{entity.upper()}_NOT_FOUND"

    async def _get(db: AsyncSession, company_id: uuid.UUID, item_id: uuid.UUID):
        item = await db.get(model, item_id)
        if item is None or item.company_id != company_id:
            raise NotFoundError(code=not_found_code)
        return item

    async def _ensure_code_free(db, company_id, code, exclude=None):
        stmt = select(model.id).where(
            model.company_id == company_id, func.upper(model.code) == code.upper()
        )
        if exclude:
            stmt = stmt.where(model.id != exclude)
        if await db.scalar(stmt):
            raise ConflictError("Mã đã tồn tại trong công ty", code="CODE_EXISTS")

    async def list_items(
        company_id: uuid.UUID,
        admin: SuperAdmin,
        db: DB,
        q: str | None = Query(None, max_length=100),
        status_: Literal["ACTIVE", "INACTIVE"] | None = Query(None, alias="status"),
    ):
        await get_company_or_404(db, company_id)
        stmt = select(model).where(model.company_id == company_id).order_by(*order_by)
        if q and q.strip():
            like = f"%{q.strip()}%"
            stmt = stmt.where(or_(model.code.ilike(like), model.name.ilike(like)))
        if status_:
            stmt = stmt.where(model.status == status_)
        return (await db.scalars(stmt)).all()

    async def create_item(
        company_id: uuid.UUID, body: create, admin: SuperAdmin, db: DB, meta: Meta
    ):  # type: ignore[valid-type]
        await get_company_or_404(db, company_id)
        data = body.model_dump()
        await _ensure_code_free(db, company_id, data["code"])
        if data.get("parent_id"):
            await _validate_department_parent(db, company_id, None, data["parent_id"])
        item = model(company_id=company_id, **data)
        db.add(item)
        await db.flush()
        await audit.record(
            db,
            actor_id=admin.user_id,
            action=f"{entity}.create",
            entity_type=entity,
            entity_id=item.id,
            company_id=company_id,
            new_data=audit.snapshot(item, fields),
            meta=meta,
        )
        await db.commit()
        await db.refresh(item)
        return item

    async def update_item(
        company_id: uuid.UUID,
        item_id: uuid.UUID,
        body: update,  # type: ignore[valid-type]
        admin: SuperAdmin,
        db: DB,
        meta: Meta,
    ):
        item = await _get(db, company_id, item_id)
        changes = body.model_dump(exclude_unset=True)
        for required in ("code", "name", "status"):
            if required in changes and changes[required] is None:
                changes.pop(required)
        if "code" in changes:
            await _ensure_code_free(db, company_id, changes["code"], exclude=item.id)
        if changes.get("parent_id"):
            await _validate_department_parent(db, company_id, item.id, changes["parent_id"])

        old = audit.snapshot(item, fields)
        for key, value in changes.items():
            setattr(item, key, value)
        old_d, new_d = audit.diff(old, audit.snapshot(item, fields))
        if new_d:
            await audit.record(
                db,
                actor_id=admin.user_id,
                action=f"{entity}.update",
                entity_type=entity,
                entity_id=item.id,
                company_id=company_id,
                old_data=old_d,
                new_data=new_d,
                meta=meta,
            )
            if _SYNC_FIELDS & new_d.keys():
                await sync_profiles(db, admin.user_id, company_id=company_id)
        await db.commit()
        await db.refresh(item)
        return item

    router.add_api_route(
        f"/{path}", list_items, methods=["GET"], response_model=list[out], name=f"list_{path}"
    )
    router.add_api_route(
        f"/{path}",
        create_item,
        methods=["POST"],
        response_model=out,
        status_code=status.HTTP_201_CREATED,
        name=f"create_{path}",
    )
    router.add_api_route(
        f"/{path}/{{item_id}}",
        update_item,
        methods=["PATCH"],
        response_model=out,
        name=f"update_{path}",
    )


_register(
    path="brands",
    model=Brand,
    entity="brand",
    out=BrandOut,
    create=BrandCreate,
    update=BrandUpdate,
    fields=("code", "name", "logo_path", "status"),
    order_by=(Brand.name, Brand.id),
)
_register(
    path="departments",
    model=Department,
    entity="department",
    out=DepartmentOut,
    create=DepartmentCreate,
    update=DepartmentUpdate,
    fields=("code", "name", "parent_id", "status"),
    order_by=(Department.name, Department.id),
)
_register(
    path="positions",
    model=Position,
    entity="position",
    out=PositionOut,
    create=PositionCreate,
    update=PositionUpdate,
    fields=("code", "name", "name_en", "status"),
    order_by=(Position.name, Position.id),
)
