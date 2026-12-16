"""/reports/overview: báo cáo tổng hợp cho Super Admin (toàn hệ thống hoặc một công ty).

Gồm: hồ sơ theo trạng thái, QR theo trạng thái thực tế, lượt quét theo ngày (giờ Việt Nam)
và theo kết quả, hồ sơ được quét nhiều nhất, mức dùng mẫu, số lần xuất PDF, bảng theo công ty.
"""

import uuid
from datetime import UTC, date, datetime, timedelta
from zoneinfo import ZoneInfo

from fastapi import APIRouter, Query
from pydantic import BaseModel
from sqlalchemy import and_, case, func, select
from sqlalchemy.dialects.postgresql import distinct_on
from sqlalchemy.orm import aliased

from app.api.deps import DB, SuperAdmin
from app.core.errors import NotFoundError
from app.modules.companies.models import Company
from app.modules.exports.models import CardExport
from app.modules.memberships.models import Membership
from app.modules.profiles.models import CardProfile, ProfileVersion
from app.modules.qr.models import QR_LIVE_STATUSES, QrCode, QrScan
from app.modules.templates.models import CardTemplate, CardTemplateVersion
from app.modules.users.models import User

router = APIRouter(prefix="/reports", tags=["reports"])

VN_TZ = ZoneInfo("Asia/Ho_Chi_Minh")


class ScanDayRow(BaseModel):
    date: date
    shown: int
    blocked: int
    left_notice: int


class TopProfile(BaseModel):
    profile_id: uuid.UUID
    full_name: str
    company_name: str
    scans: int


class TemplateUsage(BaseModel):
    template_id: uuid.UUID | None
    name: str
    profiles: int


class CompanyRow(BaseModel):
    company_id: uuid.UUID
    name: str
    status: str
    members_active: int
    profiles: int
    qr_active: int
    scans: int
    cards_printed: int


class ExportStats(BaseModel):
    exports: int
    cards_printed: int
    failed: int


class ReportOverview(BaseModel):
    company_id: uuid.UUID | None
    days: int
    start_date: date
    end_date: date
    profiles_total: int
    profiles_by_status: dict[str, int]
    qr_by_status: dict[str, int]
    scans_total: int
    scans_unique_ips: int
    scans_by_outcome: dict[str, int]
    scans_by_day: list[ScanDayRow]
    top_profiles: list[TopProfile]
    template_usage: list[TemplateUsage]
    exports: ExportStats
    companies: list[CompanyRow]


def _effective_qr_status():
    """Trạng thái QR thực tế trong SQL: còn hiệu lực nhưng quá expires_at ⇒ EXPIRED (X10)."""
    return case(
        (
            and_(
                QrCode.status.in_(QR_LIVE_STATUSES),
                QrCode.expires_at.is_not(None),
                QrCode.expires_at <= func.now(),
            ),
            "EXPIRED",
        ),
        else_=QrCode.status,
    )


