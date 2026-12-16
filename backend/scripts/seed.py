"""Seed dữ liệu: 1 Super Admin (+ dữ liệu demo nếu bật).

Chạy:  python -m scripts.seed
Mật khẩu đọc từ biến môi trường, không ghi cứng trong code:
  SEED_SUPERADMIN_EMAIL, SEED_SUPERADMIN_PASSWORD, SEED_SUPERADMIN_NAME
  SEED_DEMO_DATA=true|false, SEED_DEMO_PASSWORD
Chạy lại nhiều lần an toàn: bản ghi đã có thì bỏ qua.
"""

import asyncio
import os
import secrets
import sys
from datetime import UTC, date, datetime, timedelta

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import hash_password
from app.db.models import (
    CardProfile,
    Company,
    Department,
    Membership,
    OffboardingAction,
    Position,
    ProfileVersion,
    QrCode,
    QrScan,
    Role,
    User,
)
from app.db.session import SessionLocal, engine

DEMO_COMPANIES = [
    {
        "code": "ALPHA",
        "name": "Công ty Cổ phần Alpha",
        "display_name": "Alpha Corp",
        "website": "https://alpha.example.com",
        "email": "contact@alpha.example.com",
        "phone": "028 3800 0001",
        "address": "12 Nguyễn Huệ, Quận 1, TP. Hồ Chí Minh",
        "tax_code": "0300000001",
    },
    {
        "code": "BETA",
        "name": "Công ty TNHH Beta",
        "display_name": "Beta Group",
        "website": "https://beta.example.com",
        "email": "info@beta.example.com",
        "phone": "024 3900 0002",
        "address": "45 Tràng Tiền, Hoàn Kiếm, Hà Nội",
        "tax_code": "0100000002",
    },
]
DEMO_DEPARTMENTS = [("KD", "Kinh doanh"), ("MKT", "Marketing"), ("KT", "Kỹ thuật")]
DEMO_POSITIONS = [
    ("GD", "Giám đốc", "Director"),
    ("TP", "Trưởng phòng", "Head of Department"),
    ("NV", "Chuyên viên", "Specialist"),
]
# (email, họ tên, SĐT, [(mã công ty, phòng ban, chức danh, mã NV, trạng thái làm việc)])
DEMO_EMPLOYEES = [
    (
        "an.nguyen@example.com",
        "Nguyễn Văn An",
        "0901000001",
        [("ALPHA", "KD", "GD", "A-0001", "ACTIVE"), ("BETA", "KD", "TP", "B-0101", "ACTIVE")],
    ),
    (
        "binh.tran@example.com",
        "Trần Thị Bình",
        "0901000002",
        [("ALPHA", "MKT", "TP", "A-0002", "ACTIVE")],
    ),
    (
        "cuong.le@example.com",
        "Lê Minh Cường",
        "0901000003",
        [("ALPHA", "KT", "NV", "A-0003", "ACTIVE"), ("BETA", "KT", "NV", "B-0103", "ACTIVE")],
    ),
    (
        "dung.pham@example.com",
        "Phạm Thu Dung",
        "0901000004",
        [("ALPHA", "KD", "NV", "A-0004", "TERMINATED")],
    ),
    (
        "em.hoang@example.com",
        "Hoàng Gia Em",
        "0901000005",
        [("BETA", "MKT", "TP", "B-0105", "ACTIVE")],
    ),
    (
        "giang.vu@example.com",
        "Vũ Hà Giang",
        "0901000006",
        [("BETA", "KD", "NV", "B-0106", "ACTIVE")],
    ),
    (
        "hai.do@example.com",
        "Đỗ Thanh Hải",
        "0901000007",
        [("ALPHA", "KT", "TP", "A-0007", "ON_LEAVE"), ("BETA", "KT", "GD", "B-0107", "ACTIVE")],
    ),
    (
        "lan.bui@example.com",
        "Bùi Ngọc Lan",
        "0901000008",
        [("ALPHA", "MKT", "NV", "A-0008", "ACTIVE")],
    ),
]


