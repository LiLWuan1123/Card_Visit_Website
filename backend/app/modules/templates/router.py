"""Thư viện mẫu danh thiếp (Super Admin), mẫu công ty được dùng, xem trước 2 mặt."""

import uuid
from datetime import UTC, datetime

from fastapi import APIRouter, Query, status
from sqlalchemy import delete, func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import DB, AuthContext, CurrentAuth, Meta, SuperAdmin
from app.core.errors import BusinessRuleError, ConflictError, NotFoundError, PermissionDeniedError
from app.modules.audit import service as audit
from app.modules.companies.models import Company
from app.modules.memberships.models import Membership
from app.modules.profiles.access import (
    active_membership,
    has_permission,
    readable_company,
    readable_profile,
)
from app.modules.profiles.models import CardProfile, ProfileVersion
from app.modules.profiles.org_sync import business_snapshot_for
from app.modules.profiles.service import append_version
from app.modules.qr import service as qr_service
from app.modules.system.settings import get_system_settings
from app.modules.templates import service
from app.modules.templates.models import CardTemplate, CardTemplateVersion, CompanyTemplateGrant
from app.modules.templates.schemas import (
    AvailableTemplate,
    DefaultTemplateUpdate,
    GrantsUpdate,
    PreviewItem,
    PreviewRequest,
    PreviewResponse,
    PublishRequest,
    TemplateConfig,
    TemplateCreate,
    TemplateDetail,
    TemplateOut,
    TemplateStatus,
    TemplateUpdate,
    VersionBrief,
    VersionCreate,
    VersionOut,
    VersionUpdate,
    config_of,
)
from app.modules.users.models import User
from app.rendering.card import PrintSpec, render_document

router = APIRouter(tags=["templates"])

_AUDIT_FIELDS = ("name", "description", "available_to_all", "sort_order", "status")


def template_not_found() -> NotFoundError:
    return NotFoundError("Không tìm thấy mẫu danh thiếp", code="TEMPLATE_NOT_FOUND")


async def _get_template(db: AsyncSession, template_id: uuid.UUID, *, lock=False) -> CardTemplate:
    stmt = select(CardTemplate).where(CardTemplate.id == template_id)
    if lock:
        stmt = stmt.with_for_update()
    t = await db.scalar(stmt)
    if t is None:
        raise template_not_found()
    return t


async def _get_version(
    db: AsyncSession, template: CardTemplate, version_id: uuid.UUID
) -> CardTemplateVersion:
    v = await db.get(CardTemplateVersion, version_id)
    if v is None or v.template_id != template.id:
        raise NotFoundError("Không tìm thấy version mẫu", code="TEMPLATE_VERSION_NOT_FOUND")
    return v


def _brief(v: CardTemplateVersion | None) -> VersionBrief | None:
    if v is None:
        return None
    return VersionBrief(id=v.id, version_number=v.version_number, published_at=v.published_at)


async def _profile_counts(db: AsyncSession, *, by: str) -> dict[uuid.UUID, int]:
    """Số hồ sơ (phiên bản hiện tại) đang dùng mỗi mẫu / mỗi version mẫu."""
    key = CardTemplateVersion.template_id if by == "template" else CardTemplateVersion.id
    rows = await db.execute(
        select(key, func.count(CardProfile.id))
        .join(ProfileVersion, ProfileVersion.id == CardProfile.current_version_id)
        .join(CardTemplateVersion, CardTemplateVersion.id == ProfileVersion.template_version_id)
        .group_by(key)
    )
    return {k: n for k, n in rows.all()}


