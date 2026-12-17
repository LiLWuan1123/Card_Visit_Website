"""In / xuất PDF danh thiếp: kiểm tra điều kiện, xếp hàng, render, lưu lịch sử.

Một hồ sơ đủ điều kiện in khi: hồ sơ ACTIVE, đang công khai, chưa ở chế độ "đã nghỉ việc",
nhân viên chưa nghỉ, công ty đang hoạt động, có phiên bản, QR đang ACTIVE (QR in ra phải
quét được) và xác định được mẫu. Lô in không cần thành công toàn bộ: dòng không đủ điều
kiện bị bỏ qua (SKIPPED), dòng lỗi khi render ghi FAILED, phần còn lại vẫn xuất.
"""

import re
import unicodedata
import uuid
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path

from sqlalchemy import or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import aliased

from app.core.config import get_settings
from app.core.errors import BusinessRuleError
from app.core.logging import get_logger
from app.modules.companies.models import Company
from app.modules.exports.models import CardExport, CardExportItem
from app.modules.exports.schemas import CheckItem, ExportFilter, PrintSettings
from app.modules.memberships.models import Membership
from app.modules.organization.models import Department, Position
from app.modules.profile_fields.service import effective_fields
from app.modules.profiles.models import CardProfile, ProfileVersion
from app.modules.qr import service as qr_service
from app.modules.system.settings import get_system_settings
from app.modules.templates import service as template_service
from app.modules.templates.models import CardTemplate, CardTemplateVersion
from app.modules.templates.schemas import config_of
from app.modules.users.models import User
from app.rendering.card import PrintSpec, render_document
from app.rendering.pdf import PdfRenderError, html_to_pdf, merge_pdfs

log = get_logger("app.exports")

# Thứ tự ưu tiên khi chỉ ghi một mã lỗi cho dòng bị bỏ qua.
REASONS = (
    "NO_PROFILE",
    "EMPLOYEE_TERMINATED",
    "COMPANY_INACTIVE",
    "PROFILE_ARCHIVED",
    "PROFILE_LOCKED",
    "LEFT_COMPANY",
    "PROFILE_NOT_PUBLIC",
    "NO_VERSION",
    "QR_MISSING",
    "QR_NOT_ACTIVE",
    "TEMPLATE_UNAVAILABLE",
)


@dataclass
class Evaluated:
    item: CheckItem
    version_id: uuid.UUID | None


async def _override_version(
    db: AsyncSession, company: Company, template_version_id: uuid.UUID | None
) -> CardTemplateVersion | None:
    """Mẫu áp cho cả lô: phải là version đã phát hành của mẫu công ty được dùng."""
    if template_version_id is None:
        return None
    v = await db.get(CardTemplateVersion, template_version_id)
    if v is None or v.published_at is None:
        raise template_service.template_unavailable()
    if not await template_service.is_available(db, company.id, v.template_id):
        raise template_service.template_unavailable()
    return v


