"""Kiểm tra các ràng buộc ở tầng DB theo database-design.md mục 3 và 6."""

import secrets

import pytest
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from app.db.models import (
    CardProfile,
    Company,
    Department,
    Membership,
    ProfileVersion,
    QrCode,
    Role,
    User,
)


async def make_user(session, email: str) -> User:
    user = User(email=email, password_hash="x", full_name="Test")
    session.add(user)
    await session.flush()
    return user


async def make_company(session, code: str) -> Company:
    company = Company(code=code, name=f"Công ty {code}")
    session.add(company)
    await session.flush()
    return company


async def make_membership(session, user, company, **kw) -> Membership:
    role = await session.scalar(select(Role).where(Role.code == "EMPLOYEE"))
    m = Membership(user_id=user.id, company_id=company.id, role_id=role.id, **kw)
    session.add(m)
    await session.flush()
    return m


async def expect_integrity_error(session, obj=None) -> None:
    async with session.begin_nested():
        with pytest.raises(IntegrityError):
            if obj is not None:
                session.add(obj)
            await session.flush()


async def test_email_unique_case_insensitive(session):
    await make_user(session, "a@example.com")
    await expect_integrity_error(
        session, User(email="A@Example.COM", password_hash="x", full_name="Trùng")
    )


async def test_one_membership_per_user_per_company(session):
    user = await make_user(session, "m@example.com")
    company = await make_company(session, "C1")
    await make_membership(session, user, company)
    role = await session.scalar(select(Role).where(Role.code == "EMPLOYEE"))
    await expect_integrity_error(
        session, Membership(user_id=user.id, company_id=company.id, role_id=role.id)
    )


async def test_cannot_assign_department_of_other_company(session):
    """X3: FK kép (company_id, department_id)."""
    user = await make_user(session, "x3@example.com")
    a = await make_company(session, "A")
    b = await make_company(session, "B")
    dept_b = Department(company_id=b.id, code="KD", name="Kinh doanh")
    session.add(dept_b)
    await session.flush()
    role = await session.scalar(select(Role).where(Role.code == "EMPLOYEE"))
    await expect_integrity_error(
        session,
        Membership(user_id=user.id, company_id=a.id, role_id=role.id, department_id=dept_b.id),
    )


async def test_one_profile_per_membership(session):
    """Quyết định #1 / X2."""
    user = await make_user(session, "p@example.com")
    company = await make_company(session, "P")
    m = await make_membership(session, user, company)
    session.add(CardProfile(membership_id=m.id, user_id=user.id, company_id=company.id))
    await session.flush()
    await expect_integrity_error(
        session, CardProfile(membership_id=m.id, user_id=user.id, company_id=company.id)
    )


async def test_user_can_have_profiles_in_two_companies(session):
    user = await make_user(session, "two@example.com")
    for code in ("T1", "T2"):
        company = await make_company(session, code)
        m = await make_membership(session, user, company)
        session.add(CardProfile(membership_id=m.id, user_id=user.id, company_id=company.id))
    await session.flush()


async def test_profile_company_must_match_membership(session):
    user = await make_user(session, "mm@example.com")
    a = await make_company(session, "MA")
    b = await make_company(session, "MB")
    m = await make_membership(session, user, a)
    await expect_integrity_error(
        session, CardProfile(membership_id=m.id, user_id=user.id, company_id=b.id)
    )


async def _profile(session, email: str, code: str) -> CardProfile:
    user = await make_user(session, email)
    company = await make_company(session, code)
    m = await make_membership(session, user, company)
    profile = CardProfile(membership_id=m.id, user_id=user.id, company_id=company.id)
    session.add(profile)
    await session.flush()
    return profile


async def test_only_one_live_qr_per_profile(session):
    """X4: partial unique index; QR đã thu hồi không chặn QR mới."""
    profile = await _profile(session, "qr@example.com", "Q")
    session.add(QrCode(profile_id=profile.id, token=secrets.token_urlsafe(16), status="REVOKED"))
    session.add(QrCode(profile_id=profile.id, token=secrets.token_urlsafe(16), status="ACTIVE"))
    await session.flush()
    await expect_integrity_error(
        session,
        QrCode(profile_id=profile.id, token=secrets.token_urlsafe(16), status="SUSPENDED"),
    )


async def test_version_number_unique_and_current_version_must_belong_to_profile(session):
    p1 = await _profile(session, "v1@example.com", "V1")
    p2 = await _profile(session, "v2@example.com", "V2")
    v = ProfileVersion(profile_id=p1.id, version_number=1, data={}, source="CREATE")
    session.add(v)
    await session.flush()
    await expect_integrity_error(
        session, ProfileVersion(profile_id=p1.id, version_number=1, data={}, source="EDIT")
    )
    async with session.begin_nested():
        p2.current_version_id = v.id  # phiên bản của hồ sơ khác
        with pytest.raises(IntegrityError):
            await session.flush()


async def test_enum_check_constraints(session):
    await expect_integrity_error(
        session, User(email="s@example.com", password_hash="x", full_name="S", status="UNKNOWN")
    )
