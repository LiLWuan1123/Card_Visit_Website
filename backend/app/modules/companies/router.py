"""/companies: công ty (Super Admin quản trị; Nhân viên chỉ xem công ty mình thuộc)."""

import uuid
from typing import Literal

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy import func, or_, select

from app.api.deps import DB, CurrentAuth, Meta, SuperAdmin
from app.core.errors import ConflictError, NotFoundError
from app.core.pagination import Page, PageParams, page_params, paginate
from app.modules.audit import service as audit
from app.modules.companies.models import Company
from app.modules.companies.schemas import (
    CompanyCreate,
    CompanyListItem,
    CompanyOut,
    CompanyUpdate,
    StatusUpdate,
)
from app.modules.memberships.models import Membership
from app.modules.profiles.org_sync import sync_profiles

router = APIRouter(prefix="/companies", tags=["companies"])

COMPANY_AUDIT_FIELDS = (
    "code",
    "name",
    "display_name",
    "logo_path",
    "website",
    "email",
    "phone",
    "address",
    "tax_code",
    "brand_settings",
    "status",
)
# Đổi các trường này ⇒ nhóm business của hồ sơ thay đổi.
_SYNC_FIELDS = {"name", "display_name", "address"}


async def get_company_or_404(db: DB, company_id: uuid.UUID) -> Company:
    company = await db.get(Company, company_id)
    if company is None:
        raise NotFoundError("Không tìm thấy công ty", code="COMPANY_NOT_FOUND")
    return company


async def _ensure_code_free(db: DB, code: str, exclude: uuid.UUID | None = None) -> None:
    stmt = select(Company.id).where(func.upper(Company.code) == code.upper())
    if exclude:
        stmt = stmt.where(Company.id != exclude)
    if await db.scalar(stmt):
        raise ConflictError("Mã công ty đã tồn tại", code="CODE_EXISTS")


@router.get("", response_model=Page[CompanyListItem])
async def list_companies(
    ctx: CurrentAuth,
    db: DB,
    params: PageParams = Depends(page_params),
    status_: Literal["ACTIVE", "INACTIVE"] | None = Query(None, alias="status"),
) -> Page[CompanyListItem]:
    """Super Admin: mọi công ty. Nhân viên: công ty đang hoạt động mà mình còn làm việc."""
    member_count = (
        select(func.count())
        .select_from(Membership)
        .where(Membership.company_id == Company.id, Membership.employment_status != "TERMINATED")
        .scalar_subquery()
    )
    stmt = select(Company, member_count).order_by(Company.name, Company.id)
    if not ctx.is_super_admin:
        stmt = stmt.where(
            Company.status == "ACTIVE",
            Company.id.in_(
                select(Membership.company_id).where(
                    Membership.user_id == ctx.user_id,
                    Membership.employment_status != "TERMINATED",
                )
            ),
        )
    if search := params.search:
        stmt = stmt.where(
            or_(
                Company.code.ilike(search),
                Company.name.ilike(search),
                Company.display_name.ilike(search),
            )
        )
    if status_:
        stmt = stmt.where(Company.status == status_)
    rows, total = await paginate(db, stmt, params)
    items = [
        CompanyListItem(**CompanyOut.model_validate(c).model_dump(), member_count=n)
        for c, n in rows
    ]
    return Page(items=items, page=params.page, page_size=params.page_size, total=total)


@router.post("", response_model=CompanyOut, status_code=status.HTTP_201_CREATED)
async def create_company(body: CompanyCreate, admin: SuperAdmin, db: DB, meta: Meta) -> Company:
    await _ensure_code_free(db, body.code)
    data = body.model_dump()
    if data.get("brand_settings") is None:
        data["brand_settings"] = {}
    company = Company(**data)
    db.add(company)
    await db.flush()
    await audit.record(
        db,
        actor_id=admin.user_id,
        action="company.create",
        entity_type="company",
        entity_id=company.id,
        company_id=company.id,
        new_data=audit.snapshot(company, COMPANY_AUDIT_FIELDS),
        meta=meta,
    )
    await db.commit()
    await db.refresh(company)
    return company


@router.get("/{company_id}", response_model=CompanyOut)
async def get_company(company_id: uuid.UUID, admin: SuperAdmin, db: DB) -> Company:
    return await get_company_or_404(db, company_id)


@router.patch("/{company_id}", response_model=CompanyOut)
async def update_company(
    company_id: uuid.UUID, body: CompanyUpdate, admin: SuperAdmin, db: DB, meta: Meta
) -> Company:
    company = await get_company_or_404(db, company_id)
    changes = body.model_dump(exclude_unset=True)
    for required in ("code", "name"):
        if required in changes and changes[required] is None:
            changes.pop(required)
    if changes.get("brand_settings", {}) is None:
        changes["brand_settings"] = {}
    if "code" in changes:
        await _ensure_code_free(db, changes["code"], exclude=company.id)

    old = audit.snapshot(company, COMPANY_AUDIT_FIELDS)
    for key, value in changes.items():
        setattr(company, key, value)
    old_d, new_d = audit.diff(old, audit.snapshot(company, COMPANY_AUDIT_FIELDS))
    if new_d:
        await audit.record(
            db,
            actor_id=admin.user_id,
            action="company.update",
            entity_type="company",
            entity_id=company.id,
            company_id=company.id,
            old_data=old_d,
            new_data=new_d,
            meta=meta,
        )
        if _SYNC_FIELDS & new_d.keys():
            await sync_profiles(db, admin.user_id, company_id=company.id)
    await db.commit()
    await db.refresh(company)
    return company


@router.patch("/{company_id}/status", response_model=CompanyOut)
async def update_company_status(
    company_id: uuid.UUID, body: StatusUpdate, admin: SuperAdmin, db: DB, meta: Meta
) -> Company:
    company = await get_company_or_404(db, company_id)
    if company.status != body.status:
        await audit.record(
            db,
            actor_id=admin.user_id,
            action="company.status",
            entity_type="company",
            entity_id=company.id,
            company_id=company.id,
            old_data={"status": company.status},
            new_data={"status": body.status},
            meta=meta,
        )
        company.status = body.status
    await db.commit()
    await db.refresh(company)
    return company
