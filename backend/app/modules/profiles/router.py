"""Hồ sơ danh thiếp: tạo, sửa (mỗi lần lưu = phiên bản mới, hiển thị ngay), lịch sử phiên bản.

Không có phê duyệt. 2 vai trò: Super Admin (mọi hồ sơ) và Nhân viên (chỉ hồ sơ của mình).
"""

import uuid

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy import Select, or_, select
from sqlalchemy.dialects.postgresql import distinct_on
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import aliased

from app.api.deps import DB, AuthContext, CurrentAuth, CurrentCompany, Meta, SuperAdmin
from app.core.errors import (
    BusinessRuleError,
    ConflictError,
    NotFoundError,
    PermissionDeniedError,
)
from app.core.pagination import Page, PageParams, page_params, paginate
from app.modules.audit import service as audit
from app.modules.companies.models import Company
from app.modules.memberships.models import Membership
from app.modules.organization.models import Brand, Department, Position
from app.modules.profile_fields.service import build_profile_data, effective_fields
from app.modules.profiles.access import (
    active_membership,
    can_edit,
    ensure_can_edit,
    has_permission,
    readable_profile,
)
from app.modules.profiles.models import CardProfile, ProfileVersion
from app.modules.profiles.org_sync import business_snapshot, sync_profiles
from app.modules.profiles.schemas import (
    FieldChange,
    ProfileCreate,
    ProfileDetail,
    ProfileOption,
    ProfileSettingsUpdate,
    ProfileStatus,
    ProfileStatusUpdate,
    ProfileSummary,
    ProfileTemplateInfo,
    ProfileUpdate,
    QrBrief,
    RestoreRequest,
    TemplateChange,
    VersionCompare,
    VersionDetail,
    VersionSummary,
)
from app.modules.profiles.service import append_version, diff_data, issue_qr
from app.modules.qr.models import QrCode
from app.modules.qr.service import effective_status
from app.modules.templates import service as template_service
from app.modules.templates.models import CardTemplate, CardTemplateVersion
from app.modules.users.models import User

router = APIRouter(tags=["profiles"])

_SETTINGS_FIELDS = ("is_public", "employee_can_edit", "brand_id")

_dept = aliased(Department)
_pos = aliased(Position)
_ver = aliased(ProfileVersion)
# QR mới nhất của mỗi hồ sơ (mỗi hồ sơ có tối đa 1 QR còn hiệu lực).
_latest_qr = (
    select(QrCode)
    .ext(distinct_on(QrCode.profile_id))
    .order_by(QrCode.profile_id, QrCode.created_at.desc())
    .subquery()
)
_qr = aliased(QrCode, _latest_qr)


def _summary_query() -> Select:
    return (
        select(CardProfile, Company, User, Membership, _ver, _dept.name, _pos.name, _qr)
        .join(Company, Company.id == CardProfile.company_id)
        .join(User, User.id == CardProfile.user_id)
        .join(Membership, Membership.id == CardProfile.membership_id)
        .outerjoin(_ver, _ver.id == CardProfile.current_version_id)
        .outerjoin(_dept, _dept.id == Membership.department_id)
        .outerjoin(_pos, _pos.id == Membership.position_id)
        .outerjoin(_qr, _qr.profile_id == CardProfile.id)
    )


def _summary_fields(row) -> dict:
    p, company, user, m, version, dept_name, pos_name, qr = row
    personal = ((version.data if version else None) or {}).get("personal") or {}
    return {
        "id": p.id,
        "company_id": company.id,
        "company_name": company.display_name or company.name,
        "user_id": user.id,
        "user_email": user.email,
        "full_name": personal.get("full_name") or user.full_name,
        "department_name": dept_name,
        "position_name": pos_name,
        "employee_code": m.employee_code,
        "employment_status": m.employment_status,
        "status": p.status,
        "is_public": p.is_public,
        "employee_can_edit": p.employee_can_edit,
        "public_mode": p.public_mode,
        "version_number": version.version_number if version else None,
        "updated_at": p.updated_at,
        "qr": QrBrief(
            id=qr.id, token=qr.token, status=effective_status(qr), expires_at=qr.expires_at
        )
        if qr
        else None,
    }