async def _template_out(
    db: AsyncSession, t: CardTemplate, counts: dict[uuid.UUID, int] | None = None
) -> TemplateOut:
    company = await db.get(Company, t.company_id) if t.company_id else None
    current = (
        await db.get(CardTemplateVersion, t.current_version_id) if t.current_version_id else None
    )
    draft = await db.scalar(
        select(CardTemplateVersion).where(
            CardTemplateVersion.template_id == t.id, CardTemplateVersion.published_at.is_(None)
        )
    )
    grants = (
        await db.scalars(
            select(CompanyTemplateGrant.company_id).where(CompanyTemplateGrant.template_id == t.id)
        )
    ).all()
    if counts is None:
        counts = await _profile_counts(db, by="template")
    return TemplateOut(
        id=t.id,
        scope=t.scope,
        company_id=t.company_id,
        company_name=(company.display_name or company.name) if company else None,
        code=t.code,
        name=t.name,
        description=t.description,
        status=t.status,
        available_to_all=t.available_to_all,
        sort_order=t.sort_order,
        current_version=_brief(current),
        draft_version=_brief(draft),
        granted_company_ids=list(grants),
        profile_count=counts.get(t.id, 0),
        created_at=t.created_at,
        updated_at=t.updated_at,
    )


async def _detail(db: AsyncSession, template_id: uuid.UUID) -> TemplateDetail:
    t = await db.scalar(
        select(CardTemplate)
        .where(CardTemplate.id == template_id)
        .execution_options(populate_existing=True)
    )
    base = await _template_out(db, t)
    versions = (
        await db.scalars(
            select(CardTemplateVersion)
            .where(CardTemplateVersion.template_id == t.id)
            .order_by(CardTemplateVersion.version_number.desc())
        )
    ).all()
    counts = await _profile_counts(db, by="version")
    out = []
    for v in versions:
        creator = await db.get(User, v.created_by) if v.created_by else None
        out.append(
            VersionOut(
                id=v.id,
                template_id=t.id,
                version_number=v.version_number,
                published_at=v.published_at,
                config=config_of(v),
                change_note=v.change_note,
                created_at=v.created_at,
                created_by_name=creator.full_name if creator else None,
                is_current=v.id == t.current_version_id,
                profile_count=counts.get(v.id, 0),
            )
        )
    return TemplateDetail(**base.model_dump(), versions=out)


def _sample_data() -> dict:
    return {k: dict(v) if isinstance(v, dict) else v for k, v in service.SAMPLE_DATA.items()}


def _item(
    version_id: uuid.UUID | None, pair: tuple[str, str], spec: PrintSpec, warnings: list[str]
) -> PreviewItem:
    front, back = pair
    return PreviewItem(
        template_version_id=version_id,
        front_html=render_document([front], spec, title="Mặt trước"),
        back_html=render_document([back], spec, title="Mặt sau"),
        warnings=warnings,
    )


def _store_config(v: CardTemplateVersion, config: TemplateConfig) -> None:
    v.front_config = config.front.model_dump()
    v.back_config = config.back.model_dump()
    v.qr_config = config.qr.model_dump()


# ------------------------------------------------------------------ thư viện mẫu (Super Admin)


@router.get("/templates", response_model=list[TemplateOut])
async def list_templates(
    admin: SuperAdmin,
    db: DB,
    company_id: uuid.UUID | None = None,
    scope: str | None = Query(None, pattern="^(SYSTEM|COMPANY)$"),
    status_filter: TemplateStatus | None = Query(None, alias="status"),
) -> list[TemplateOut]:
    """Mọi mẫu. `company_id`: mẫu riêng của công ty đó + mẫu chung."""
    stmt = select(CardTemplate).order_by(
        (CardTemplate.scope == "COMPANY"), CardTemplate.sort_order, CardTemplate.name
    )
    if company_id:
        stmt = stmt.where(
            (CardTemplate.scope == "SYSTEM") | (CardTemplate.company_id == company_id)
        )
    if scope:
        stmt = stmt.where(CardTemplate.scope == scope)
    if status_filter:
        stmt = stmt.where(CardTemplate.status == status_filter)
    counts = await _profile_counts(db, by="template")
    return [await _template_out(db, t, counts) for t in (await db.scalars(stmt)).all()]


