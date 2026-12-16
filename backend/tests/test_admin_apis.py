"""API quản trị: công ty, tổ chức, nhân viên (W1), ORG_SYNC, vai trò, audit, upload."""

import pytest
from sqlalchemy import select

from app.db.models import ProfileVersion
from app.db.session import SessionLocal
from tests.factories import create_profile, login, suffix

API = "/api/v1"


@pytest.fixture
async def as_admin(make_client, world):
    c = make_client()
    c.headers.update(await login(c, world.admin.email))
    return c


async def test_company_crud_and_duplicate_code(as_admin):
    code = f"c{suffix()}"
    res = await as_admin.post(
        f"{API}/companies",
        json={"code": code, "name": "Công ty Mới", "brand_settings": {"primary": "#14233f"}},
    )
    assert res.status_code == 201
    company = res.json()
    assert company["code"] == code.upper() and company["status"] == "ACTIVE"

    dup = await as_admin.post(f"{API}/companies", json={"code": code.upper(), "name": "Trùng"})
    assert (dup.status_code, dup.json()["error"]["code"]) == (409, "CODE_EXISTS")

    res = await as_admin.patch(
        f"{API}/companies/{company['id']}", json={"display_name": "Mới", "phone": "0909"}
    )
    assert res.json()["display_name"] == "Mới"
    res = await as_admin.get(f"{API}/companies", params={"q": code})
    assert res.json()["total"] == 1
    assert res.json()["items"][0]["member_count"] == 0


async def test_departments_brands_positions(as_admin, world):
    cid = world.company_a.id
    parent = (
        await as_admin.post(
            f"{API}/companies/{cid}/departments", json={"code": "kd1", "name": "KD 1"}
        )
    ).json()
    assert parent["code"] == "KD1"
    child = (
        await as_admin.post(
            f"{API}/companies/{cid}/departments",
            json={"code": "KD1A", "name": "KD 1A", "parent_id": parent["id"]},
        )
    ).json()
    assert child["parent_id"] == parent["id"]
    # Không cho tạo vòng lặp cha-con.
    res = await as_admin.patch(
        f"{API}/companies/{cid}/departments/{parent['id']}", json={"parent_id": child["id"]}
    )
    assert res.json()["error"]["code"] == "DEPARTMENT_CYCLE"
    dup = await as_admin.post(
        f"{API}/companies/{cid}/departments", json={"code": "kd", "name": "X"}
    )
    assert dup.status_code == 409

    brand = await as_admin.post(
        f"{API}/companies/{cid}/brands", json={"code": "B1", "name": "Brand"}
    )
    assert brand.status_code == 201
    stop = await as_admin.patch(
        f"{API}/companies/{cid}/brands/{brand.json()['id']}", json={"status": "INACTIVE"}
    )
    assert stop.json()["status"] == "INACTIVE"
    pos = await as_admin.post(
        f"{API}/companies/{cid}/positions",
        json={"code": "GD", "name": "Giám đốc", "name_en": "Director"},
    )
    assert pos.json()["name_en"] == "Director"
    lst = await as_admin.get(f"{API}/companies/{cid}/departments", params={"status": "ACTIVE"})
    assert {d["code"] for d in lst.json()} >= {"KD", "KD1", "KD1A"}