async def _version_out(
    db: AsyncSession, profile: CardProfile, v: ProfileVersion, *, detail: bool
) -> VersionSummary | VersionDetail:
    creator = await db.get(User, v.created_by) if v.created_by else None
    restored = await db.get(ProfileVersion, v.restored_from_id) if v.restored_from_id else None
    base = {
        "id": v.id,
        "version_number": v.version_number,
        "source": v.source,
        "change_note": v.change_note,
        "created_at": v.created_at,
        "created_by": v.created_by,
        "created_by_name": creator.full_name if creator else None,
        "restored_from_id": v.restored_from_id,
        "restored_from_number": restored.version_number if restored else None,
        "is_current": v.id == profile.current_version_id,
    }
    if detail:
        return VersionDetail(**base, data=v.data, template_version_id=v.template_version_id)
    return VersionSummary(**base)


async def _detail(db: AsyncSession, auth: AuthContext, profile_id: uuid.UUID) -> ProfileDetail:
    stmt = (
        _summary_query()
        .where(CardProfile.id == profile_id)
        .execution_options(populate_existing=True)
    )
    row = (await db.execute(stmt)).one()
    profile, company, version = row[0], row[1], row[4]
    editable = await can_edit(db, auth, profile)
    return ProfileDetail(
        **_summary_fields(row),
        membership_id=profile.membership_id,
        brand_id=profile.brand_id,
        lock_version=profile.lock_version,
        created_at=profile.created_at,
        can_edit=editable,
        can_change_template=editable and await _can_use_templates(db, auth, profile),
        can_download_pdf=await can_download_pdf(db, auth, profile),
        template=await template_info(db, company, version),
        current_version=await _version_out(db, profile, version, detail=True) if version else None,
    )


async def template_info(
    db: AsyncSession, company: Company, version: ProfileVersion | None
) -> ProfileTemplateInfo | None:
    tv_id = version.template_version_id if version else None
    tv = await template_service.resolve_version(db, company, tv_id)
    if tv is None:
        return None
    t = await db.get(CardTemplate, tv.template_id)
    latest = (
        await db.get(CardTemplateVersion, t.current_version_id)
        if t.current_version_id and t.current_version_id != tv.id
        else None
    )
    return ProfileTemplateInfo(
        template_id=t.id,
        template_name=t.name,
        template_status=t.status,
        version_id=tv.id,
        version_number=tv.version_number,
        is_default=tv_id is None,
        latest_version_id=latest.id if latest else None,
        latest_version_number=latest.version_number if latest else None,
    )


async def _can_use_templates(db: AsyncSession, auth: AuthContext, profile: CardProfile) -> bool:
    if auth.is_super_admin:
        return True
    membership = await active_membership(db, auth.user_id, profile.company_id)
    return membership is not None and await has_permission(db, membership, "template.use")


async def can_download_pdf(db: AsyncSession, auth: AuthContext, profile: CardProfile) -> bool:
    """Super Admin: mọi hồ sơ. Nhân viên: hồ sơ của mình khi vai trò có quyền export.own."""
    if auth.is_super_admin:
        return True
    if profile.user_id != auth.user_id or profile.status == "ARCHIVED":
        return False
    membership = await active_membership(db, auth.user_id, profile.company_id)
    return membership is not None and await has_permission(db, membership, "export.own")


async def _pick_template(
    db: AsyncSession,
    auth: AuthContext,
    profile: CardProfile,
    template_version_id: uuid.UUID,
    current_tv: uuid.UUID | None,
) -> uuid.UUID:
    if template_version_id != current_tv and not await _can_use_templates(db, auth, profile):
        raise PermissionDeniedError(
            "Bạn không được đổi mẫu danh thiếp", code="TEMPLATE_USE_FORBIDDEN"
        )
    version = await template_service.ensure_selectable(
        db, profile.company_id, template_version_id, keep_id=current_tv
    )
    return version.id


async def _check_brand(db: AsyncSession, company_id: uuid.UUID, brand_id: uuid.UUID | None) -> None:
    if brand_id is None:
        return
    brand = await db.get(Brand, brand_id)
    if brand is None or brand.company_id != company_id or brand.status != "ACTIVE":
        raise BusinessRuleError("Thương hiệu không hợp lệ", code="INVALID_BRAND")


