"""Tạo dữ liệu test trực tiếp trong DB (commit thật, mỗi lần gọi dùng hậu tố ngẫu nhiên)."""

import secrets
import uuid
from dataclasses import dataclass, field

from httpx import AsyncClient
from sqlalchemy import select

from app.core.security import hash_password
from app.db.models import (
    CardProfile,
    Company,
    Department,
    Membership,
    Position,
    ProfileVersion,
    Role,
    User,
)
from app.db.session import SessionLocal

PASSWORD = "Matkhau123"
_PASSWORD_HASH = hash_password(PASSWORD)


def suffix() -> str:
    return secrets.token_hex(4)


@dataclass
class World:
    sfx: str
    admin: User
    company_a: Company
    company_b: Company
    dept_a: Department
    pos_a: Position
    dept_b: Department
    # nhân viên chỉ ở A, chỉ ở B, ở cả A và B
    emp_a: User
    emp_b: User
    emp_ab: User
    memberships: dict[tuple[str, str], Membership] = field(default_factory=dict)


async def create_user(
    email: str, *, super_admin: bool = False, must_change: bool = False, **kw
) -> User:
    async with SessionLocal() as db:
        user = User(
            email=email,
            password_hash=_PASSWORD_HASH,
            full_name=kw.pop("full_name", email.split("@")[0]),
            is_super_admin=super_admin,
            must_change_password=must_change,
            **kw,
        )
        db.add(user)
        await db.commit()
        await db.refresh(user)
        return user


async def build_world() -> World:
    sfx = suffix()
    async with SessionLocal() as db:
        role = await db.scalar(select(Role).where(Role.code == "EMPLOYEE"))
        users = {}
        for key, sa in (("admin", True), ("emp_a", False), ("emp_b", False), ("emp_ab", False)):
            u = User(
                email=f"{key}-{sfx}@test.vn",
                password_hash=_PASSWORD_HASH,
                full_name=f"{key} {sfx}",
                is_super_admin=sa,
                must_change_password=False,
            )
            db.add(u)
            users[key] = u
        ca = Company(code=f"A{sfx}".upper(), name=f"Công ty A {sfx}", address="1 Lê Lợi")
        cb = Company(code=f"B{sfx}".upper(), name=f"Công ty B {sfx}")
        db.add_all([ca, cb])
        await db.flush()
        da = Department(company_id=ca.id, code="KD", name="Kinh doanh")
        pa = Position(company_id=ca.id, code="NV", name="Chuyên viên")
        dbb = Department(company_id=cb.id, code="KT", name="Kỹ thuật")
        db.add_all([da, pa, dbb])
        await db.flush()
        memberships = {}
        for ukey, ckey, company in (
            ("emp_a", "A", ca),
            ("emp_b", "B", cb),
            ("emp_ab", "A", ca),
            ("emp_ab", "B", cb),
        ):
            m = Membership(
                user_id=users[ukey].id,
                company_id=company.id,
                role_id=role.id,
                department_id=da.id if ckey == "A" else dbb.id,
                position_id=pa.id if ckey == "A" else None,
                employee_code=f"{ckey}-{ukey}",
            )
            db.add(m)
            memberships[(ukey, ckey)] = m
        await db.commit()
        for obj in [*users.values(), ca, cb, da, pa, dbb, *memberships.values()]:
            await db.refresh(obj)
    return World(
        sfx=sfx,
        admin=users["admin"],
        company_a=ca,
        company_b=cb,
        dept_a=da,
        pos_a=pa,
        dept_b=dbb,
        emp_a=users["emp_a"],
        emp_b=users["emp_b"],
        emp_ab=users["emp_ab"],
        memberships=memberships,
    )


async def create_profile(membership: Membership, data: dict) -> CardProfile:
    async with SessionLocal() as db:
        profile = CardProfile(
            membership_id=membership.id,
            user_id=membership.user_id,
            company_id=membership.company_id,
        )
        db.add(profile)
        await db.flush()
        v = ProfileVersion(profile_id=profile.id, version_number=1, data=data, source="CREATE")
        db.add(v)
        await db.flush()
        profile.current_version_id = v.id
        await db.commit()
        await db.refresh(profile)
        return profile


async def login(client: AsyncClient, email: str, password: str = PASSWORD) -> dict:
    res = await client.post("/api/v1/auth/login", json={"email": email, "password": password})
    assert res.status_code == 200, res.text
    return {"Authorization": f"Bearer {res.json()['access_token']}"}


def rand_id() -> str:
    return str(uuid.uuid4())
