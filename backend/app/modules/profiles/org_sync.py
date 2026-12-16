"""Đồng bộ nhóm `business` của hồ sơ khi Super Admin đổi dữ liệu tổ chức.

Nhóm business (công ty, thương hiệu, phòng ban, chức danh, mã NV, địa chỉ) lấy từ
membership/công ty; nhân viên không sửa được. Khi dữ liệu gốc đổi, hồ sơ được tạo
phiên bản mới (source ORG_SYNC) ⇒ danh thiếp cập nhật ngay và vẫn còn lịch sử.
"""

import uuid

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.companies.models import Company
from app.modules.memberships.models import Membership
from app.modules.organization.models import Brand, Department, Position
from app.modules.profiles.models import CardProfile, ProfileVersion


async def business_snapshot(db: AsyncSession, profile: CardProfile) -> dict:
    membership = await db.get(Membership, profile.membership_id)
    company = await db.get(Company, profile.company_id)
    dept = await db.get(Department, membership.department_id) if membership.department_id else None
    pos = await db.get(Position, membership.position_id) if membership.position_id else None
    brand = await db.get(Brand, profile.brand_id) if profile.brand_id else None
    return {
        "company_name": company.display_name or company.name,
        "brand_name": brand.name if brand else None,
        "department_name": dept.name if dept else None,
        "position_name": pos.name if pos else None,
        "employee_code": membership.employee_code,
        "office_address": company.address,
    }


async def sync_profiles(
    db: AsyncSession,
    actor_id: uuid.UUID | None,
    *,
    membership_ids: list[uuid.UUID] | None = None,
    company_id: uuid.UUID | None = None,
) -> int:
    """Tạo phiên bản ORG_SYNC cho các hồ sơ có nhóm business thay đổi. Trả số hồ sơ đã cập nhật."""
    await db.flush()
    stmt = select(CardProfile).where(CardProfile.current_version_id.is_not(None))
    if membership_ids is not None:
        if not membership_ids:
            return 0
        stmt = stmt.where(CardProfile.membership_id.in_(membership_ids))
    if company_id is not None:
        stmt = stmt.where(CardProfile.company_id == company_id)

    updated = 0
    for profile in (await db.scalars(stmt.with_for_update())).all():
        current = await db.get(ProfileVersion, profile.current_version_id)
        old_business = (current.data or {}).get("business") or {}
        business = {**old_business, **await business_snapshot(db, profile)}
        if business == old_business:
            continue
        next_number = (
            await db.scalar(
                select(func.max(ProfileVersion.version_number)).where(
                    ProfileVersion.profile_id == profile.id
                )
            )
            or 0
        ) + 1
        version = ProfileVersion(
            profile_id=profile.id,
            version_number=next_number,
            data={**current.data, "business": business},
            template_version_id=current.template_version_id,
            source="ORG_SYNC",
            change_note="Cập nhật thông tin tổ chức",
            created_by=actor_id,
        )
        db.add(version)
        await db.flush()
        profile.current_version_id = version.id
        profile.lock_version += 1
        updated += 1
    await db.flush()
    return updated