@router.post("/templates", response_model=TemplateDetail, status_code=status.HTTP_201_CREATED)
async def create_template(
    body: TemplateCreate, admin: SuperAdmin, db: DB, meta: Meta
) -> TemplateDetail:
    if body.company_id and await db.get(Company, body.company_id) is None:
        raise NotFoundError("Không tìm thấy công ty", code="COMPANY_NOT_FOUND")
    config = TemplateConfig()
    if body.base_template_id:
        base = await _get_template(db, body.base_template_id)
        base_v = (
            await db.get(CardTemplateVersion, base.current_version_id)
            if base.current_version_id
            else await db.scalar(
                select(CardTemplateVersion)
                .where(CardTemplateVersion.template_id == base.id)
                .order_by(CardTemplateVersion.version_number.desc())
                .limit(1)
            )
        )
        if base_v is not None:
            config = config_of(base_v)
    template = CardTemplate(
        scope=body.scope,
        company_id=body.company_id,
        code=body.code,
        name=body.name,
        description=body.description,
        available_to_all=body.available_to_all if body.scope == "SYSTEM" else False,
        status="DRAFT",
        created_by=admin.user_id,
    )
    db.add(template)
    try:
        await db.flush()
    except IntegrityError:
        await db.rollback()
        raise ConflictError("Mã mẫu đã tồn tại", code="TEMPLATE_CODE_EXISTS") from None
    version = CardTemplateVersion(
        template_id=template.id, version_number=1, created_by=admin.user_id
    )
    _store_config(version, config)
    db.add(version)
    await audit.record(
        db,
        actor_id=admin.user_id,
        action="template.create",
        entity_type="card_template",
        entity_id=template.id,
        company_id=template.company_id,
        new_data={"code": template.code, "scope": template.scope, "name": template.name},
        meta=meta,
    )
    await db.commit()
    return await _detail(db, template.id)


@router.get("/templates/{template_id}", response_model=TemplateDetail)
async def get_template(template_id: uuid.UUID, admin: SuperAdmin, db: DB) -> TemplateDetail:
    await _get_template(db, template_id)
    return await _detail(db, template_id)


@router.patch("/templates/{template_id}", response_model=TemplateDetail)
async def update_template(
    template_id: uuid.UUID, body: TemplateUpdate, admin: SuperAdmin, db: DB, meta: Meta
) -> TemplateDetail:
    t = await _get_template(db, template_id, lock=True)
    old = audit.snapshot(t, _AUDIT_FIELDS)
    for key in body.model_fields_set:
        value = getattr(body, key)
        if value is None and key != "description":
            continue
        if key == "status" and value == "ACTIVE" and t.current_version_id is None:
            raise BusinessRuleError(
                "Hãy phát hành một version trước khi đưa mẫu vào sử dụng",
                code="TEMPLATE_NOT_PUBLISHED",
            )
        if key == "available_to_all" and t.scope != "SYSTEM":
            continue
        setattr(t, key, value)
    old_d, new_d = audit.diff(old, audit.snapshot(t, _AUDIT_FIELDS))
    if new_d:
        await audit.record(
            db,
            actor_id=admin.user_id,
            action="template.update",
            entity_type="card_template",
            entity_id=t.id,
            company_id=t.company_id,
            old_data=old_d,
            new_data=new_d,
            meta=meta,
        )
    await db.commit()
    return await _detail(db, t.id)


@router.post(
    "/templates/{template_id}/versions",
    response_model=TemplateDetail,
    status_code=status.HTTP_201_CREATED,
)
async def create_version(
    template_id: uuid.UUID, body: VersionCreate, admin: SuperAdmin, db: DB
) -> TemplateDetail:
    """Tạo bản nháp mới từ version hiện tại (hoặc version chỉ định). Mỗi mẫu tối đa 1 nháp."""
    t = await _get_template(db, template_id, lock=True)
    if await db.scalar(
        select(CardTemplateVersion.id).where(
            CardTemplateVersion.template_id == t.id, CardTemplateVersion.published_at.is_(None)
        )
    ):
        raise ConflictError("Mẫu đang có bản nháp chưa phát hành", code="TEMPLATE_DRAFT_EXISTS")
    src_id = body.from_version_id or t.current_version_id
    src = await _get_version(db, t, src_id) if src_id else None
    number = (
        await db.scalar(
            select(func.max(CardTemplateVersion.version_number)).where(
                CardTemplateVersion.template_id == t.id
            )
        )
        or 0
    ) + 1
    v = CardTemplateVersion(template_id=t.id, version_number=number, created_by=admin.user_id)
    _store_config(v, config_of(src) if src else TemplateConfig())
    db.add(v)
    await db.commit()
    return await _detail(db, t.id)


