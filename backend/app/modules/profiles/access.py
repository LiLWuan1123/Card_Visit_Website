"""Kiểm tra quyền truy cập công ty / hồ sơ theo bản ghi (2 vai trò: Super Admin, Nhân viên)."""

import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import AuthContext
from app.core.errors import NotFoundError, PermissionDeniedError
from app.modules.companies.models import Company
from app.modules.memberships.models import Membership
from app.modules.profiles.models import CardProfile
from app.modules.rbac.service import role_permission_codes


def company_not_found() -> NotFoundError:
    return NotFoundError("Không tìm thấy công ty", code="COMPANY_NOT_FOUND")


def profile_not_found() -> NotFoundError:
    return NotFoundError("Không tìm thấy hồ sơ", code="PROFILE_NOT_FOUND")


async def active_membership(
    db: AsyncSession, user_id: uuid.UUID, company_id: uuid.UUID
) -> Membership | None:
    """Membership chưa nghỉ việc ở công ty đang hoạt động, hoặc None."""
    row = (
        await db.execute(
            select(Membership, Company.status)
            .join(Company, Company.id == Membership.company_id)
            .where(Membership.user_id == user_id, Membership.company_id == company_id)
        )
    ).first()
    if row is None:
        return None
    membership, company_status = row
    if membership.employment_status == "TERMINATED" or company_status != "ACTIVE":
        return None
    return membership


async def readable_company(db: AsyncSession, auth: AuthContext, company_id: uuid.UUID) -> Company:
    """Super Admin: mọi công ty. Nhân viên: công ty mình đang làm việc. Khác ⇒ 404."""
    company = await db.get(Company, company_id)
    if company is None:
        raise company_not_found()
    if auth.is_super_admin:
        return company
    if await active_membership(db, auth.user_id, company_id) is None:
        raise company_not_found()
    return company


async def has_permission(db: AsyncSession, membership: Membership, code: str) -> bool:
    codes = (await role_permission_codes(db, [membership.role_id]))[membership.role_id]
    return code in codes


async def readable_profile(
    db: AsyncSession, auth: AuthContext, profile_id: uuid.UUID, *, for_update: bool = False
) -> CardProfile:
    """Super Admin: mọi hồ sơ. Nhân viên: chỉ hồ sơ của mình. Khác ⇒ 404."""
    stmt = select(CardProfile).where(CardProfile.id == profile_id)
    if for_update:
        stmt = stmt.with_for_update()
    profile = await db.scalar(stmt)
    if profile is None or (not auth.is_super_admin and profile.user_id != auth.user_id):
        raise profile_not_found()
    return profile


async def can_edit(db: AsyncSession, auth: AuthContext, profile: CardProfile) -> bool:
    """Super Admin sửa mọi hồ sơ chưa lưu trữ; chủ hồ sơ sửa khi được phép."""
    if profile.status == "ARCHIVED":
        return False
    if auth.is_super_admin:
        return True
    if profile.user_id != auth.user_id or profile.status != "ACTIVE":
        return False
    if not profile.employee_can_edit:
        return False
    membership = await active_membership(db, auth.user_id, profile.company_id)
    return membership is not None and await has_permission(db, membership, "profile.own.edit")


async def ensure_can_edit(db: AsyncSession, auth: AuthContext, profile: CardProfile) -> None:
    if profile.status == "ARCHIVED":
        raise PermissionDeniedError("Hồ sơ đã lưu trữ", code="PROFILE_ARCHIVED")
    if not await can_edit(db, auth, profile):
        raise PermissionDeniedError("Bạn không được sửa hồ sơ này", code="PROFILE_EDIT_FORBIDDEN")
