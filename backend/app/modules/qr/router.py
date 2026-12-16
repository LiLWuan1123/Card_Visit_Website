"""Quản lý QR: Super Admin đổi trạng thái; nhân viên xem và tải ảnh QR của mình."""

import re
import uuid
from datetime import UTC, datetime, timedelta
from zoneinfo import ZoneInfo

from fastapi import APIRouter, Depends, Query, Response
from sqlalchemy import Select, and_, func, or_, select
from sqlalchemy.dialects.postgresql import distinct_on
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import aliased

from app.api.deps import DB, CurrentAuth, CurrentCompany, Meta, SuperAdmin
from app.core.pagination import Page, PageParams, page_params, paginate
from app.modules.audit import service as audit
from app.modules.memberships.models import Membership
from app.modules.organization.models import Department
from app.modules.profiles.access import readable_profile
from app.modules.profiles.models import CardProfile, ProfileVersion
from app.modules.qr import service as qr_service
from app.modules.qr.models import QR_LIVE_STATUSES, QrCode, QrScan
from app.modules.qr.schemas import (
    ProfileQrOut,
    QrExpiry,
    QrListItem,
    QrOut,
    QrReason,
    QrReissue,
    QrRevoke,
    QrStatus,
    ScanDay,
    ScanItem,
    ScanStats,
)
from app.modules.system.settings import get_system_settings
from app.modules.users.models import User

router = APIRouter(tags=["qr"])

VN_TZ = ZoneInfo("Asia/Ho_Chi_Minh")
_QR_AUDIT_FIELDS = ("status", "expires_at", "status_reason")


def qr_out(qr: QrCode, base_url: str, now: datetime | None = None) -> QrOut:
    return QrOut(
        id=qr.id,
        token=qr.token,
        status=qr_service.effective_status(qr, now),
        stored_status=qr.status,
        public_url=qr_service.public_url(base_url, qr.token),
        activated_at=qr.activated_at,
        expires_at=qr.expires_at,
        suspended_at=qr.suspended_at,
        revoked_at=qr.revoked_at,
        status_reason=qr.status_reason,
        created_at=qr.created_at,
    )


async def _profile_qr(db: AsyncSession, auth, profile: CardProfile) -> ProfileQrOut:
    base = (await get_system_settings(db)).public_base_url
    qrs = await qr_service.profile_qrs(db, profile.id)
    now = qr_service.now_utc()
    current = qrs[0] if qrs else None
    return ProfileQrOut(
        profile_id=profile.id,
        current=qr_out(current, base, now) if current else None,
        history=[qr_out(q, base, now) for q in qrs[1:]] if auth.is_super_admin else [],
        can_manage=auth.is_super_admin,
    )


# ------------------------------------------------------------------ danh sách (Super Admin)


@router.get("/qr", response_model=Page[QrListItem])
async def list_qr(
    admin: SuperAdmin,
    company_ctx: CurrentCompany,
    db: DB,
    params: PageParams = Depends(page_params),
    status: QrStatus | None = Query(None),
    include_history: bool = Query(False, description="Hiện cả QR cũ đã thay thế"),
) -> Page[QrListItem]:
    """QR của công ty đang làm việc. Mặc định mỗi hồ sơ 1 dòng (QR mới nhất)."""
    now = qr_service.now_utc()
    company_id = company_ctx.company.id
    base_qr = select(QrCode).join(CardProfile, CardProfile.id == QrCode.profile_id)
    base_qr = base_qr.where(CardProfile.company_id == company_id)
    if not include_history:
        base_qr = base_qr.ext(distinct_on(QrCode.profile_id)).order_by(
            QrCode.profile_id, QrCode.created_at.desc(), QrCode.id.desc()
        )
    sub = base_qr.subquery()
    qr = aliased(QrCode, sub)
    ver = aliased(ProfileVersion)
    scan_stats = (
        select(
            QrScan.qr_code_id,
            func.count().label("cnt"),
            func.max(QrScan.scanned_at).label("last"),
        )
        .where(QrScan.company_id == company_id)
        .group_by(QrScan.qr_code_id)
        .subquery()
    )
    stmt: Select = (
        select(
            qr,
            CardProfile,
            User,
            Membership,
            Department.name,
            ver.data,
            func.coalesce(scan_stats.c.cnt, 0),
            scan_stats.c.last,
        )
        .join(CardProfile, CardProfile.id == qr.profile_id)
        .join(User, User.id == CardProfile.user_id)
        .join(Membership, Membership.id == CardProfile.membership_id)
        .outerjoin(Department, Department.id == Membership.department_id)
        .outerjoin(ver, ver.id == CardProfile.current_version_id)
        .outerjoin(scan_stats, scan_stats.c.qr_code_id == qr.id)
        .order_by(User.full_name, qr.created_at.desc(), qr.id)
    )
    if status:
        live = qr.status.in_(QR_LIVE_STATUSES)
        not_expired = or_(qr.expires_at.is_(None), qr.expires_at > now)
        if status == "EXPIRED":
            stmt = stmt.where(or_(qr.status == "EXPIRED", and_(live, qr.expires_at <= now)))
        elif status in QR_LIVE_STATUSES:
            stmt = stmt.where(qr.status == status, not_expired)
        else:
            stmt = stmt.where(qr.status == status)
    if search := params.search:
        stmt = stmt.where(
            or_(
                User.full_name.ilike(search),
                User.email.ilike(search),
                Membership.employee_code.ilike(search),
                qr.token.ilike(search),
            )
        )
    rows, total = await paginate(db, stmt, params)
    base = (await get_system_settings(db)).public_base_url
    items = []
    for q, p, u, m, dept_name, data, cnt, last in rows:
        personal = (data or {}).get("personal") or {}
        items.append(
            QrListItem(
                **qr_out(q, base, now).model_dump(),
                profile_id=p.id,
                company_id=p.company_id,
                full_name=personal.get("full_name") or u.full_name,
                user_email=u.email,
                employee_code=m.employee_code,
                department_name=dept_name,
                employment_status=m.employment_status,
                profile_status=p.status,
                public_mode=p.public_mode,
                scan_count=cnt,
                last_scanned_at=last,
            )
        )
    return Page(items=items, page=params.page, page_size=params.page_size, total=total)


