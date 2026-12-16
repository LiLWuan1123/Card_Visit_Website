"""Xử lý nhân viên nghỉ việc tại MỘT công ty (spec 2.8, workflow W8).

Chỉ tác động membership / hồ sơ / QR của công ty đó; hồ sơ ở công ty khác giữ nguyên.
Không xóa dữ liệu lịch sử. Mỗi phương án được ghi vào offboarding_actions (người làm,
thời điểm, lý do) và audit_logs.
"""

import uuid

from fastapi import APIRouter
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import DB, Meta, SuperAdmin
from app.core.errors import BusinessRuleError, ConflictError, NotFoundError
from app.modules.audit import service as audit
from app.modules.companies.router import get_company_or_404
from app.modules.memberships.models import Membership
from app.modules.memberships.router import _load_out
from app.modules.offboarding.models import OffboardingAction
from app.modules.offboarding.schemas import (
    OffboardingActionOut,
    OffboardRequest,
    OffboardResult,
)
from app.modules.profiles.models import CardProfile
from app.modules.qr import service as qr_service
from app.modules.users.models import User

router = APIRouter(prefix="/companies/{company_id}/members", tags=["offboarding"])

QR_LOCK = {"QR_REVOKE", "QR_SUSPEND"}
# Phương án 1 loại trừ phương án 2 và 3 (workflows.md W8).
CONFLICTS = [
    ({"QR_REVOKE", "QR_SUSPEND"}, "OFFBOARD_CONFLICTING_ACTIONS"),
    ({"QR_REVOKE", "SHOW_LEFT_NOTICE"}, "OFFBOARD_CONFLICTING_ACTIONS"),
    ({"QR_SUSPEND", "SHOW_LEFT_NOTICE"}, "OFFBOARD_CONFLICTING_ACTIONS"),
    ({"QR_REVOKE", "QR_EXPIRE_ON"}, "OFFBOARD_CONFLICTING_ACTIONS"),
    ({"QR_SUSPEND", "QR_EXPIRE_ON"}, "OFFBOARD_CONFLICTING_ACTIONS"),
]


async def _member(db: AsyncSession, company_id: uuid.UUID, member_id: uuid.UUID) -> Membership:
    m = await db.scalar(select(Membership).where(Membership.id == member_id).with_for_update())
    if m is None or m.company_id != company_id:
        raise NotFoundError("Không tìm thấy nhân viên", code="MEMBER_NOT_FOUND")
    return m


async def _actions_out(db: AsyncSession, membership_id: uuid.UUID) -> list[OffboardingActionOut]:
    rows = (
        await db.execute(
            select(OffboardingAction, User.full_name)
            .join(User, User.id == OffboardingAction.actor_id)
            .where(OffboardingAction.membership_id == membership_id)
            .order_by(OffboardingAction.created_at.desc(), OffboardingAction.id)
        )
    ).all()
    return [
        OffboardingActionOut(
            id=a.id,
            action=a.action,
            reason=a.reason,
            effective_date=a.effective_date,
            actor_id=a.actor_id,
            actor_name=name,
            profile_id=a.profile_id,
            created_at=a.created_at,
        )
        for a, name in rows
    ]


def _validate(body: OffboardRequest) -> None:
    chosen = set(body.actions)
    for pair, code in CONFLICTS:
        if pair <= chosen:
            raise BusinessRuleError(
                "Các phương án đã chọn mâu thuẫn nhau",
                code=code,
                details={"actions": sorted(pair)},
            )
    if "QR_EXPIRE_ON" in chosen and body.qr_expires_at is None:
        raise BusinessRuleError("Cần chọn ngày hết hạn QR", code="OFFBOARD_EXPIRY_REQUIRED")
    if "QR_EXPIRE_ON" not in chosen and body.qr_expires_at is not None:
        raise BusinessRuleError(
            "Chỉ đặt ngày hết hạn khi chọn phương án duy trì QR tới ngày hết hạn",
            code="OFFBOARD_EXPIRY_UNEXPECTED",
        )


@router.get("/{member_id}/offboarding", response_model=list[OffboardingActionOut])
async def offboarding_history(
    company_id: uuid.UUID, member_id: uuid.UUID, admin: SuperAdmin, db: DB
) -> list[OffboardingActionOut]:
    await get_company_or_404(db, company_id)
    m = await db.get(Membership, member_id)
    if m is None or m.company_id != company_id:
        raise NotFoundError("Không tìm thấy nhân viên", code="MEMBER_NOT_FOUND")
    return await _actions_out(db, m.id)


