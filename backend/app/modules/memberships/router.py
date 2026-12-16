"""/companies/{id}/members: nhân viên trong công ty (chỉ Super Admin)."""

import uuid

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy import Select, exists, or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import aliased

from app.api.deps import DB, Meta, SuperAdmin
from app.core.errors import BusinessRuleError, ConflictError, NotFoundError
from app.core.pagination import Page, PageParams, page_params, paginate
from app.modules.audit import service as audit
from app.modules.companies.router import get_company_or_404
from app.modules.memberships.models import Membership
from app.modules.memberships.schemas import (
    EmploymentStatus,
    MemberCreate,
    MemberCreated,
    MemberOut,
    MemberRoleUpdate,
    MemberUpdate,
)
from app.modules.organization.models import Department, Position
from app.modules.profiles.models import CardProfile
from app.modules.profiles.org_sync import sync_profiles
from app.modules.rbac.models import Role
from app.modules.rbac.service import default_role
from app.modules.users.models import User
from app.modules.users.service import create_user

router = APIRouter(prefix="/companies/{company_id}/members", tags=["members"])

MEMBER_AUDIT_FIELDS = (
    "department_id",
    "position_id",
    "employee_code",
    "start_date",
    "end_date",
    "employment_status",
    "role_id",
)
_SYNC_FIELDS = {"department_id", "position_id", "employee_code"}

_dept = aliased(Department)
_pos = aliased(Position)


def _member_query() -> Select:
    has_profile = exists().where(CardProfile.membership_id == Membership.id)
    return (
        select(Membership, User, Role.code, _dept.name, _pos.name, has_profile)
        .join(User, User.id == Membership.user_id)
        .join(Role, Role.id == Membership.role_id)
        .outerjoin(_dept, _dept.id == Membership.department_id)
        .outerjoin(_pos, _pos.id == Membership.position_id)
    )


def _to_out(row) -> MemberOut:
    m, u, role_code, dept_name, pos_name, has_profile = row
    return MemberOut(
        id=m.id,
        company_id=m.company_id,
        user_id=u.id,
        email=u.email,
        full_name=u.full_name,
        phone=u.phone,
        user_status=u.status,
        role_id=m.role_id,
        role_code=role_code,
        department_id=m.department_id,
        department_name=dept_name,
        position_id=m.position_id,
        position_name=pos_name,
        employee_code=m.employee_code,
        start_date=m.start_date,
        end_date=m.end_date,
        employment_status=m.employment_status,
        has_profile=has_profile,
        created_at=m.created_at,
    )


async def _load_out(db: AsyncSession, membership_id: uuid.UUID) -> MemberOut:
    row = (await db.execute(_member_query().where(Membership.id == membership_id))).one()
    return _to_out(row)


async def _get_member(db: AsyncSession, company_id: uuid.UUID, member_id: uuid.UUID) -> Membership:
    m = await db.get(Membership, member_id)
    if m is None or m.company_id != company_id:
        raise NotFoundError("Không tìm thấy nhân viên", code="MEMBER_NOT_FOUND")
    return m


async def _validate_org_refs(
    db: AsyncSession,
    company_id: uuid.UUID,
    department_id: uuid.UUID | None,
    position_id: uuid.UUID | None,
) -> None:
    for model, ref_id, code in (
        (Department, department_id, "INVALID_DEPARTMENT"),
        (Position, position_id, "INVALID_POSITION"),
    ):
        if ref_id is None:
            continue
        item = await db.get(model, ref_id)
        if item is None or item.company_id != company_id or item.status != "ACTIVE":
            raise BusinessRuleError("Dữ liệu tổ chức không hợp lệ", code=code)


async def _ensure_employee_code_free(
    db: AsyncSession, company_id: uuid.UUID, code: str | None, exclude: uuid.UUID | None = None
) -> None:
    if not code:
        return
    stmt = select(Membership.id).where(
        Membership.company_id == company_id, Membership.employee_code == code
    )
    if exclude:
        stmt = stmt.where(Membership.id != exclude)
    if await db.scalar(stmt):
        raise ConflictError("Mã nhân viên đã tồn tại trong công ty", code="EMPLOYEE_CODE_EXISTS")


