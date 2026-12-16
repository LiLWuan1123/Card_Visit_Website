"""In / xuất PDF: kiểm tra điều kiện, xuất từng người hoặc hàng loạt, lịch sử, tải file."""

import uuid

from fastapi import APIRouter, Depends, status
from fastapi.responses import FileResponse
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import DB, AuthContext, CurrentAuth, Meta, SuperAdmin
from app.core.config import get_settings
from app.core.errors import BusinessRuleError, NotFoundError, PermissionDeniedError
from app.core.logging import get_logger
from app.core.pagination import Page, PageParams, page_params, paginate
from app.db.session import SessionLocal
from app.modules.audit import service as audit
from app.modules.companies.models import Company
from app.modules.exports import service
from app.modules.exports.models import CardExport, CardExportItem
from app.modules.exports.schemas import (
    CheckResult,
    ExportCreate,
    ExportDetail,
    ExportFilter,
    ExportItemOut,
    ExportOut,
    PrintSettings,
)
from app.modules.profiles.access import readable_profile
from app.modules.profiles.models import ProfileVersion
from app.modules.profiles.router import can_download_pdf
from app.modules.templates.models import CardTemplate, CardTemplateVersion
from app.modules.users.models import User

router = APIRouter(tags=["exports"])
log = get_logger("app.exports")


def export_not_found() -> NotFoundError:
    return NotFoundError("Không tìm thấy lần xuất", code="EXPORT_NOT_FOUND")


async def _company(db: AsyncSession, company_id: uuid.UUID) -> Company:
    company = await db.get(Company, company_id)
    if company is None:
        raise NotFoundError("Không tìm thấy công ty", code="COMPANY_NOT_FOUND")
    return company


async def _template_label(db: AsyncSession, tv_id: uuid.UUID | None) -> str | None:
    if tv_id is None:
        return None
    v = await db.get(CardTemplateVersion, tv_id)
    if v is None:
        return None
    t = await db.get(CardTemplate, v.template_id)
    return f"{t.name} v{v.version_number}"


async def _out(db: AsyncSession, e: CardExport) -> ExportOut:
    company = await db.get(Company, e.company_id)
    creator = await db.get(User, e.created_by)
    return ExportOut(
        id=e.id,
        company_id=e.company_id,
        company_name=company.display_name or company.name,
        export_type=e.export_type,
        status=e.status,
        total_records=e.total_records,
        success_records=e.success_records,
        failed_records=e.failed_records,
        skipped_records=e.skipped_records,
        template_name=await _template_label(db, e.template_version_id),
        print_settings=e.print_settings or {},
        filters=e.filters or {},
        created_by=e.created_by,
        created_by_name=creator.full_name if creator else None,
        created_at=e.created_at,
        finished_at=e.finished_at,
        error_message=e.error_message,
        file_available=service.export_file(e) is not None,
    )


async def _detail(db: AsyncSession, export_id: uuid.UUID) -> ExportDetail:
    e = await db.scalar(
        select(CardExport)
        .where(CardExport.id == export_id)
        .execution_options(populate_existing=True)
    )
    if e is None:
        raise export_not_found()
    rows = (
        await db.execute(
            select(CardExportItem, ProfileVersion.version_number)
            .join(ProfileVersion, ProfileVersion.id == CardExportItem.profile_version_id)
            .where(CardExportItem.export_id == e.id)
            .order_by(CardExportItem.full_name, CardExportItem.id)
            .execution_options(populate_existing=True)
        )
    ).all()
    labels: dict = {}
    items = []
    for item, number in rows:
        if item.template_version_id not in labels:
            labels[item.template_version_id] = await _template_label(db, item.template_version_id)
        items.append(
            ExportItemOut(
                id=item.id,
                profile_id=item.profile_id,
                full_name=item.full_name,
                version_number=number,
                template_name=labels[item.template_version_id],
                status=item.status,
                error_code=item.error_code,
            )
        )
    return ExportDetail(**(await _out(db, e)).model_dump(), items=items)


async def _run_inline(export_id: uuid.UUID) -> None:
    async with SessionLocal() as session:
        await service.run_export(session, export_id)


@router.post("/exports/cards/check", response_model=CheckResult)
async def check(body: ExportFilter, admin: SuperAdmin, db: DB) -> CheckResult:
    """Danh sách đủ / không đủ điều kiện in (kèm lý do) theo bộ lọc."""
    company = await _company(db, body.company_id)
    evaluated = await service.evaluate(db, company, body)
    items = [e.item for e in evaluated]
    ok = sum(1 for i in items if i.eligible)
    return CheckResult(items=items, eligible_count=ok, ineligible_count=len(items) - ok)