def env(name: str, default: str | None = None) -> str | None:
    value = os.getenv(name, default)
    return value.strip() if isinstance(value, str) else value


async def get_or_create_super_admin(session: AsyncSession) -> User:
    email = env("SEED_SUPERADMIN_EMAIL")
    password = env("SEED_SUPERADMIN_PASSWORD")
    if not email or not password:
        sys.exit("Thiếu SEED_SUPERADMIN_EMAIL hoặc SEED_SUPERADMIN_PASSWORD trong .env")
    if len(password) < 8:
        sys.exit("SEED_SUPERADMIN_PASSWORD phải có ít nhất 8 ký tự")

    user = await session.scalar(select(User).where(User.email == email))
    if user:
        print(f"• Super Admin {email} đã tồn tại, bỏ qua")
        return user
    user = User(
        email=email,
        password_hash=hash_password(password),
        full_name=env("SEED_SUPERADMIN_NAME", "Super Admin"),
        is_super_admin=True,
        must_change_password=False,
    )
    session.add(user)
    await session.flush()
    print(f"✓ Tạo Super Admin {email}")
    return user


def card_data(user: User, company: Company, dept: Department, pos: Position, code: str) -> dict:
    """Snapshot nội dung danh thiếp theo database-design.md mục 5."""
    return {
        "personal": {"avatar_path": None, "full_name": user.full_name, "display_name": None},
        "business": {
            "company_name": company.name,
            "brand_name": None,
            "department_name": dept.name,
            "position_name": pos.name,
            "employee_code": code,
            "office_address": company.address,
        },
        "contact": {
            "phone": user.phone,
            "work_email": user.email,
            "website": company.website,
            "zalo": user.phone,
        },
        "extra": {"bio": None, "expertise": [], "services": [], "links": []},
        "visibility": {"phone": {"card": True, "public": True}},
    }


