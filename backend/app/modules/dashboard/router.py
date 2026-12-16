"""/dashboard: số liệu tổng quan theo vai trò."""

from typing import Annotated

from fastapi import APIRouter, Header
from pydantic import BaseModel
from sqlalchemy import func, select

from app.api.deps import DB, CurrentAuth, get_company_context
from app.modules.companies.models import Company
from app.modules.memberships.models import Membership
from app.modules.profiles.models import CardProfile
from app.modules.users.models import User

router = APIRouter(tags=["dashboard"])


class CompanyStats(BaseModel):
    id: str
    name: str
    members_active: int
    profiles: int


class DashboardOut(BaseModel):
    is_super_admin: bool
    companies_total: int | None = None
    companies_active: int | None = None
    users_total: int | None = None
    users_locked: int | None = None
    my_companies: int
    my_profiles: int
    company: CompanyStats | None = None


async def _count(db: DB, stmt) -> int:
    return await db.scalar(select(func.count()).select_from(stmt.subquery())) or 0


@router.get("/dashboard", response_model=DashboardOut)
async def dashboard(
    ctx: CurrentAuth,
    db: DB,
    x_company_id: Annotated[str | None, Header(alias="X-Company-Id")] = None,
) -> DashboardOut:
    out = DashboardOut(
        is_super_admin=ctx.is_super_admin,
        my_companies=await _count(
            db,
            select(Membership.id).where(
                Membership.user_id == ctx.user_id, Membership.employment_status != "TERMINATED"
            ),
        ),
        my_profiles=await _count(
            db, select(CardProfile.id).where(CardProfile.user_id == ctx.user_id)
        ),
    )
    if ctx.is_super_admin:
        out.companies_total = await _count(db, select(Company.id))
        out.companies_active = await _count(
            db, select(Company.id).where(Company.status == "ACTIVE")
        )
        out.users_total = await _count(db, select(User.id))
        out.users_locked = await _count(db, select(User.id).where(User.status != "ACTIVE"))
    if x_company_id:
        company_ctx = await get_company_context(ctx, db, x_company_id)
        company = company_ctx.company
        members = select(Membership.id).where(
            Membership.company_id == company.id, Membership.employment_status != "TERMINATED"
        )
        profiles = select(CardProfile.id).where(CardProfile.company_id == company.id)
        if not ctx.is_super_admin:
            # Nhân viên chỉ thấy số liệu của chính mình.
            members = members.where(Membership.user_id == ctx.user_id)
            profiles = profiles.where(CardProfile.user_id == ctx.user_id)
        out.company = CompanyStats(
            id=str(company.id),
            name=company.display_name or company.name,
            members_active=await _count(db, members),
            profiles=await _count(db, profiles),
        )
    return out