@router.put("/templates/{template_id}/versions/{version_id}", response_model=TemplateDetail)
async def update_version(
    template_id: uuid.UUID, version_id: uuid.UUID, body: VersionUpdate, admin: SuperAdmin, db: DB
) -> TemplateDetail:
    t = await _get_template(db, template_id)
    v = await _get_version(db, t, version_id)
    if v.published_at is not None:
        raise BusinessRuleError(
            "Version đã phát hành không sửa được: hãy tạo version mới",
            code="TEMPLATE_VERSION_PUBLISHED",
        )
    _store_config(v, body.config)
    v.change_note = body.change_note
    await db.commit()
    return await _detail(db, t.id)


@router.delete("/templates/{template_id}/versions/{version_id}", response_model=TemplateDetail)
async def discard_version(
    template_id: uuid.UUID, version_id: uuid.UUID, admin: SuperAdmin, db: DB
) -> TemplateDetail:
    t = await _get_template(db, template_id)
    v = await _get_version(db, t, version_id)
    if v.published_at is not None:
        raise BusinessRuleError("Chỉ xóa được bản nháp", code="TEMPLATE_VERSION_PUBLISHED")
    if t.current_version_id is None:
        raise BusinessRuleError(
            "Mẫu chưa có version phát hành: không xóa bản nháp duy nhất",
            code="TEMPLATE_ONLY_DRAFT",
        )
    await db.execute(delete(CardTemplateVersion).where(CardTemplateVersion.id == v.id))
    await db.commit()
    return await _detail(db, t.id)


@router.post(
    "/templates/{template_id}/versions/{version_id}/publish", response_model=TemplateDetail
)
async def publish_version(
    template_id: uuid.UUID,
    version_id: uuid.UUID,
    body: PublishRequest,
    admin: SuperAdmin,
    db: DB,
    meta: Meta,
) -> TemplateDetail:
    """Phát hành bản nháp: từ đó bất biến và là version mới nhất của mẫu."""
    t = await _get_template(db, template_id, lock=True)
    v = await _get_version(db, t, version_id)
    if v.published_at is not None:
        raise BusinessRuleError("Version đã được phát hành", code="TEMPLATE_VERSION_PUBLISHED")
    config_of(v)  # cấu hình phải hợp lệ
    v.published_at = datetime.now(UTC)
    old_current = t.current_version_id
    t.current_version_id = v.id
    if t.status == "DRAFT":
        t.status = "ACTIVE"
    await db.flush()

    moved = 0
    if body.apply_to_profiles and old_current is not None:
        old_versions = select(CardTemplateVersion.id).where(
            CardTemplateVersion.template_id == t.id, CardTemplateVersion.id != v.id
        )
        profiles = (
            await db.scalars(
                select(CardProfile)
                .join(ProfileVersion, ProfileVersion.id == CardProfile.current_version_id)
                .where(
                    ProfileVersion.template_version_id.in_(old_versions),
                    CardProfile.status != "ARCHIVED",
                )
                .with_for_update(of=CardProfile)
            )
        ).all()
        for profile in profiles:
            current = await db.get(ProfileVersion, profile.current_version_id)
            await append_version(
                db,
                profile,
                data=current.data,
                source="TEMPLATE_CHANGE",
                actor_id=admin.user_id,
                change_note=f"Cập nhật mẫu {t.name} lên version {v.version_number}",
                template_version_id=v.id,
            )
            moved += 1
    await audit.record(
        db,
        actor_id=admin.user_id,
        action="template.publish",
        entity_type="card_template",
        entity_id=t.id,
        company_id=t.company_id,
        new_data={"version_number": v.version_number, "profiles_moved": moved},
        meta=meta,
    )
    await db.commit()
    return await _detail(db, t.id)