async def evaluate(db: AsyncSession, company: Company, flt: ExportFilter) -> list[Evaluated]:
    override = await _override_version(db, company, flt.template_version_id)
    default = await template_service.default_template_version(db, company)
    dept, pos, ver = aliased(Department), aliased(Position), aliased(ProfileVersion)
    stmt = (
        select(Membership, User, CardProfile, ver, dept.name, pos.name)
        .join(User, User.id == Membership.user_id)
        .outerjoin(CardProfile, CardProfile.membership_id == Membership.id)
        .outerjoin(ver, ver.id == CardProfile.current_version_id)
        .outerjoin(dept, dept.id == Membership.department_id)
        .outerjoin(pos, pos.id == Membership.position_id)
        .where(Membership.company_id == company.id)
        .order_by(User.full_name, Membership.id)
    )
    if flt.profile_ids is not None:
        stmt = stmt.where(CardProfile.id.in_(flt.profile_ids))
    else:
        # Nhân viên đã nghỉ mà chưa từng có hồ sơ thì không cần liệt kê.
        stmt = stmt.where(
            or_(CardProfile.id.is_not(None), Membership.employment_status != "TERMINATED")
        )
        if flt.department_ids:
            stmt = stmt.where(Membership.department_id.in_(flt.department_ids))
        if flt.position_ids:
            stmt = stmt.where(Membership.position_id.in_(flt.position_ids))
        if flt.q and flt.q.strip():
            q = flt.q.strip().replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
            like = f"%{q}%"
            stmt = stmt.where(
                or_(
                    User.full_name.ilike(like),
                    User.email.ilike(like),
                    Membership.employee_code.ilike(like),
                )
            )
    rows = (await db.execute(stmt.limit(get_settings().export_max_profiles))).all()

    template_cache: dict[uuid.UUID, tuple[CardTemplateVersion, CardTemplate]] = {}

    async def tpl(vid: uuid.UUID | None):
        if vid is None:
            return None
        if vid not in template_cache:
            v = await db.get(CardTemplateVersion, vid)
            if v is None:
                return None
            template_cache[vid] = (v, await db.get(CardTemplate, v.template_id))
        return template_cache[vid]

    out: list[Evaluated] = []
    for m, user, profile, version, dept_name, pos_name in rows:
        reasons: list[str] = []
        qr_status = None
        chosen = None
        if profile is None:
            reasons.append("NO_PROFILE")
        if m.employment_status == "TERMINATED":
            reasons.append("EMPLOYEE_TERMINATED")
        if company.status != "ACTIVE":
            reasons.append("COMPANY_INACTIVE")
        if profile is not None:
            if profile.status == "ARCHIVED":
                reasons.append("PROFILE_ARCHIVED")
            elif profile.status == "LOCKED":
                reasons.append("PROFILE_LOCKED")
            if profile.public_mode == "LEFT_COMPANY":
                reasons.append("LEFT_COMPANY")
            if not profile.is_public:
                reasons.append("PROFILE_NOT_PUBLIC")
            if version is None:
                reasons.append("NO_VERSION")
            qr = await qr_service.latest_qr(db, profile.id)
            if qr is None:
                reasons.append("QR_MISSING")
            else:
                qr_status = qr_service.effective_status(qr)
                if qr_status != "ACTIVE":
                    reasons.append("QR_NOT_ACTIVE")
            if override is not None:
                chosen = override.id
            elif version is not None and version.template_version_id:
                chosen = version.template_version_id
            elif default is not None:
                chosen = default.id
            if chosen is None:
                reasons.append("TEMPLATE_UNAVAILABLE")
        pair = await tpl(chosen)
        personal = ((version.data if version else None) or {}).get("personal") or {}
        out.append(
            Evaluated(
                item=CheckItem(
                    membership_id=m.id,
                    profile_id=profile.id if profile else None,
                    user_id=user.id,
                    full_name=personal.get("full_name") or user.full_name,
                    email=user.email,
                    employee_code=m.employee_code,
                    department_name=dept_name,
                    position_name=pos_name,
                    profile_status=profile.status if profile else None,
                    qr_status=qr_status,
                    template_version_id=chosen,
                    template_name=f"{pair[1].name} v{pair[0].version_number}" if pair else None,
                    eligible=not reasons,
                    reasons=sorted(reasons, key=REASONS.index),
                ),
                version_id=version.id if version else None,
            )
        )
    return out


async def create_export(
    db: AsyncSession,
    *,
    company: Company,
    actor_id: uuid.UUID,
    profile_ids: list[uuid.UUID],
    template_version_id: uuid.UUID | None,
    print_settings: PrintSettings,
    filters: dict,
) -> CardExport:
    """Tạo bản ghi xuất + từng dòng, cố định phiên bản hồ sơ và version mẫu (X12)."""
    ids = list(dict.fromkeys(profile_ids))
    evaluated = await evaluate(
        db,
        company,
        ExportFilter(
            company_id=company.id, profile_ids=ids, template_version_id=template_version_id
        ),
    )
    found = {e.item.profile_id for e in evaluated}
    if any(pid not in found for pid in ids):
        raise BusinessRuleError(
            "Có hồ sơ không thuộc công ty đã chọn", code="EXPORT_PROFILE_NOT_IN_COMPANY"
        )
    if not any(e.item.eligible for e in evaluated):
        raise BusinessRuleError(
            "Không có hồ sơ nào đủ điều kiện in",
            code="EXPORT_NOTHING_ELIGIBLE",
            details={"reasons": {str(e.item.profile_id): e.item.reasons for e in evaluated}},
        )
    export = CardExport(
        company_id=company.id,
        export_type="SINGLE" if len(ids) == 1 else "BATCH",
        filters=filters,
        print_settings=print_settings.model_dump(),
        template_version_id=template_version_id,
        status="QUEUED",
        created_by=actor_id,
    )
    db.add(export)
    await db.flush()
    skipped = 0
    for e in evaluated:
        if e.version_id is None:
            # Không có phiên bản để cố định ⇒ không tạo dòng (đã báo khi kiểm tra).
            skipped += 1
            continue
        status = None if e.item.eligible else "SKIPPED"
        skipped += status == "SKIPPED"
        db.add(
            CardExportItem(
                export_id=export.id,
                profile_id=e.item.profile_id,
                profile_version_id=e.version_id,
                template_version_id=e.item.template_version_id,
                full_name=e.item.full_name,
                status=status,
                error_code=e.item.reasons[0] if e.item.reasons else None,
            )
        )
    export.total_records = len(evaluated)
    export.skipped_records = skipped
    await db.flush()
    return export


# ---------------------------------------------------------------- render


def _slug(text: str) -> str:
    s = unicodedata.normalize("NFKD", text.replace("đ", "d").replace("Đ", "D"))
    s = s.encode("ascii", "ignore").decode()
    return re.sub(r"[^A-Za-z0-9]+", "-", s).strip("-").lower() or "danh-thiep"


def download_name(export: CardExport, company: Company, first_name: str | None) -> str:
    stamp = (export.created_at or datetime.now(UTC)).strftime("%Y%m%d-%H%M")
    if export.export_type == "SINGLE" and first_name:
        return f"danh-thiep-{_slug(first_name)}-{stamp}.pdf"
    return f"danh-thiep-{_slug(company.code)}-{stamp}.pdf"