@router.get("", response_model=Page[MemberOut])
async def list_members(
    company_id: uuid.UUID,
    admin: SuperAdmin,
    db: DB,
    params: PageParams = Depends(page_params),
    department_id: uuid.UUID | None = None,
    position_id: uuid.UUID | None = None,
    employment_status: EmploymentStatus | None = Query(None),
) -> Page[MemberOut]:
    await get_company_or_404(db, company_id)
    stmt = (
        _member_query()
        .where(Membership.company_id == company_id)
        .order_by(User.full_name, Membership.id)
    )
    if search := params.search:
        stmt = stmt.where(
            or_(
                User.full_name.ilike(search),
                User.email.ilike(search),
                Membership.employee_code.ilike(search),
            )
        )
    if department_id:
        stmt = stmt.where(Membership.department_id == department_id)
    if position_id:
        stmt = stmt.where(Membership.position_id == position_id)
    if employment_status:
        stmt = stmt.where(Membership.employment_status == employment_status)
    rows, total = await paginate(db, stmt, params)
    return Page(
        items=[_to_out(r) for r in rows], page=params.page, page_size=params.page_size, total=total
    )


@router.post("", response_model=MemberCreated, status_code=status.HTTP_201_CREATED)
async def add_member(
    company_id: uuid.UUID, body: MemberCreate, admin: SuperAdmin, db: DB, meta: Meta
) -> MemberCreated:
    """Workflow W1: tạo tài khoản mới hoặc liên kết tài khoản có sẵn theo email."""
    await get_company_or_404(db, company_id)
    await _validate_org_refs(db, company_id, body.department_id, body.position_id)
    employee_code = body.employee_code.strip() if body.employee_code else None
    await _ensure_employee_code_free(db, company_id, employee_code)

    email = str(body.email)
    user = await db.scalar(select(User).where(User.email == email))
    temp_password = None
    if user is None:
        if not body.full_name:
            raise BusinessRuleError("Cần nhập họ tên cho tài khoản mới", code="FULL_NAME_REQUIRED")
        user, temp_password = await create_user(
            db, email=email, full_name=body.full_name, phone=body.phone
        )
        await audit.record(
            db,
            actor_id=admin.user_id,
            action="user.create",
            entity_type="user",
            entity_id=user.id,
            company_id=company_id,
            new_data={"email": user.email, "full_name": user.full_name},
            meta=meta,
        )
    elif await db.scalar(
        select(Membership.id).where(
            Membership.user_id == user.id, Membership.company_id == company_id
        )
    ):
        raise ConflictError("Nhân viên đã thuộc công ty này", code="MEMBER_ALREADY_EXISTS")

    role = await default_role(db)
    membership = Membership(
        user_id=user.id,
        company_id=company_id,
        role_id=role.id,
        department_id=body.department_id,
        position_id=body.position_id,
        employee_code=employee_code,
        start_date=body.start_date,
    )
    db.add(membership)
    await db.flush()
    await audit.record(
        db,
        actor_id=admin.user_id,
        action="member.create",
        entity_type="membership",
        entity_id=membership.id,
        company_id=company_id,
        new_data={
            "user_id": user.id,
            "linked_existing_user": temp_password is None,
            **audit.snapshot(membership, MEMBER_AUDIT_FIELDS),
        },
        meta=meta,
    )
    await db.commit()
    return MemberCreated(
        member=await _load_out(db, membership.id),
        created_user=temp_password is not None,
        temp_password=temp_password,
    )


@router.get("/{member_id}", response_model=MemberOut)
async def get_member(
    company_id: uuid.UUID, member_id: uuid.UUID, admin: SuperAdmin, db: DB
) -> MemberOut:
    await _get_member(db, company_id, member_id)
    return await _load_out(db, member_id)