@router.put("/templates/{template_id}/grants", response_model=TemplateDetail)
async def set_grants(
    template_id: uuid.UUID, body: GrantsUpdate, admin: SuperAdmin, db: DB, meta: Meta
) -> TemplateDetail:
    """Cấp quyền dùng mẫu chung cho các công ty (khi mẫu không dành cho mọi công ty)."""
    t = await _get_template(db, template_id, lock=True)
    if t.scope != "SYSTEM":
        raise BusinessRuleError("Chỉ cấp quyền cho mẫu chung", code="TEMPLATE_NOT_SYSTEM")
    ids = list(dict.fromkeys(body.company_ids))
    if ids:
        found = set((await db.scalars(select(Company.id).where(Company.id.in_(ids)))).all())
        if len(found) != len(ids):
            raise NotFoundError("Không tìm thấy công ty", code="COMPANY_NOT_FOUND")
    await db.execute(delete(CompanyTemplateGrant).where(CompanyTemplateGrant.template_id == t.id))
    db.add_all([CompanyTemplateGrant(company_id=cid, template_id=t.id) for cid in ids])
    await audit.record(
        db,
        actor_id=admin.user_id,
        action="template.grants",
        entity_type="card_template",
        entity_id=t.id,
        new_data={"company_ids": ids},
        meta=meta,
    )
    await db.commit()
    return await _detail(db, t.id)


# ------------------------------------------------------------------ mẫu của công ty


async def _company_for_templates(db: AsyncSession, auth: AuthContext, company_id: uuid.UUID):
    company = await readable_company(db, auth, company_id)
    if not auth.is_super_admin:
        membership = await active_membership(db, auth.user_id, company_id)
        if membership is None or not await has_permission(db, membership, "template.use"):
            raise PermissionDeniedError()
    return company


@router.get("/companies/{company_id}/templates", response_model=list[AvailableTemplate])
async def company_templates(
    company_id: uuid.UUID, auth: CurrentAuth, db: DB
) -> list[AvailableTemplate]:
    """Mẫu công ty được dùng (mẫu riêng + mẫu chung được cấp), version mới nhất."""
    company = await _company_for_templates(db, auth, company_id)
    default = await service.default_template_version(db, company)
    return [
        AvailableTemplate(
            template_id=t.id,
            code=t.code,
            name=t.name,
            description=t.description,
            scope=t.scope,
            version_id=v.id,
            version_number=v.version_number,
            is_default=default is not None and v.id == default.id,
        )
        for t, v in await service.available_templates(db, company.id)
    ]


@router.put("/companies/{company_id}/default-template", response_model=list[AvailableTemplate])
async def set_default_template(
    company_id: uuid.UUID, body: DefaultTemplateUpdate, admin: SuperAdmin, db: DB, meta: Meta
) -> list[AvailableTemplate]:
    company = await db.get(Company, company_id)
    if company is None:
        raise NotFoundError("Không tìm thấy công ty", code="COMPANY_NOT_FOUND")
    if body.template_id is not None and not await service.is_available(
        db, company.id, body.template_id
    ):
        raise service.template_unavailable()
    old = company.default_template_id
    company.default_template_id = body.template_id
    await audit.record(
        db,
        actor_id=admin.user_id,
        action="company.default_template",
        entity_type="company",
        entity_id=company.id,
        company_id=company.id,
        old_data={"default_template_id": old},
        new_data={"default_template_id": body.template_id},
        meta=meta,
    )
    await db.commit()
    return await company_templates(company_id, admin, db)


# ------------------------------------------------------------------ xem trước