async def test_add_member_creates_new_account(as_admin, make_client, world):
    cid = world.company_a.id
    email = f"new-{world.sfx}@test.vn"
    res = await as_admin.post(
        f"{API}/companies/{cid}/members",
        json={
            "email": email,
            "full_name": "Nhân Viên Mới",
            "department_id": str(world.dept_a.id),
            "position_id": str(world.pos_a.id),
            "employee_code": "A-9",
        },
    )
    assert res.status_code == 201
    body = res.json()
    assert body["created_user"] is True and body["temp_password"]
    assert body["member"]["department_name"] == "Kinh doanh"
    assert body["member"]["role_code"] == "EMPLOYEE"

    c = make_client()
    r = await c.post(f"{API}/auth/login", json={"email": email, "password": body["temp_password"]})
    assert r.json()["password_change_required"] is True

    # Thiếu họ tên khi tạo tài khoản mới.
    r = await as_admin.post(f"{API}/companies/{cid}/members", json={"email": f"x-{world.sfx}@t.vn"})
    assert r.json()["error"]["code"] == "FULL_NAME_REQUIRED"
    # Mã nhân viên trùng trong công ty.
    r = await as_admin.post(
        f"{API}/companies/{cid}/members",
        json={"email": f"y-{world.sfx}@t.vn", "full_name": "Y", "employee_code": "A-9"},
    )
    assert r.json()["error"]["code"] == "EMPLOYEE_CODE_EXISTS"


async def test_link_existing_account_to_second_company(as_admin, world):
    res = await as_admin.post(
        f"{API}/companies/{world.company_a.id}/members", json={"email": world.emp_b.email.upper()}
    )
    assert res.status_code == 201
    assert res.json()["created_user"] is False and res.json()["temp_password"] is None
    assert res.json()["member"]["user_id"] == str(world.emp_b.id)

    dup = await as_admin.post(
        f"{API}/companies/{world.company_a.id}/members", json={"email": world.emp_b.email}
    )
    assert (dup.status_code, dup.json()["error"]["code"]) == (409, "MEMBER_ALREADY_EXISTS")

    detail = (await as_admin.get(f"{API}/users/{world.emp_b.id}")).json()
    assert {m["company_id"] for m in detail["memberships"]} == {
        str(world.company_a.id),
        str(world.company_b.id),
    }
    lookup = (await as_admin.get(f"{API}/users/lookup", params={"email": world.emp_b.email})).json()
    assert lookup["exists"] is True


async def test_member_list_filters(as_admin, world):
    cid = world.company_a.id
    res = await as_admin.get(f"{API}/companies/{cid}/members")
    assert res.json()["total"] == 2
    res = await as_admin.get(f"{API}/companies/{cid}/members", params={"q": "emp_ab"})
    assert [m["email"] for m in res.json()["items"]] == [world.emp_ab.email]
    res = await as_admin.get(
        f"{API}/companies/{cid}/members", params={"department_id": str(world.dept_b.id)}
    )
    assert res.json()["total"] == 0


async def test_org_change_creates_org_sync_version(as_admin, world):
    m = world.memberships[("emp_a", "A")]
    profile = await create_profile(
        m,
        {
            "personal": {"full_name": "A"},
            "business": {"company_name": world.company_a.name, "department_name": "Kinh doanh"},
            "contact": {"phone": "0900"},
        },
    )
    cid = world.company_a.id
    new_dept = (
        await as_admin.post(
            f"{API}/companies/{cid}/departments", json={"code": "MKT", "name": "Marketing"}
        )
    ).json()
    res = await as_admin.patch(
        f"{API}/companies/{cid}/members/{m.id}", json={"department_id": new_dept["id"]}
    )
    assert res.json()["department_name"] == "Marketing"
    # Đổi tên công ty cũng đồng bộ.
    await as_admin.patch(f"{API}/companies/{cid}", json={"display_name": "Alpha Mới"})
    # Đổi trường không ảnh hưởng danh thiếp ⇒ không tạo phiên bản.
    await as_admin.patch(f"{API}/companies/{cid}", json={"phone": "0281234567"})

    async with SessionLocal() as db:
        versions = (
            await db.scalars(
                select(ProfileVersion)
                .where(ProfileVersion.profile_id == profile.id)
                .order_by(ProfileVersion.version_number)
            )
        ).all()
    assert [v.source for v in versions] == ["CREATE", "ORG_SYNC", "ORG_SYNC"]
    latest = versions[-1].data
    assert latest["business"]["department_name"] == "Marketing"
    assert latest["business"]["company_name"] == "Alpha Mới"
    assert latest["business"]["employee_code"] == "A-emp_a"
    assert latest["contact"] == {"phone": "0900"}  # nhóm khác giữ nguyên


