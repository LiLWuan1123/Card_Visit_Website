"""Cấu hình trường động: định nghĩa toàn hệ thống + thiết lập mỗi công ty."""

import uuid

from fastapi import APIRouter, status
from sqlalchemy import select

from app.api.deps import DB, CurrentAuth, Meta, SuperAdmin
from app.core.errors import BusinessRuleError, ConflictError, NotFoundError
from app.modules.audit import service as audit
from app.modules.companies.router import get_company_or_404
from app.modules.organization.models import Brand
from app.modules.profile_fields.models import CompanyFieldSetting, FieldDefinition
from app.modules.profile_fields.schemas import (
    BrandOption,
    EffectiveFieldOut,
    FieldDefinitionCreate,
    FieldDefinitionOut,
    FieldDefinitionUpdate,
    FieldSettingsUpdate,
    ProfileFieldsConfig,
)
from app.modules.profile_fields.service import (
    LOCKED_REQUIRED,
    effective_fields,
)
from app.modules.profiles.access import readable_company

router = APIRouter(tags=["profile-fields"])

_DEF_FIELDS = (
    "field_key",
    "group_code",
    "field_type",
    "label_i18n",
    "validation_rules",
    "sort_order",
)
_SETTING_FIELDS = (
    "is_enabled",
    "is_required",
    "visible_on_card",
    "visible_on_public_page",
    "employee_can_edit",
    "display_order",
    "default_value",
)


@router.get("/field-definitions", response_model=list[FieldDefinitionOut])
async def list_definitions(admin: SuperAdmin, db: DB) -> list[FieldDefinition]:
    stmt = select(FieldDefinition).order_by(FieldDefinition.sort_order, FieldDefinition.field_key)
    return list((await db.scalars(stmt)).all())


def _check_rules(field_type: str, rules: dict) -> None:
    if field_type == "SELECT" and not rules.get("options"):
        raise BusinessRuleError(
            "Trường lựa chọn cần danh sách options", code="FIELD_OPTIONS_REQUIRED"
        )


@router.post(
    "/field-definitions", response_model=FieldDefinitionOut, status_code=status.HTTP_201_CREATED
)
async def create_definition(
    body: FieldDefinitionCreate, admin: SuperAdmin, db: DB, meta: Meta
) -> FieldDefinition:
    rules = body.validation_rules.model_dump(exclude_none=True)
    _check_rules(body.field_type, rules)
    if await db.scalar(
        select(FieldDefinition.id).where(FieldDefinition.field_key == body.field_key)
    ):
        raise ConflictError("Mã trường đã tồn tại", code="FIELD_KEY_EXISTS")
    item = FieldDefinition(
        field_key=body.field_key,
        group_code=body.group_code,
        field_type=body.field_type,
        source="PROFILE",
        label_i18n=body.label_i18n.model_dump(exclude_none=True),
        validation_rules=rules,
        is_system=False,
        sort_order=body.sort_order,
    )
    db.add(item)
    await db.flush()
    await audit.record(
        db,
        actor_id=admin.user_id,
        action="field_definition.create",
        entity_type="field_definition",
        entity_id=item.id,
        new_data=audit.snapshot(item, _DEF_FIELDS),
        meta=meta,
    )
    await db.commit()
    return item


@router.patch("/field-definitions/{field_id}", response_model=FieldDefinitionOut)
async def update_definition(
    field_id: uuid.UUID, body: FieldDefinitionUpdate, admin: SuperAdmin, db: DB, meta: Meta
) -> FieldDefinition:
    item = await db.get(FieldDefinition, field_id)
    if item is None:
        raise NotFoundError("Không tìm thấy trường", code="FIELD_NOT_FOUND")
    old = audit.snapshot(item, _DEF_FIELDS)
    if body.label_i18n is not None:
        item.label_i18n = body.label_i18n.model_dump(exclude_none=True)
    if body.validation_rules is not None:
        rules = body.validation_rules.model_dump(exclude_none=True)
        _check_rules(item.field_type, rules)
        item.validation_rules = rules
    if body.sort_order is not None:
        item.sort_order = body.sort_order
    old_d, new_d = audit.diff(old, audit.snapshot(item, _DEF_FIELDS))
    if new_d:
        await audit.record(
            db,
            actor_id=admin.user_id,
            action="field_definition.update",
            entity_type="field_definition",
            entity_id=item.id,
            old_data=old_d,
            new_data=new_d,
            meta=meta,
        )
    await db.commit()
    await db.refresh(item)
    return item