@router.post("/templates/preview", response_model=PreviewResponse)
async def preview(body: PreviewRequest, auth: CurrentAuth, db: DB) -> PreviewResponse:
    """HTML 2 mặt cho xem trước (cùng bộ render với PDF).

    Đổi mẫu không đổi QR: hồ sơ đã có QR thì xem trước dùng đúng QR đó.
    """
    if body.config is not None and not auth.is_super_admin:
        raise PermissionDeniedError()
    spec = PrintSpec(bleed_mm=body.bleed_mm, guides=body.guides)
    base_url = (await get_system_settings(db)).public_base_url
    warnings: list[str] = []

    company: Company | None = None
    profile: CardProfile | None = None
    if body.profile_id:
        profile = await readable_profile(db, auth, body.profile_id)
        company = await db.get(Company, profile.company_id)
    elif body.company_id:
        company = await _company_for_templates(db, auth, body.company_id)
    elif not auth.is_super_admin:
        raise BusinessRuleError("Thiếu công ty", code="COMPANY_CONTEXT_REQUIRED")

    # ---- dữ liệu
    qr_url: str | None
    brand_id = body.brand_id
    if profile is not None:
        current = (
            await db.get(ProfileVersion, profile.current_version_id)
            if profile.current_version_id
            else None
        )
        data = dict(current.data) if current else {}
        if body.brand_id is None:
            brand_id = profile.brand_id
        membership = await db.get(Membership, profile.membership_id)
        qr = await qr_service.latest_qr(db, profile.id)
        qr_url = qr_service.public_url(base_url, qr.token) if qr else None
        if qr is None or qr_service.effective_status(qr) != "ACTIVE":
            warnings.append("QR_NOT_ACTIVE")
    elif company is not None:
        target = body.user_id or auth.user_id
        if target != auth.user_id and not auth.is_super_admin:
            raise PermissionDeniedError()
        membership = await db.scalar(
            select(Membership).where(
                Membership.user_id == target, Membership.company_id == company.id
            )
        )
        if membership is None:
            # Super Admin xem trước mẫu với công ty thật nhưng không phải nhân viên ở đó.
            data = _sample_data()
            data["business"].update(
                company_name=company.display_name or company.name,
                office_address=company.address,
            )
        else:
            data = {}
        qr_url = qr_service.public_url(base_url, "xem-truoc")
        warnings.append("QR_SAMPLE")
    else:
        membership = None
        data = _sample_data()
        qr_url = qr_service.public_url(base_url, "xem-truoc")
        warnings.append("QR_SAMPLE")

    if body.data is not None:
        submitted = body.data.model_dump()
        for group in ("personal", "contact", "extra", "visibility"):
            data[group] = submitted.get(group) or {}
    if company is not None and membership is not None:
        data["business"] = await business_snapshot_for(db, membership, company, brand_id)

    card = await service.card_data(
        db, company=company, data=data, brand_id=brand_id, qr_url=qr_url, inline=False
    )
    fallback = None if company else service.SAMPLE_DATA["business"]["company_name"]

    # ---- mẫu
    items: list[PreviewItem] = []
    if body.config is not None:
        pair = service.render_pair(card, body.config, spec, fallback_company=fallback)
        return PreviewResponse(items=[_item(None, pair, spec, warnings)])

    version_ids = list(body.template_version_ids)
    if not version_ids:
        current_tv = None
        if profile is not None and profile.current_version_id:
            current_tv = (
                await db.get(ProfileVersion, profile.current_version_id)
            ).template_version_id
        resolved = await service.resolve_version(db, company, current_tv) if company else None
        version_ids = [resolved.id] if resolved else []
    for vid in version_ids:
        v = await db.get(CardTemplateVersion, vid)
        if v is None:
            raise service.template_unavailable()
        if not auth.is_super_admin:
            t = await db.get(CardTemplate, v.template_id)
            keep = None
            if profile is not None and profile.current_version_id:
                keep = (
                    await db.get(ProfileVersion, profile.current_version_id)
                ).template_version_id
            if v.id != keep and not await service.is_available(db, company.id, t.id):
                raise service.template_unavailable()
        pair = service.render_pair(card, config_of(v), spec, fallback_company=fallback)
        items.append(_item(v.id, pair, spec, warnings))
    if not items:
        # Chưa có mẫu nào dùng được: vẫn xem trước bằng cấu hình mặc định.
        pair = service.render_pair(card, TemplateConfig(), spec, fallback_company=fallback)
        items.append(_item(None, pair, spec, [*warnings, "NO_TEMPLATE"]))
    return PreviewResponse(items=items)