@router.get("/overview", response_model=ReportOverview)
async def overview(
    admin: SuperAdmin,
    db: DB,
    company_id: uuid.UUID | None = None,
    days: int = Query(30, ge=7, le=365),
) -> ReportOverview:
    if company_id and await db.get(Company, company_id) is None:
        raise NotFoundError("Không tìm thấy công ty", code="COMPANY_NOT_FOUND")
    today = datetime.now(UTC).astimezone(VN_TZ).date()
    start = today - timedelta(days=days - 1)
    start_utc = datetime.combine(start, datetime.min.time(), VN_TZ).astimezone(UTC)

    def by_company(stmt, col):
        return stmt.where(col == company_id) if company_id else stmt

    # ---- hồ sơ
    profiles_by_status = {
        s: n
        for s, n in (
            await db.execute(
                by_company(
                    select(CardProfile.status, func.count()).group_by(CardProfile.status),
                    CardProfile.company_id,
                )
            )
        ).all()
    }

    # ---- QR mới nhất của mỗi hồ sơ, theo trạng thái thực tế
    latest = (
        select(QrCode.id)
        .ext(distinct_on(QrCode.profile_id))
        .order_by(QrCode.profile_id, QrCode.created_at.desc())
    )
    qr_state = _effective_qr_status().label("qr_state")
    qr_stmt = (
        select(qr_state, func.count())
        .join(CardProfile, CardProfile.id == QrCode.profile_id)
        .where(QrCode.id.in_(latest))
        .group_by(qr_state)
    )
    qr_by_status = {
        s: n for s, n in (await db.execute(by_company(qr_stmt, CardProfile.company_id))).all()
    }

    # ---- lượt quét
    scan_scope = QrScan.scanned_at >= start_utc
    if company_id:
        scan_scope = scan_scope & (QrScan.company_id == company_id)
    scans_total = await db.scalar(select(func.count()).where(scan_scope)) or 0
    unique_ips = (
        await db.scalar(select(func.count(func.distinct(QrScan.ip_address))).where(scan_scope)) or 0
    )
    by_outcome = {
        o: n
        for o, n in (
            await db.execute(
                select(QrScan.outcome, func.count()).where(scan_scope).group_by(QrScan.outcome)
            )
        ).all()
    }
    day_col = func.date(func.timezone("Asia/Ho_Chi_Minh", QrScan.scanned_at))
    per_day: dict[date, dict[str, int]] = {}
    for d, outcome, n in (
        await db.execute(
            select(day_col, QrScan.outcome, func.count())
            .where(scan_scope)
            .group_by(day_col, QrScan.outcome)
        )
    ).all():
        per_day.setdefault(d, {})[outcome] = n
    scans_by_day = []
    for i in range(days):
        d = start + timedelta(days=i)
        row = per_day.get(d, {})
        scans_by_day.append(
            ScanDayRow(
                date=d,
                shown=row.get("SHOWN", 0),
                blocked=row.get("BLOCKED", 0),
                left_notice=row.get("LEFT_NOTICE", 0),
            )
        )

    # ---- hồ sơ được quét nhiều nhất
    ver = aliased(ProfileVersion)
    top_rows = (
        await db.execute(
            select(CardProfile.id, ver.data, User.full_name, Company, func.count(QrScan.id))
            .join(QrCode, QrCode.id == QrScan.qr_code_id)
            .join(CardProfile, CardProfile.id == QrCode.profile_id)
            .join(User, User.id == CardProfile.user_id)
            .join(Company, Company.id == CardProfile.company_id)
            .outerjoin(ver, ver.id == CardProfile.current_version_id)
            .where(scan_scope)
            .group_by(CardProfile.id, ver.data, User.full_name, Company.id)
            .order_by(func.count(QrScan.id).desc())
            .limit(10)
        )
    ).all()
    top_profiles = [
        TopProfile(
            profile_id=pid,
            full_name=((data or {}).get("personal") or {}).get("full_name") or name,
            company_name=c.display_name or c.name,
            scans=n,
        )
        for pid, data, name, c, n in top_rows
    ]

    # ---- mức dùng mẫu (phiên bản hiện tại của hồ sơ chưa lưu trữ)
    usage_stmt = (
        select(CardTemplate.id, CardTemplate.name, func.count(CardProfile.id))
        .select_from(CardProfile)
        .join(ProfileVersion, ProfileVersion.id == CardProfile.current_version_id)
        .outerjoin(
            CardTemplateVersion, CardTemplateVersion.id == ProfileVersion.template_version_id
        )
        .outerjoin(CardTemplate, CardTemplate.id == CardTemplateVersion.template_id)
        .where(CardProfile.status != "ARCHIVED")
        .group_by(CardTemplate.id, CardTemplate.name)
        .order_by(func.count(CardProfile.id).desc())
    )
    template_usage = [
        TemplateUsage(template_id=tid, name=name or "", profiles=n)
        for tid, name, n in (await db.execute(by_company(usage_stmt, CardProfile.company_id))).all()
    ]

    # ---- xuất PDF trong kỳ
    exp_scope = CardExport.created_at >= start_utc
    if company_id:
        exp_scope = exp_scope & (CardExport.company_id == company_id)
    exp = (
        await db.execute(
            select(
                func.count(),
                func.coalesce(func.sum(CardExport.success_records), 0),
                func.count().filter(CardExport.status == "FAILED"),
            ).where(exp_scope)
        )
    ).one()

    # ---- bảng theo công ty
    members = dict(
        (
            await db.execute(
                select(Membership.company_id, func.count())
                .where(Membership.employment_status != "TERMINATED")
                .group_by(Membership.company_id)
            )
        ).all()
    )
    profiles = dict(
        (
            await db.execute(
                select(CardProfile.company_id, func.count())
                .where(CardProfile.status != "ARCHIVED")
                .group_by(CardProfile.company_id)
            )
        ).all()
    )
    qr_active = dict(
        (
            await db.execute(
                select(CardProfile.company_id, func.count())
                .select_from(QrCode)
                .join(CardProfile, CardProfile.id == QrCode.profile_id)
                .where(QrCode.id.in_(latest), _effective_qr_status() == "ACTIVE")
                .group_by(CardProfile.company_id)
            )
        ).all()
    )
    scans = dict(
        (
            await db.execute(
                select(QrScan.company_id, func.count())
                .where(QrScan.scanned_at >= start_utc)
                .group_by(QrScan.company_id)
            )
        ).all()
    )
    printed = dict(
        (
            await db.execute(
                select(
                    CardExport.company_id, func.coalesce(func.sum(CardExport.success_records), 0)
                )
                .where(CardExport.created_at >= start_utc)
                .group_by(CardExport.company_id)
            )
        ).all()
    )
    company_stmt = select(Company).order_by(Company.name)
    if company_id:
        company_stmt = company_stmt.where(Company.id == company_id)
    companies = [
        CompanyRow(
            company_id=c.id,
            name=c.display_name or c.name,
            status=c.status,
            members_active=members.get(c.id, 0),
            profiles=profiles.get(c.id, 0),
            qr_active=qr_active.get(c.id, 0),
            scans=scans.get(c.id, 0),
            cards_printed=int(printed.get(c.id, 0)),
        )
        for c in (await db.scalars(company_stmt)).all()
    ]

    return ReportOverview(
        company_id=company_id,
        days=days,
        start_date=start,
        end_date=today,
        profiles_total=sum(profiles_by_status.values()),
        profiles_by_status=profiles_by_status,
        qr_by_status=qr_by_status,
        scans_total=scans_total,
        scans_unique_ips=unique_ips,
        scans_by_outcome=by_outcome,
        scans_by_day=scans_by_day,
        top_profiles=top_profiles,
        template_usage=template_usage,
        exports=ExportStats(exports=exp[0], cards_printed=int(exp[1]), failed=exp[2]),
        companies=companies,
    )