def _check_lock(profile: CardProfile, lock_version: int) -> None:
    if profile.lock_version != lock_version:
        raise ConflictError(
            "Hồ sơ vừa được người khác cập nhật, hãy tải lại bản mới nhất",
            code="PROFILE_VERSION_CONFLICT",
            details={"lock_version": profile.lock_version},
        )


# ------------------------------------------------------------------ của tôi


@router.get("/me/profiles", response_model=list[ProfileSummary])
async def my_profiles(auth: CurrentAuth, db: DB) -> list[ProfileSummary]:
    rows = (
        await db.execute(
            _summary_query()
            .where(CardProfile.user_id == auth.user_id)
            .order_by(Company.name, CardProfile.id)
        )
    ).all()
    return [ProfileSummary(**_summary_fields(r)) for r in rows]


@router.get("/me/profile-options", response_model=list[ProfileOption])
async def my_profile_options(auth: CurrentAuth, db: DB) -> list[ProfileOption]:
    rows = (
        await db.execute(
            select(Membership, Company)
            .join(Company, Company.id == Membership.company_id)
            .outerjoin(CardProfile, CardProfile.membership_id == Membership.id)
            .where(
                Membership.user_id == auth.user_id,
                Membership.employment_status != "TERMINATED",
                Company.status == "ACTIVE",
                CardProfile.id.is_(None),
            )
            .order_by(Company.name)
        )
    ).all()
    user = auth.user
    prefill = {"personal": {"full_name": user.full_name, "avatar_path": user.avatar_path}}
    out = []
    for m, company in rows:
        if auth.is_super_admin or await has_permission(db, m, "profile.own.create"):
            out.append(
                ProfileOption(
                    company_id=company.id,
                    company_name=company.display_name or company.name,
                    membership_id=m.id,
                    prefill=prefill,
                )
            )
    return out


# ------------------------------------------------------------------ quản trị


@router.get("/profiles", response_model=Page[ProfileSummary])
async def list_profiles(
    admin: SuperAdmin,
    company_ctx: CurrentCompany,
    db: DB,
    params: PageParams = Depends(page_params),
    department_id: uuid.UUID | None = None,
    position_id: uuid.UUID | None = None,
    status_filter: ProfileStatus | None = Query(None, alias="status"),
) -> Page[ProfileSummary]:
    """Hồ sơ của công ty đang làm việc (header X-Company-Id)."""
    stmt = (
        _summary_query()
        .where(CardProfile.company_id == company_ctx.company.id)
        .order_by(User.full_name, CardProfile.id)
    )
    if department_id:
        stmt = stmt.where(Membership.department_id == department_id)
    if position_id:
        stmt = stmt.where(Membership.position_id == position_id)
    if status_filter:
        stmt = stmt.where(CardProfile.status == status_filter)
    if search := params.search:
        stmt = stmt.where(
            or_(
                User.full_name.ilike(search),
                User.email.ilike(search),
                Membership.employee_code.ilike(search),
            )
        )
    rows, total = await paginate(db, stmt, params)
    return Page(
        items=[ProfileSummary(**_summary_fields(r)) for r in rows],
        page=params.page,
        page_size=params.page_size,
        total=total,
    )


# ------------------------------------------------------------------ tạo / xem / sửa