# ------------------------------------------------------------------ QR của một hồ sơ


@router.get("/profiles/{profile_id}/qr", response_model=ProfileQrOut)
async def get_profile_qr(profile_id: uuid.UUID, auth: CurrentAuth, db: DB) -> ProfileQrOut:
    profile = await readable_profile(db, auth, profile_id)
    return await _profile_qr(db, auth, profile)


def _safe_filename(text: str) -> str:
    return re.sub(r"[^A-Za-z0-9_-]+", "-", text).strip("-")[:60] or "qr"


@router.get(
    "/profiles/{profile_id}/qr/image",
    response_class=Response,
    responses={200: {"content": {"image/png": {}, "image/svg+xml": {}}}},
)
async def get_qr_image(
    profile_id: uuid.UUID,
    auth: CurrentAuth,
    db: DB,
    format: str = Query("png", pattern="^(png|svg)$"),
    size: int = Query(512, ge=128, le=2048),
    download: bool = False,
) -> Response:
    profile = await readable_profile(db, auth, profile_id)
    qr = await qr_service.latest_qr(db, profile.id)
    if qr is None:
        raise qr_service.qr_not_found()
    base = (await get_system_settings(db)).public_base_url
    content, media_type = qr_service.render_qr(qr_service.public_url(base, qr.token), format, size)
    membership = await db.get(Membership, profile.membership_id)
    name = _safe_filename(f"qr-{membership.employee_code or qr.token[:8]}")
    disposition = "attachment" if download else "inline"
    return Response(
        content=content,
        media_type=media_type,
        headers={
            "Content-Disposition": f'{disposition}; filename="{name}.{format}"',
            "Cache-Control": "private, no-store",
        },
    )


# ------------------------------------------------------------------ đổi trạng thái (Super Admin)


async def _locked_qr(db: AsyncSession, admin, profile_id: uuid.UUID) -> tuple[CardProfile, QrCode]:
    profile = await readable_profile(db, admin, profile_id, for_update=True)
    qr = await qr_service.latest_qr(db, profile.id, for_update=True)
    if qr is None:
        raise qr_service.qr_not_found()
    return profile, qr


async def _finish(
    db: AsyncSession,
    admin,
    profile: CardProfile,
    qr: QrCode,
    action: str,
    old: dict,
    meta,
    extra: dict | None = None,
) -> ProfileQrOut:
    new = audit.snapshot(qr, _QR_AUDIT_FIELDS)
    await audit.record(
        db,
        actor_id=admin.user_id,
        action=action,
        entity_type="qr_code",
        entity_id=qr.id,
        company_id=profile.company_id,
        old_data=old,
        new_data={**new, "profile_id": profile.id, **(extra or {})},
        meta=meta,
    )
    await db.commit()
    return await _profile_qr(db, admin, profile)


@router.post("/profiles/{profile_id}/qr/activate", response_model=ProfileQrOut)
async def activate_qr(profile_id: uuid.UUID, admin: SuperAdmin, db: DB, meta: Meta):
    profile, qr = await _locked_qr(db, admin, profile_id)
    old = audit.snapshot(qr, _QR_AUDIT_FIELDS)
    qr_service.activate(qr)
    return await _finish(db, admin, profile, qr, "qr.activate", old, meta)