async def _config(db: DB, company_id: uuid.UUID, company_name: str) -> ProfileFieldsConfig:
    fields = await effective_fields(db, company_id)
    brands = (
        await db.scalars(
            select(Brand)
            .where(Brand.company_id == company_id, Brand.status == "ACTIVE")
            .order_by(Brand.name)
        )
    ).all()
    return ProfileFieldsConfig(
        company_id=company_id,
        company_name=company_name,
        fields=[
            EffectiveFieldOut.model_validate({**f.__dict__, "is_input": f.is_input}) for f in fields
        ],
        brands=[BrandOption(id=b.id, name=b.name) for b in brands],
    )


@router.get("/companies/{company_id}/profile-fields", response_model=ProfileFieldsConfig)
async def get_company_fields(
    company_id: uuid.UUID, auth: CurrentAuth, db: DB
) -> ProfileFieldsConfig:
    company = await readable_company(db, auth, company_id)
    return await _config(db, company.id, company.display_name or company.name)


@router.put("/companies/{company_id}/profile-fields", response_model=ProfileFieldsConfig)
async def put_company_fields(
    company_id: uuid.UUID, body: FieldSettingsUpdate, admin: SuperAdmin, db: DB, meta: Meta
) -> ProfileFieldsConfig:
    company = await get_company_or_404(db, company_id)
    defs = {d.id: d for d in (await db.scalars(select(FieldDefinition))).all()}
    existing = {
        s.field_id: s
        for s in (
            await db.scalars(
                select(CompanyFieldSetting).where(CompanyFieldSetting.company_id == company_id)
            )
        ).all()
    }
    changes: dict[str, dict] = {}
    seen: set[uuid.UUID] = set()
    for item in body.items:
        d = defs.get(item.field_id)
        if d is None:
            raise BusinessRuleError("Trường không tồn tại", code="FIELD_NOT_FOUND")
        if item.field_id in seen:
            raise BusinessRuleError("Trường bị lặp", code="FIELD_DUPLICATED")
        seen.add(item.field_id)
        values = item.model_dump(exclude={"field_id"})
        if d.field_key in LOCKED_REQUIRED and (not item.is_enabled or not item.is_required):
            raise BusinessRuleError(
                "Trường họ tên luôn bật và bắt buộc",
                code="FIELD_ALWAYS_REQUIRED",
                details={"field_key": d.field_key},
            )
        if item.is_required and not item.is_enabled:
            values["is_required"] = False
        setting = existing.get(item.field_id)
        if setting is None:
            setting = CompanyFieldSetting(company_id=company_id, field_id=item.field_id)
            db.add(setting)
            old = {}
        else:
            old = audit.snapshot(setting, _SETTING_FIELDS)
        for k, v in values.items():
            setattr(setting, k, v)
        old_d, new_d = audit.diff(old, audit.snapshot(setting, _SETTING_FIELDS))
        if new_d:
            changes[d.field_key] = {"old": old_d, "new": new_d}
    if changes:
        await audit.record(
            db,
            actor_id=admin.user_id,
            action="profile_fields.update",
            entity_type="company",
            entity_id=company_id,
            company_id=company_id,
            new_data=changes,
            meta=meta,
        )
    await db.commit()
    return await _config(db, company.id, company.display_name or company.name)