@router.post("/profiles", response_model=ProfileDetail, status_code=status.HTTP_201_CREATED)
async def create_profile(
    body: ProfileCreate, auth: CurrentAuth, db: DB, meta: Meta
) -> ProfileDetail:
    target_user_id = body.user_id or auth.user_id
    if target_user_id != auth.user_id and not auth.is_super_admin:
        raise PermissionDeniedError()

    company = await db.get(Company, body.company_id)
    if company is None:
        raise NotFoundError("Không tìm thấy công ty", code="COMPANY_NOT_FOUND")
    if auth.is_super_admin:
        membership = await db.scalar(
            select(Membership).where(
                Membership.user_id == target_user_id, Membership.company_id == company.id
            )
        )
        if membership is None or membership.employment_status == "TERMINATED":
            raise BusinessRuleError(
                "Nhân viên không làm việc ở công ty này", code="MEMBERSHIP_NOT_ACTIVE"
            )
    else:
        membership = await active_membership(db, auth.user_id, company.id)
        if membership is None:
            raise NotFoundError("Không tìm thấy công ty", code="COMPANY_NOT_FOUND")
        if not await has_permission(db, membership, "profile.own.create"):
            raise PermissionDeniedError()

    # Quyết định #1: tối đa 1 hồ sơ mỗi người mỗi công ty.
    if await db.scalar(select(CardProfile.id).where(CardProfile.membership_id == membership.id)):
        raise ConflictError("Đã có hồ sơ ở công ty này", code="PROFILE_ALREADY_EXISTS")
    await _check_brand(db, company.id, body.brand_id)

    profile = CardProfile(
        membership_id=membership.id,
        user_id=target_user_id,
        company_id=company.id,
        brand_id=body.brand_id,
        lock_version=0,
    )
    db.add(profile)
    try:
        await db.flush()
    except IntegrityError:
        await db.rollback()
        raise ConflictError("Đã có hồ sơ ở công ty này", code="PROFILE_ALREADY_EXISTS") from None

    if body.template_version_id is not None:
        template_version_id = await _pick_template(
            db, auth, profile, body.template_version_id, None
        )
    else:
        default = await template_service.default_template_version(db, company)
        template_version_id = default.id if default else None

    fields = await effective_fields(db, company.id)
    data = build_profile_data(
        fields,
        body.data.model_dump(),
        None,
        await business_snapshot(db, profile),
        is_admin=auth.is_super_admin,
    )
    version = await append_version(
        db,
        profile,
        data=data,
        source="CREATE",
        actor_id=auth.user_id,
        change_note=body.change_note,
        template_version_id=template_version_id,
    )
    qr = await issue_qr(db, profile)
    await audit.record(
        db,
        actor_id=auth.user_id,
        action="profile.create",
        entity_type="card_profile",
        entity_id=profile.id,
        company_id=company.id,
        new_data={
            "user_id": target_user_id,
            "version_number": version.version_number,
            "qr_id": qr.id,
        },
        meta=meta,
    )
    try:
        await db.commit()
    except IntegrityError:
        await db.rollback()
        raise ConflictError("Đã có hồ sơ ở công ty này", code="PROFILE_ALREADY_EXISTS") from None
    return await _detail(db, auth, profile.id)


@router.get("/profiles/{profile_id}", response_model=ProfileDetail)
async def get_profile(profile_id: uuid.UUID, auth: CurrentAuth, db: DB) -> ProfileDetail:
    await readable_profile(db, auth, profile_id)
    return await _detail(db, auth, profile_id)


async def _save_new_version(
    db: AsyncSession,
    auth: AuthContext,
    profile: CardProfile,
    submitted: dict,
    *,
    source: str,
    change_note: str | None,
    restored_from: ProfileVersion | None = None,
    brand_changed: bool = False,
    template_version_id: uuid.UUID | None = None,
) -> ProfileVersion:
    current = await db.get(ProfileVersion, profile.current_version_id)
    current_tv = current.template_version_id if current else None
    new_tv = template_version_id if template_version_id is not None else current_tv
    fields = await effective_fields(db, profile.company_id)
    data = build_profile_data(
        fields,
        submitted,
        current.data if current else None,
        await business_snapshot(db, profile),
        is_admin=auth.is_super_admin,
    )
    data_same = current is not None and data == current.data
    if data_same and not brand_changed and new_tv == current_tv:
        raise BusinessRuleError("Không có thay đổi nào", code="PROFILE_NO_CHANGES")
    if data_same and not brand_changed and source in ("EDIT", "ADMIN_EDIT"):
        # Chỉ đổi mẫu: QR giữ nguyên, ghi rõ nguồn thay đổi.
        source = "TEMPLATE_CHANGE"
    return await append_version(
        db,
        profile,
        data=data,
        source=source,
        actor_id=auth.user_id,
        change_note=change_note,
        template_version_id=new_tv,
        restored_from_id=restored_from.id if restored_from else None,
    )