def export_file(export: CardExport) -> Path | None:
    if not export.file_path:
        return None
    root = Path(get_settings().private_root).resolve()
    target = (root / export.file_path).resolve()
    if root not in target.parents or not target.is_file():
        return None
    return target


async def _render_item(db: AsyncSession, company: Company, item: CardExportItem, spec, base_url):
    version = await db.get(ProfileVersion, item.profile_version_id)
    profile = await db.get(CardProfile, item.profile_id)
    tv = (
        await db.get(CardTemplateVersion, item.template_version_id)
        if item.template_version_id
        else None
    )
    if tv is None:
        raise LookupError("TEMPLATE_UNAVAILABLE")
    qr = await qr_service.latest_qr(db, profile.id)
    if qr is None:
        raise LookupError("QR_MISSING")
    card = await template_service.card_data(
        db,
        company=company,
        data=version.data,
        brand_id=profile.brand_id,
        qr_url=qr_service.public_url(base_url, qr.token),
        inline=True,
        fields=await effective_fields(db, company.id),
    )
    return template_service.render_pair(card, config_of(tv), spec)


async def run_export(db: AsyncSession, export_id: uuid.UUID) -> CardExport:
    """Render các dòng đang chờ thành một PDF (mỗi người 2 trang: trước, sau)."""
    settings = get_settings()
    export = await db.scalar(select(CardExport).where(CardExport.id == export_id).with_for_update())
    if export is None or export.status not in ("QUEUED", "RUNNING"):
        return export
    export.status = "RUNNING"
    await db.commit()

    company = await db.get(Company, export.company_id)
    ps = PrintSettings(**(export.print_settings or {}))
    spec = PrintSpec(bleed_mm=ps.bleed_mm, crop_marks=ps.crop_marks)
    base_url = (await get_system_settings(db)).public_base_url
    items = (
        await db.scalars(
            select(CardExportItem)
            .where(CardExportItem.export_id == export.id, CardExportItem.status.is_(None))
            .order_by(CardExportItem.full_name, CardExportItem.id)
        )
    ).all()

    rendered: list[tuple[CardExportItem, str, str]] = []
    for item in items:
        try:
            front, back = await _render_item(db, company, item, spec, base_url)
            rendered.append((item, front, back))
        except LookupError as exc:
            item.status, item.error_code = "FAILED", str(exc)[:50]
        except Exception:  # noqa: BLE001 - một dòng lỗi không làm hỏng cả lô
            log.exception("export_item_render_failed", item_id=str(item.id))
            item.status, item.error_code = "FAILED", "RENDER_ERROR"

    parts: list[bytes] = []
    chunk = max(1, settings.export_chunk_size)
    for start in range(0, len(rendered), chunk):
        group = rendered[start : start + chunk]
        doc = render_document([html for _, front, back in group for html in (front, back)], spec)
        try:
            parts.extend(await html_to_pdf([doc], spec))
            for item, _, _ in group:
                item.status, item.error_code = "OK", None
        except PdfRenderError as exc:
            log.error("export_chunk_failed", export_id=str(export.id), error=str(exc))
            export.error_message = str(exc)[:500]
            for item, _, _ in group:
                item.status, item.error_code = "FAILED", "PDF_ERROR"

    export.success_records = sum(1 for i in items if i.status == "OK")
    export.failed_records = sum(1 for i in items if i.status == "FAILED")
    if parts:
        now = datetime.now(UTC)
        rel = Path("exports") / f"{now:%Y}" / f"{now:%m}" / f"{export.id}.pdf"
        target = Path(settings.private_root) / rel
        try:
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(parts[0] if len(parts) == 1 else merge_pdfs(parts))
        except OSError as exc:
            # Thường do thư mục PRIVATE_ROOT không ghi được (quyền volume Docker).
            log.error(
                "export_write_failed", export_id=str(export.id), path=str(target), error=str(exc)
            )
            export.status = "FAILED"
            export.error_message = f"Không lưu được file PDF: {exc}"[:500]
            for item in items:
                if item.status == "OK":
                    item.status, item.error_code = "FAILED", "WRITE_ERROR"
            export.success_records = 0
            export.failed_records = len(items)
        else:
            export.file_path = rel.as_posix()
            export.status = "DONE"
    else:
        export.status = "FAILED"
        export.error_message = export.error_message or "Không render được hồ sơ nào"
    export.finished_at = datetime.now(UTC)
    await db.commit()
    log.info(
        "export_done",
        export_id=str(export.id),
        status=export.status,
        ok=export.success_records,
        failed=export.failed_records,
    )
    return export


async def enqueue(export_id: uuid.UUID) -> None:
    from arq import create_pool
    from arq.connections import RedisSettings

    pool = await create_pool(RedisSettings.from_dsn(get_settings().redis_url))
    try:
        await pool.enqueue_job("render_export", str(export_id), _job_id=f"export:{export_id}")
    finally:
        await pool.aclose()