@router.post("/exports/cards", response_model=ExportDetail, status_code=status.HTTP_201_CREATED)
async def create_export(body: ExportCreate, admin: SuperAdmin, db: DB, meta: Meta) -> ExportDetail:
    """Xuất PDF. 1 hồ sơ: render ngay. Nhiều hồ sơ: xếp hàng cho worker (trạng thái QUEUED)."""
    company = await _company(db, body.company_id)
    export = await service.create_export(
        db,
        company=company,
        actor_id=admin.user_id,
        profile_ids=body.profile_ids,
        template_version_id=body.template_version_id,
        print_settings=body.print_settings,
        filters=body.filters,
    )
    await audit.record(
        db,
        actor_id=admin.user_id,
        action="export.create",
        entity_type="card_export",
        entity_id=export.id,
        company_id=company.id,
        new_data={
            "export_type": export.export_type,
            "total": export.total_records,
            "skipped": export.skipped_records,
        },
        meta=meta,
    )
    await db.commit()
    export_id = export.id
    if export.export_type == "SINGLE" or get_settings().export_inline:
        await _run_inline(export_id)
    else:
        try:
            await service.enqueue(export_id)
        except Exception as exc:  # noqa: BLE001
            log.error("export_enqueue_failed", export_id=str(export_id), error=str(exc))
            export.status = "FAILED"
            export.error_message = "Không xếp hàng được (worker/Redis không sẵn sàng)"
            await db.commit()
    return await _detail(db, export_id)


@router.get("/exports", response_model=Page[ExportOut])
async def list_exports(
    admin: SuperAdmin,
    db: DB,
    params: PageParams = Depends(page_params),
    company_id: uuid.UUID | None = None,
) -> Page[ExportOut]:
    stmt = select(CardExport).order_by(CardExport.created_at.desc(), CardExport.id.desc())
    if company_id:
        stmt = stmt.where(CardExport.company_id == company_id)
    rows, total = await paginate(db, stmt, params)
    return Page(
        items=[await _out(db, e) for e in rows],
        page=params.page,
        page_size=params.page_size,
        total=total,
    )


@router.get("/exports/{export_id}", response_model=ExportDetail)
async def get_export(export_id: uuid.UUID, admin: SuperAdmin, db: DB) -> ExportDetail:
    return await _detail(db, export_id)


def _file_response(path, filename: str) -> FileResponse:
    return FileResponse(
        path,
        media_type="application/pdf",
        filename=filename,
        headers={"Cache-Control": "no-store"},
    )


async def _download(db: AsyncSession, e: CardExport) -> FileResponse:
    path = service.export_file(e)
    if e.status != "DONE" or path is None:
        raise BusinessRuleError("File PDF chưa sẵn sàng", code="EXPORT_FILE_NOT_READY")
    company = await db.get(Company, e.company_id)
    first = await db.scalar(
        select(CardExportItem.full_name).where(
            CardExportItem.export_id == e.id, CardExportItem.status == "OK"
        )
    )
    return _file_response(path, service.download_name(e, company, first))


@router.get(
    "/exports/{export_id}/download",
    response_class=FileResponse,
    responses={200: {"content": {"application/pdf": {}}}},
)
async def download(export_id: uuid.UUID, admin: SuperAdmin, db: DB) -> FileResponse:
    e = await db.get(CardExport, export_id)
    if e is None:
        raise export_not_found()
    return await _download(db, e)


@router.get(
    "/me/profiles/{profile_id}/pdf",
    response_class=FileResponse,
    responses={200: {"content": {"application/pdf": {}}}},
)
async def my_pdf(
    profile_id: uuid.UUID, auth: CurrentAuth, db: DB, meta: Meta, bleed_mm: float = 2
) -> FileResponse:
    """Nhân viên tải danh thiếp PDF của mình (khi vai trò được cấp quyền export.own)."""
    profile = await readable_profile(db, auth, profile_id)
    if not await can_download_pdf(db, auth, profile):
        raise PermissionDeniedError("Bạn chưa được cấp quyền tải PDF", code="EXPORT_OWN_FORBIDDEN")
    return await _export_one(db, auth, profile.company_id, profile.id, bleed_mm, meta)


async def _export_one(
    db: AsyncSession,
    auth: AuthContext,
    company_id: uuid.UUID,
    profile_id: uuid.UUID,
    bleed_mm: float,
    meta,
) -> FileResponse:
    company = await _company(db, company_id)
    settings = PrintSettings(bleed_mm=min(max(bleed_mm, 0), 5))
    export = await service.create_export(
        db,
        company=company,
        actor_id=auth.user_id,
        profile_ids=[profile_id],
        template_version_id=None,
        print_settings=settings,
        filters={"source": "self_service"},
    )
    await audit.record(
        db,
        actor_id=auth.user_id,
        action="export.own",
        entity_type="card_export",
        entity_id=export.id,
        company_id=company.id,
        new_data={"profile_id": profile_id},
        meta=meta,
    )
    await db.commit()
    export_id = export.id
    await _run_inline(export_id)
    e = await db.scalar(
        select(CardExport)
        .where(CardExport.id == export_id)
        .execution_options(populate_existing=True)
    )
    if e.status != "DONE":
        raise BusinessRuleError(
            "Không tạo được PDF, vui lòng thử lại",
            code="EXPORT_FAILED",
            details={"error": e.error_message},
        )
    return await _download(db, e)