@router.put("/profiles/{profile_id}", response_model=ProfileDetail)
async def update_profile(
    profile_id: uuid.UUID, body: ProfileUpdate, auth: CurrentAuth, db: DB, meta: Meta
) -> ProfileDetail:
    profile = await readable_profile(db, auth, profile_id, for_update=True)
    await ensure_can_edit(db, auth, profile)
    _check_lock(profile, body.lock_version)

    brand_changed = False
    if "brand_id" in body.model_fields_set and body.brand_id != profile.brand_id:
        await _check_brand(db, profile.company_id, body.brand_id)
        profile.brand_id = body.brand_id
        brand_changed = True

    template_version_id = None
    if body.template_version_id is not None:
        current = await db.get(ProfileVersion, profile.current_version_id)
        template_version_id = await _pick_template(
            db,
            auth,
            profile,
            body.template_version_id,
            current.template_version_id if current else None,
        )

    source = "EDIT" if profile.user_id == auth.user_id else "ADMIN_EDIT"
    version = await _save_new_version(
        db,
        auth,
        profile,
        body.data.model_dump(),
        source=source,
        change_note=body.change_note,
        brand_changed=brand_changed,
        template_version_id=template_version_id,
    )
    source = version.source
    await audit.record(
        db,
        actor_id=auth.user_id,
        action="profile.update",
        entity_type="card_profile",
        entity_id=profile.id,
        company_id=profile.company_id,
        new_data={"version_number": version.version_number, "source": source},
        meta=meta,
    )
    await db.commit()
    return await _detail(db, auth, profile.id)


@router.put("/profiles/{profile_id}/template", response_model=ProfileDetail)
async def change_template(
    profile_id: uuid.UUID, body: TemplateChange, auth: CurrentAuth, db: DB, meta: Meta
) -> ProfileDetail:
    """Đổi mẫu = phiên bản hồ sơ mới (TEMPLATE_CHANGE), cùng dữ liệu, QR giữ nguyên."""
    profile = await readable_profile(db, auth, profile_id, for_update=True)
    await ensure_can_edit(db, auth, profile)
    _check_lock(profile, body.lock_version)
    current = await db.get(ProfileVersion, profile.current_version_id)
    if current is None:
        raise BusinessRuleError("Hồ sơ chưa có phiên bản", code="PROFILE_NO_VERSION")
    if body.template_version_id == current.template_version_id:
        raise BusinessRuleError("Hồ sơ đang dùng mẫu này", code="PROFILE_NO_CHANGES")
    tv_id = await _pick_template(
        db, auth, profile, body.template_version_id, current.template_version_id
    )
    version = await append_version(
        db,
        profile,
        data=current.data,
        source="TEMPLATE_CHANGE",
        actor_id=auth.user_id,
        change_note=body.change_note,
        template_version_id=tv_id,
    )
    await audit.record(
        db,
        actor_id=auth.user_id,
        action="profile.template",
        entity_type="card_profile",
        entity_id=profile.id,
        company_id=profile.company_id,
        old_data={"template_version_id": current.template_version_id},
        new_data={"template_version_id": tv_id, "version_number": version.version_number},
        meta=meta,
    )
    await db.commit()
    return await _detail(db, auth, profile.id)


@router.patch("/profiles/{profile_id}/settings", response_model=ProfileDetail)
async def update_settings(
    profile_id: uuid.UUID, body: ProfileSettingsUpdate, admin: SuperAdmin, db: DB, meta: Meta
) -> ProfileDetail:
    profile = await readable_profile(db, admin, profile_id, for_update=True)
    old = audit.snapshot(profile, _SETTINGS_FIELDS)
    for key in body.model_fields_set:
        value = getattr(body, key)
        if key in ("is_public", "employee_can_edit") and value is None:
            continue
        if key == "brand_id":
            await _check_brand(db, profile.company_id, value)
        setattr(profile, key, value)
    old_d, new_d = audit.diff(old, audit.snapshot(profile, _SETTINGS_FIELDS))
    if new_d:
        if "brand_id" in new_d:
            # Tên thương hiệu nằm trong nhóm business ⇒ tạo phiên bản ORG_SYNC.
            await sync_profiles(db, admin.user_id, membership_ids=[profile.membership_id])
        await audit.record(
            db,
            actor_id=admin.user_id,
            action="profile.settings",
            entity_type="card_profile",
            entity_id=profile.id,
            company_id=profile.company_id,
            old_data=old_d,
            new_data=new_d,
            meta=meta,
        )
    await db.commit()
    return await _detail(db, admin, profile.id)


