"""Nghiệp vụ tài khoản dùng chung cho /users và /companies/{id}/members."""

import uuid

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import aliased

from app.core.errors import ConflictError
from app.core.security import generate_temp_password, hash_password
from app.modules.companies.models import Company
from app.modules.memberships.models import Membership
from app.modules.organization.models import Department, Position
from app.modules.rbac.models import Role
from app.modules.users.models import User
from app.modules.users.schemas import UserDetail, UserMembershipOut, UserOut

USER_AUDIT_FIELDS = (
    "email",
    "full_name",
    "phone",
    "avatar_path",
    "is_super_admin",
    "status",
    "preferred_locale",
)


async def ensure_email_free(db: AsyncSession, email: str, *, exclude: uuid.UUID | None = None):
    stmt = select(User.id).where(User.email == email)
    if exclude:
        stmt = stmt.where(User.id != exclude)
    if await db.scalar(stmt):
        raise ConflictError("Email đã được dùng cho tài khoản khác", code="EMAIL_EXISTS")


async def create_user(
    db: AsyncSession,
    *,
    email: str,
    full_name: str,
    phone: str | None = None,
    is_super_admin: bool = False,
    preferred_locale: str = "vi",
) -> tuple[User, str]:
    """Tạo tài khoản với mật khẩu tạm, bắt đổi mật khẩu ở lần đăng nhập đầu."""
    await ensure_email_free(db, email)
    temp = generate_temp_password()
    user = User(
        email=email,
        full_name=full_name,
        phone=phone,
        is_super_admin=is_super_admin,
        preferred_locale=preferred_locale,
        password_hash=hash_password(temp),
        must_change_password=True,
    )
    db.add(user)
    await db.flush()
    await db.refresh(user)
    return user, temp


async def count_other_active_super_admins(db: AsyncSession, user_id: uuid.UUID) -> int:
    return (
        await db.scalar(
            select(func.count())
            .select_from(User)
            .where(User.is_super_admin.is_(True), User.status == "ACTIVE", User.id != user_id)
        )
        or 0
    )


async def user_memberships(db: AsyncSession, user_id: uuid.UUID) -> list[UserMembershipOut]:
    dept = aliased(Department)
    pos = aliased(Position)
    rows = await db.execute(
        select(Membership, Company, Role.code, dept.name, pos.name)
        .join(Company, Company.id == Membership.company_id)
        .join(Role, Role.id == Membership.role_id)
        .outerjoin(dept, dept.id == Membership.department_id)
        .outerjoin(pos, pos.id == Membership.position_id)
        .where(Membership.user_id == user_id)
        .order_by(Company.name)
    )
    return [
        UserMembershipOut(
            membership_id=m.id,
            company_id=c.id,
            company_code=c.code,
            company_name=c.name,
            role_code=role_code,
            employment_status=m.employment_status,
            department_name=dept_name,
            position_name=pos_name,
            employee_code=m.employee_code,
            start_date=m.start_date,
            end_date=m.end_date,
        )
        for m, c, role_code, dept_name, pos_name in rows
    ]


async def user_detail(db: AsyncSession, user: User) -> UserDetail:
    base = UserOut.model_validate(user).model_dump()
    return UserDetail(**base, memberships=await user_memberships(db, user.id))
