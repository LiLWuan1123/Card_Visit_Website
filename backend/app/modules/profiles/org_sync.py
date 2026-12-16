"""Đồng bộ nhóm `business` của hồ sơ khi Super Admin đổi dữ liệu tổ chức.

Nhóm business (công ty, thương hiệu, phòng ban, chức danh, mã NV, địa chỉ) lấy từ
membership/công ty; nhân viên không sửa được. Khi dữ liệu gốc đổi, hồ sơ được tạo
phiên bản mới (source ORG_SYNC) ⇒ danh thiếp cập nhật ngay và vẫn còn lịch sử.
"""

import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.companies.models import Company
from app.modules.memberships.models import Membership
from app.modules.organization.models import Brand, Department, Position
from app.modules.profiles.models import CardProfile, ProfileVersion
from app.modules.profiles.service import append_version


async def business_snapshot(db: AsyncSession, profile: CardProfile) -> dict:
    membership = await db.get(Membership, profile.membership_id)
    company = await db.get(Company, profile.company_id)
    return await business_snapshot_for(db, membership, company, profile.brand_id)


async def business_snapshot_for(
    db: AsyncSession, membership: Membership, company: Company, brand_id: uuid.UUID | None
) -> dict:
    """Nhóm business từ membership/công ty (dùng cả khi xem trước hồ sơ chưa tạo)."""
    dept = await db.get(Department, membership.department_id) if membership.department_id else None
    pos = await db.get(Position, membership.position_id) if membership.position_id else None
    brand = await db.get(Brand, brand_id) if brand_id else None
    if brand is not None and brand.company_id != company.id:
        brand = None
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
        await append_version(
            db,
            profile,
            data={**current.data, "business": business},
            source="ORG_SYNC",
            actor_id=actor_id,
            change_note="Cập nhật thông tin tổ chức",
            template_version_id=current.template_version_id,
        )
        updated += 1
    await db.flush()
    return updated