@router.patch("/{member_id}", response_model=MemberOut)
async def update_member(
    company_id: uuid.UUID,
    member_id: uuid.UUID,
    body: MemberUpdate,
    admin: SuperAdmin,
    db: DB,
    meta: Meta,
) -> MemberOut:
    """Đổi phòng ban/chức danh/mã NV/ngày/trạng thái. Đổi thông tin tổ chức ⇒ hồ sơ có
    phiên bản mới (ORG_SYNC)."""
    m = await _get_member(db, company_id, member_id)
    changes = body.model_dump(exclude_unset=True)
    if "employment_status" in changes and changes["employment_status"] is None:
        changes.pop("employment_status")
    if "employee_code" in changes:
        changes["employee_code"] = (changes["employee_code"] or "").strip() or None
        await _ensure_employee_code_free(db, company_id, changes["employee_code"], exclude=m.id)
    new_dept = changes.get("department_id", m.department_id)
    new_pos = changes.get("position_id", m.position_id)
    await _validate_org_refs(
        db,
        company_id,
        new_dept if new_dept != m.department_id else None,
        new_pos if new_pos != m.position_id else None,
    )
    start = changes.get("start_date", m.start_date)
    end = changes.get("end_date", m.end_date)
    if start and end and end < start:
        raise BusinessRuleError("Ngày kết thúc phải sau ngày bắt đầu", code="INVALID_DATE_RANGE")

    if (
        changes.get("employment_status") == "TERMINATED"
        and m.employment_status != "TERMINATED"
        and await db.scalar(select(CardProfile.id).where(CardProfile.membership_id == m.id))
    ):
        # Có danh thiếp ⇒ phải chọn cách xử lý QR/hồ sơ (POST .../offboard, spec 2.8).
        raise BusinessRuleError(
            "Nhân viên có danh thiếp: hãy dùng chức năng Nghỉ việc để chọn cách xử lý QR",
            code="OFFBOARD_REQUIRED",
        )
    old = audit.snapshot(m, MEMBER_AUDIT_FIELDS)
    for key, value in changes.items():
        setattr(m, key, value)
    old_d, new_d = audit.diff(old, audit.snapshot(m, MEMBER_AUDIT_FIELDS))
    if old_d.get("employment_status") == "TERMINATED":
        # X7: quay lại làm việc ⇒ dùng lại hồ sơ cũ, bỏ trang "đã nghỉ việc".
        # QR, trạng thái lưu trữ và quyền sửa do Super Admin mở lại thủ công.
        profile = await db.scalar(select(CardProfile).where(CardProfile.membership_id == m.id))
        if profile is not None and profile.public_mode != "NORMAL":
            profile.public_mode = "NORMAL"
            new_d["profile_public_mode"] = "NORMAL"
    if new_d:
        await audit.record(
            db,
            actor_id=admin.user_id,
            action="member.update",
            entity_type="membership",
            entity_id=m.id,
            company_id=company_id,
            old_data=old_d,
            new_data=new_d,
            meta=meta,
        )
        if _SYNC_FIELDS & new_d.keys():
            await sync_profiles(db, admin.user_id, membership_ids=[m.id])
    await db.commit()
    return await _load_out(db, m.id)


@router.patch("/{member_id}/role", response_model=MemberOut)
async def update_member_role(
    company_id: uuid.UUID,
    member_id: uuid.UUID,
    body: MemberRoleUpdate,
    admin: SuperAdmin,
    db: DB,
    meta: Meta,
) -> MemberOut:
    """Dự phòng cho vai trò mở rộng sau này (hiện chỉ có vai trò Nhân viên)."""
    m = await _get_member(db, company_id, member_id)
    if await db.get(Role, body.role_id) is None:
        raise BusinessRuleError("Vai trò không hợp lệ", code="INVALID_ROLE")
    if m.role_id != body.role_id:
        await audit.record(
            db,
            actor_id=admin.user_id,
            action="member.role",
            entity_type="membership",
            entity_id=m.id,
            company_id=company_id,
            old_data={"role_id": m.role_id},
            new_data={"role_id": body.role_id},
            meta=meta,
        )
        m.role_id = body.role_id
    await db.commit()
    return await _load_out(db, m.id)