@router.post("/profiles/{profile_id}/qr/suspend", response_model=ProfileQrOut)
async def suspend_qr(profile_id: uuid.UUID, body: QrReason, admin: SuperAdmin, db: DB, meta: Meta):
    profile, qr = await _locked_qr(db, admin, profile_id)
    old = audit.snapshot(qr, _QR_AUDIT_FIELDS)
    qr_service.suspend(qr, body.reason)
    return await _finish(db, admin, profile, qr, "qr.suspend", old, meta)


@router.post("/profiles/{profile_id}/qr/revoke", response_model=ProfileQrOut)
async def revoke_qr(profile_id: uuid.UUID, body: QrRevoke, admin: SuperAdmin, db: DB, meta: Meta):
    profile, qr = await _locked_qr(db, admin, profile_id)
    old = audit.snapshot(qr, _QR_AUDIT_FIELDS)
    qr_service.revoke(qr, body.reason.strip())
    return await _finish(db, admin, profile, qr, "qr.revoke", old, meta)


@router.patch("/profiles/{profile_id}/qr/expiry", response_model=ProfileQrOut)
async def set_qr_expiry(
    profile_id: uuid.UUID, body: QrExpiry, admin: SuperAdmin, db: DB, meta: Meta
):
    profile, qr = await _locked_qr(db, admin, profile_id)
    old = audit.snapshot(qr, _QR_AUDIT_FIELDS)
    qr_service.set_expiry(qr, body.expires_at)
    return await _finish(db, admin, profile, qr, "qr.expiry", old, meta)


@router.post("/profiles/{profile_id}/qr/reissue", response_model=ProfileQrOut)
async def reissue_qr(profile_id: uuid.UUID, body: QrReissue, admin: SuperAdmin, db: DB, meta: Meta):
    profile = await readable_profile(db, admin, profile_id, for_update=True)
    previous = await qr_service.latest_qr(db, profile.id)
    qr = await qr_service.reissue(db, profile, activate_now=body.activate)
    return await _finish(
        db,
        admin,
        profile,
        qr,
        "qr.reissue",
        {"previous_qr_id": previous.id if previous else None},
        meta,
    )


# ------------------------------------------------------------------ lượt quét (Super Admin)


@router.get("/profiles/{profile_id}/qr/scans", response_model=ScanStats)
async def qr_scans(
    profile_id: uuid.UUID,
    admin: SuperAdmin,
    db: DB,
    params: PageParams = Depends(page_params),
) -> ScanStats:
    """Thống kê lượt quét của mọi QR (cũ và mới) thuộc hồ sơ, kèm IP còn trong hạn lưu."""
    profile = await readable_profile(db, admin, profile_id)
    qr_ids = select(QrCode.id).where(QrCode.profile_id == profile.id)
    scope = QrScan.qr_code_id.in_(qr_ids)
    now = datetime.now(UTC)
    today_vn = now.astimezone(VN_TZ).date()
    start_vn = today_vn - timedelta(days=29)
    start_utc = datetime.combine(start_vn, datetime.min.time(), VN_TZ).astimezone(UTC)

    total = await db.scalar(select(func.count()).where(scope)) or 0
    recent = scope & (QrScan.scanned_at >= start_utc)
    last_30 = await db.scalar(select(func.count()).where(recent)) or 0
    unique_ips = (
        await db.scalar(select(func.count(func.distinct(QrScan.ip_address))).where(recent)) or 0
    )
    by_outcome = {
        o: c
        for o, c in (
            await db.execute(
                select(QrScan.outcome, func.count()).where(scope).group_by(QrScan.outcome)
            )
        ).all()
    }
    day_col = func.date(func.timezone("Asia/Ho_Chi_Minh", QrScan.scanned_at))
    counts = {
        d: c
        for d, c in (
            await db.execute(select(day_col, func.count()).where(recent).group_by(day_col))
        ).all()
    }
    by_day = [
        ScanDay(
            date=start_vn + timedelta(days=i), count=counts.get(start_vn + timedelta(days=i), 0)
        )
        for i in range(30)
    ]

    stmt = (
        select(QrScan, QrCode.token)
        .join(QrCode, QrCode.id == QrScan.qr_code_id)
        .where(scope)
        .order_by(QrScan.scanned_at.desc(), QrScan.id.desc())
    )
    rows, items_total = await paginate(db, stmt, params)
    items = [
        ScanItem(
            id=s.id,
            scanned_at=s.scanned_at,
            ip_address=str(s.ip_address) if s.ip_address else None,
            user_agent=s.user_agent,
            referer=s.referer,
            outcome=s.outcome,
            token_tail=token[-6:],
        )
        for s, token in rows
    ]
    settings = await get_system_settings(db)
    return ScanStats(
        total=total,
        last_30_days=last_30,
        unique_ips_30_days=unique_ips,
        by_outcome=by_outcome,
        by_day=by_day,
        ip_retention_months=settings.qr_scan_ip_retention_months,
        items=items,
        page=params.page,
        page_size=params.page_size,
        items_total=items_total,
    )