@router.post("/{member_id}/offboard", response_model=OffboardResult)
async def offboard_member(
    company_id: uuid.UUID,
    member_id: uuid.UUID,
    body: OffboardRequest,
    admin: SuperAdmin,
    db: DB,
    meta: Meta,
) -> OffboardResult:
    await get_company_or_404(db, company_id)
    _validate(body)
    m = await _member(db, company_id, member_id)
    if m.employment_status == "TERMINATED":
        raise ConflictError(
            "Nhân viên đã nghỉ việc ở công ty này", code="MEMBER_ALREADY_TERMINATED"
        )
    if m.start_date and body.effective_date < m.start_date:
        raise BusinessRuleError(
            "Ngày nghỉ phải sau ngày bắt đầu làm việc", code="INVALID_DATE_RANGE"
        )

    profile = await db.scalar(
        select(CardProfile).where(CardProfile.membership_id == m.id).with_for_update()
    )
    if profile is None and body.actions:
        raise BusinessRuleError("Nhân viên chưa có hồ sơ ở công ty này", code="OFFBOARD_NO_PROFILE")
    if profile is not None and not body.actions:
        raise BusinessRuleError(
            "Chọn ít nhất một phương án xử lý danh thiếp", code="OFFBOARD_ACTION_REQUIRED"
        )

    qr = await qr_service.latest_qr(db, profile.id, for_update=True) if profile else None
    old_state = {}
    if profile is not None:
        old_state = {
            "profile_status": profile.status,
            "public_mode": profile.public_mode,
            "employee_can_edit": profile.employee_can_edit,
            "qr_status": qr.status if qr else None,
            "qr_expires_at": qr.expires_at if qr else None,
        }

    for action in body.actions:
        if action == "QR_REVOKE":
            if qr is not None and qr.status != "REVOKED":
                qr_service.revoke(qr, body.reason)
        elif action == "QR_SUSPEND":
            if qr is not None and qr_service.effective_status(qr) in ("ACTIVE", "INACTIVE"):
                qr_service.suspend(qr, body.reason)
        elif action == "QR_EXPIRE_ON":
            if qr is None or qr.status == "REVOKED":
                raise BusinessRuleError(
                    "Hồ sơ không còn QR hiệu lực để duy trì", code="QR_NOT_LIVE"
                )
            qr_service.set_expiry(qr, body.qr_expires_at)
        elif action == "SHOW_LEFT_NOTICE":
            profile.public_mode = "LEFT_COMPANY"
        elif action == "ARCHIVE_PROFILE":
            profile.status = "ARCHIVED"
        elif action == "REVOKE_EDIT":
            profile.employee_can_edit = False
        db.add(
            OffboardingAction(
                membership_id=m.id,
                profile_id=profile.id,
                action=action,
                reason=body.reason,
                effective_date=body.effective_date,
                actor_id=admin.user_id,
            )
        )

    old_member = audit.snapshot(m, ("employment_status", "end_date"))
    m.employment_status = "TERMINATED"
    m.end_date = body.effective_date
    await db.flush()

    new_state = {}
    if profile is not None:
        new_state = {
            "profile_status": profile.status,
            "public_mode": profile.public_mode,
            "employee_can_edit": profile.employee_can_edit,
            "qr_status": qr.status if qr else None,
            "qr_expires_at": qr.expires_at if qr else None,
        }
    await audit.record(
        db,
        actor_id=admin.user_id,
        action="member.offboard",
        entity_type="membership",
        entity_id=m.id,
        company_id=company_id,
        old_data={**old_member, **old_state},
        new_data={
            **audit.snapshot(m, ("employment_status", "end_date")),
            **new_state,
            "actions": body.actions,
            "reason": body.reason,
            "profile_id": profile.id if profile else None,
        },
        meta=meta,
    )
    await db.commit()
    return OffboardResult(
        member=await _load_out(db, m.id),
        profile_id=profile.id if profile else None,
        profile_status=profile.status if profile else None,
        public_mode=profile.public_mode if profile else None,
        employee_can_edit=profile.employee_can_edit if profile else None,
        qr_status=qr_service.effective_status(qr) if qr else None,
        qr_expires_at=qr.expires_at if qr else None,
        actions=await _actions_out(db, m.id),
    )