@router.patch("/profiles/{profile_id}/status", response_model=ProfileDetail)
async def update_status(
    profile_id: uuid.UUID, body: ProfileStatusUpdate, admin: SuperAdmin, db: DB, meta: Meta
) -> ProfileDetail:
    profile = await readable_profile(db, admin, profile_id, for_update=True)
    if profile.status != body.status:
        old_status = profile.status
        profile.status = body.status
        await audit.record(
            db,
            actor_id=admin.user_id,
            action="profile.status",
            entity_type="card_profile",
            entity_id=profile.id,
            company_id=profile.company_id,
            old_data={"status": old_status},
            new_data={"status": body.status, "reason": body.reason},
            meta=meta,
        )
    await db.commit()
    return await _detail(db, admin, profile.id)


# ------------------------------------------------------------------ phiên bản


async def _get_version(
    db: AsyncSession, profile: CardProfile, version_id: uuid.UUID
) -> ProfileVersion:
    v = await db.get(ProfileVersion, version_id)
    if v is None or v.profile_id != profile.id:
        raise NotFoundError("Không tìm thấy phiên bản", code="VERSION_NOT_FOUND")
    return v


@router.get("/profiles/{profile_id}/versions", response_model=Page[VersionSummary])
async def list_versions(
    profile_id: uuid.UUID,
    auth: CurrentAuth,
    db: DB,
    params: PageParams = Depends(page_params),
) -> Page[VersionSummary]:
    profile = await readable_profile(db, auth, profile_id)
    stmt = (
        select(ProfileVersion)
        .where(ProfileVersion.profile_id == profile.id)
        .order_by(ProfileVersion.version_number.desc())
    )
    rows, total = await paginate(db, stmt, params)
    return Page(
        items=[await _version_out(db, profile, v, detail=False) for v in rows],
        page=params.page,
        page_size=params.page_size,
        total=total,
    )


@router.get("/profiles/{profile_id}/versions/compare", response_model=VersionCompare)
async def compare_versions(
    profile_id: uuid.UUID,
    auth: CurrentAuth,
    db: DB,
    from_id: uuid.UUID = Query(alias="from"),
    to_id: uuid.UUID = Query(alias="to"),
) -> VersionCompare:
    profile = await readable_profile(db, auth, profile_id)
    a = await _get_version(db, profile, from_id)
    b = await _get_version(db, profile, to_id)
    return VersionCompare(
        from_version=await _version_out(db, profile, a, detail=False),
        to_version=await _version_out(db, profile, b, detail=False),
        changes=[FieldChange(**c) for c in diff_data(a.data, b.data)],
    )


@router.get("/profiles/{profile_id}/versions/{version_id}", response_model=VersionDetail)
async def get_version(
    profile_id: uuid.UUID, version_id: uuid.UUID, auth: CurrentAuth, db: DB
) -> VersionDetail:
    profile = await readable_profile(db, auth, profile_id)
    v = await _get_version(db, profile, version_id)
    return await _version_out(db, profile, v, detail=True)


@router.post("/profiles/{profile_id}/versions/{version_id}/restore", response_model=ProfileDetail)
async def restore_version(
    profile_id: uuid.UUID,
    version_id: uuid.UUID,
    body: RestoreRequest,
    auth: CurrentAuth,
    db: DB,
    meta: Meta,
) -> ProfileDetail:
    """Khôi phục = tạo phiên bản mới từ nội dung bản cũ (nhóm business vẫn lấy từ tổ chức)."""
    profile = await readable_profile(db, auth, profile_id, for_update=True)
    await ensure_can_edit(db, auth, profile)
    _check_lock(profile, body.lock_version)
    old = await _get_version(db, profile, version_id)
    if old.id == profile.current_version_id:
        raise BusinessRuleError("Đây là phiên bản hiện tại", code="VERSION_IS_CURRENT")
    submitted = {k: old.data.get(k) or {} for k in ("personal", "contact", "extra", "visibility")}
    version = await _save_new_version(
        db,
        auth,
        profile,
        submitted,
        source="RESTORE",
        change_note=body.change_note or f"Khôi phục từ phiên bản {old.version_number}",
        restored_from=old,
    )
    await audit.record(
        db,
        actor_id=auth.user_id,
        action="profile.restore",
        entity_type="card_profile",
        entity_id=profile.id,
        company_id=profile.company_id,
        new_data={
            "version_number": version.version_number,
            "restored_from": old.version_number,
        },
        meta=meta,
    )
    await db.commit()
    return await _detail(db, auth, profile.id)