async def seed_demo(session: AsyncSession, admin: User) -> None:
    password = env("SEED_DEMO_PASSWORD")
    if not password or len(password) < 8:
        sys.exit("SEED_DEMO_DATA=true cần SEED_DEMO_PASSWORD (tối thiểu 8 ký tự)")

    if await session.scalar(select(Company).where(Company.code == DEMO_COMPANIES[0]["code"])):
        print("• Dữ liệu demo đã có, bỏ qua")
        return

    role = await session.scalar(select(Role).where(Role.code == "EMPLOYEE"))
    if role is None:
        sys.exit("Chưa có vai trò EMPLOYEE: hãy chạy 'alembic upgrade head' trước")

    companies: dict[str, Company] = {}
    depts: dict[tuple[str, str], Department] = {}
    positions: dict[tuple[str, str], Position] = {}
    for data in DEMO_COMPANIES:
        company = Company(**data)
        session.add(company)
        await session.flush()
        companies[company.code] = company
        for code, name in DEMO_DEPARTMENTS:
            d = Department(company_id=company.id, code=code, name=name)
            session.add(d)
            depts[(company.code, code)] = d
        for code, name, name_en in DEMO_POSITIONS:
            p = Position(company_id=company.id, code=code, name=name, name_en=name_en)
            session.add(p)
            positions[(company.code, code)] = p
    await session.flush()

    password_hash = hash_password(password)
    now = datetime.now(UTC)
    profiles: list[tuple[CardProfile, Membership, str]] = []

    for email, full_name, phone, links in DEMO_EMPLOYEES:
        user = User(
            email=email,
            password_hash=password_hash,
            full_name=full_name,
            phone=phone,
            must_change_password=False,
        )
        session.add(user)
        await session.flush()
        for company_code, dept_code, pos_code, emp_code, emp_status in links:
            company = companies[company_code]
            dept = depts[(company_code, dept_code)]
            pos = positions[(company_code, pos_code)]
            membership = Membership(
                user_id=user.id,
                company_id=company.id,
                role_id=role.id,
                department_id=dept.id,
                position_id=pos.id,
                employee_code=emp_code,
                start_date=date(2024, 1, 2),
                end_date=date(2026, 11, 30) if emp_status == "TERMINATED" else None,
                employment_status=emp_status,
            )
            session.add(membership)
            await session.flush()

            profile = CardProfile(
                membership_id=membership.id, user_id=user.id, company_id=company.id
            )
            session.add(profile)
            await session.flush()
            version = ProfileVersion(
                profile_id=profile.id,
                version_number=1,
                data=card_data(user, company, dept, pos, emp_code),
                source="CREATE",
                created_by=user.id,
            )
            session.add(version)
            await session.flush()
            profile.current_version_id = version.id
            profiles.append((profile, membership, emp_code))

    await session.flush()

    # Đa dạng trạng thái hồ sơ / QR để test các màn hình sau này.
    for profile, membership, emp_code in profiles:
        qr = QrCode(
            profile_id=profile.id,
            token=secrets.token_urlsafe(16),
            status="ACTIVE",
            activated_at=now,
        )
        if emp_code == "A-0002":
            # Có 2 phiên bản: nhân viên tự sửa.
            current = await session.get(ProfileVersion, profile.current_version_id)
            data = {**current.data, "extra": {**current.data["extra"], "bio": "10 năm kinh nghiệm"}}
            v2 = ProfileVersion(
                profile_id=profile.id,
                version_number=2,
                data=data,
                source="EDIT",
                created_by=profile.user_id,
                change_note="Bổ sung giới thiệu",
            )
            session.add(v2)
            await session.flush()
            profile.current_version_id = v2.id
            profile.lock_version = 1
        elif emp_code == "A-0003":
            profile.status = "LOCKED"
            profile.employee_can_edit = False
            qr.status = "SUSPENDED"
            qr.suspended_at = now
            qr.status_reason = "Tạm khóa để kiểm tra thông tin"
        elif emp_code == "A-0004":
            # Nhân viên nghỉ việc: giữ QR, hiện thông báo đã nghỉ.
            profile.public_mode = "LEFT_COMPANY"
            profile.employee_can_edit = False
            qr.expires_at = now + timedelta(days=90)
            for action in ("SHOW_LEFT_NOTICE", "QR_EXPIRE_ON", "REVOKE_EDIT"):
                session.add(
                    OffboardingAction(
                        membership_id=membership.id,
                        profile_id=profile.id,
                        action=action,
                        reason="Nghỉ việc theo nguyện vọng",
                        effective_date=date(2026, 11, 30),
                        actor_id=admin.id,
                    )
                )
        elif emp_code == "A-0007":
            profile.status = "ARCHIVED"
            profile.is_public = False
            qr.status = "EXPIRED"
            qr.expires_at = now - timedelta(days=1)
        elif emp_code == "B-0106":
            # QR cũ bị thu hồi, đã cấp QR mới.
            session.add(
                QrCode(
                    profile_id=profile.id,
                    token=secrets.token_urlsafe(16),
                    status="REVOKED",
                    activated_at=now - timedelta(days=30),
                    revoked_at=now - timedelta(days=1),
                    status_reason="Thẻ in bị thất lạc",
                )
            )
            await session.flush()
        session.add(qr)
        await session.flush()
        if qr.status == "ACTIVE":
            for i in range(3):
                session.add(
                    QrScan(
                        qr_code_id=qr.id,
                        company_id=profile.company_id,
                        scanned_at=now - timedelta(hours=i * 5),
                        ip_address=f"203.0.113.{10 + i}",
                        user_agent="Mozilla/5.0 (seed)",
                        outcome="SHOWN",
                    )
                )

    print(
        f"✓ Tạo dữ liệu demo: {len(companies)} công ty, {len(DEMO_EMPLOYEES)} nhân viên, "
        f"{len(profiles)} hồ sơ (mật khẩu demo lấy từ SEED_DEMO_PASSWORD)"
    )


async def main() -> None:
    async with SessionLocal() as session:
        async with session.begin():
            admin = await get_or_create_super_admin(session)
            if (env("SEED_DEMO_DATA", "false") or "").lower() in ("1", "true", "yes"):
                await seed_demo(session, admin)
    await engine.dispose()


if __name__ == "__main__":
    asyncio.run(main())