async def test_roles_and_permissions(as_admin):
    roles = (await as_admin.get(f"{API}/roles")).json()
    employee = next(r for r in roles if r["code"] == "EMPLOYEE")
    assert set(employee["permissions"]) == {
        "profile.own.create",
        "profile.own.edit",
        "qr.view_own",
        "template.use",
    }
    perms = (await as_admin.get(f"{API}/permissions")).json()
    assert len(perms) >= 20

    bad = await as_admin.put(
        f"{API}/roles/{employee['id']}/permissions", json={"permissions": ["khong.ton.tai"]}
    )
    assert bad.json()["error"]["code"] == "UNKNOWN_PERMISSION"
    try:
        res = await as_admin.put(
            f"{API}/roles/{employee['id']}/permissions",
            json={"permissions": [*employee["permissions"], "export.own"]},
        )
        assert "export.own" in res.json()["permissions"]
    finally:
        await as_admin.put(
            f"{API}/roles/{employee['id']}/permissions",
            json={"permissions": employee["permissions"]},
        )


async def test_audit_log_records_admin_actions(as_admin, world):
    await as_admin.patch(f"{API}/users/{world.emp_a.id}", json={"phone": "0911222333"})
    await as_admin.post(f"{API}/users/{world.emp_a.id}/reset-password")
    res = await as_admin.get(
        f"{API}/audit-logs", params={"entity_id": str(world.emp_a.id), "page_size": 10}
    )
    logs = res.json()["items"]
    assert [log["action"] for log in logs] == ["user.reset_password", "user.update"]
    assert logs[1]["new_data"] == {"phone": "0911222333"}
    assert logs[0]["actor_email"] == world.admin.email
    # Không bao giờ ghi mật khẩu vào nhật ký.
    assert "temp_password" not in str(logs)


async def test_login_history_and_user_list(as_admin, world):
    hist = (await as_admin.get(f"{API}/users/{world.admin.id}/login-history")).json()
    assert hist["total"] >= 1 and hist["items"][0]["success"] is True
    res = await as_admin.get(f"{API}/users", params={"q": world.sfx, "page_size": 2})
    assert res.json()["total"] == 4 and len(res.json()["items"]) == 2


async def test_create_user_returns_temp_password_once(as_admin):
    email = f"u-{suffix()}@test.vn"
    res = await as_admin.post(f"{API}/users", json={"email": email, "full_name": "U"})
    assert res.status_code == 201
    assert res.json()["user"]["must_change_password"] is True
    assert len(res.json()["temp_password"]) == 12
    dup = await as_admin.post(f"{API}/users", json={"email": email.upper(), "full_name": "U"})
    assert dup.json()["error"]["code"] == "EMAIL_EXISTS"
    # Không có endpoint nào trả lại mật khẩu tạm lần nữa.
    detail = (await as_admin.get(f"{API}/users/{res.json()['user']['id']}")).json()
    assert "temp_password" not in detail


PNG_1PX = bytes.fromhex(
    "89504e470d0a1a0a0000000d4948445200000001000000010806000000"
    "1f15c4890000000d49444154789c6360000002000100e221bc330000000049454e44ae426082"
)


async def test_upload_image(as_admin):
    res = await as_admin.post(
        f"{API}/uploads/images", files={"file": ("a.png", PNG_1PX, "image/png")}
    )
    assert res.status_code == 201
    path = res.json()["path"]
    assert path.startswith("/media/uploads/") and path.endswith(".png")
    assert (await as_admin.get(path)).content == PNG_1PX

    fake = await as_admin.post(
        f"{API}/uploads/images", files={"file": ("a.png", b"<script>", "image/png")}
    )
    assert fake.json()["error"]["code"] == "UNSUPPORTED_FILE_TYPE"
