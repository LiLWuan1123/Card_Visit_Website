"""Bộ test bảo mật (permission-matrix.md mục 2–3): phân quyền 2 vai trò và truy cập chéo công ty."""

import pytest

from tests.factories import login, rand_id

API = "/api/v1"


@pytest.fixture
async def as_admin(make_client, world):
    c = make_client()
    c.headers.update(await login(c, world.admin.email))
    return c


@pytest.fixture
async def as_emp_a(make_client, world):
    c = make_client()
    c.headers.update(await login(c, world.emp_a.email))
    return c


@pytest.fixture
async def as_emp_ab(make_client, world):
    c = make_client()
    c.headers.update(await login(c, world.emp_ab.email))
    return c


def admin_calls(world):
    a = world.company_a.id
    m = world.memberships[("emp_a", "A")].id
    return [
        ("GET", "/users", None),
        ("POST", "/users", {"email": "x@test.vn", "full_name": "X"}),
        ("GET", f"/users/{world.emp_b.id}", None),
        ("PATCH", f"/users/{world.emp_b.id}", {"full_name": "Hack"}),
        ("PATCH", f"/users/{world.emp_b.id}/status", {"status": "LOCKED"}),
        ("POST", f"/users/{world.emp_b.id}/reset-password", None),
        ("PATCH", f"/users/{world.emp_a.id}/email", {"email": "moi@test.vn"}),
        ("GET", f"/users/{world.emp_b.id}/login-history", None),
        ("GET", "/users/lookup?email=a@b.vn", None),
        ("POST", "/companies", {"code": "HACK", "name": "Hack"}),
        ("GET", f"/companies/{a}", None),
        ("PATCH", f"/companies/{a}", {"name": "Hack"}),
        ("PATCH", f"/companies/{a}/status", {"status": "INACTIVE"}),
        ("GET", f"/companies/{a}/departments", None),
        ("POST", f"/companies/{a}/departments", {"code": "X", "name": "X"}),
        ("PATCH", f"/companies/{a}/departments/{world.dept_a.id}", {"name": "X"}),
        ("GET", f"/companies/{a}/positions", None),
        ("POST", f"/companies/{a}/brands", {"code": "X", "name": "X"}),
        ("GET", f"/companies/{a}/members", None),
        ("POST", f"/companies/{a}/members", {"email": "y@test.vn", "full_name": "Y"}),
        ("GET", f"/companies/{a}/members/{m}", None),
        ("PATCH", f"/companies/{a}/members/{m}", {"employee_code": "HACK"}),
        ("GET", "/roles", None),
        ("GET", "/permissions", None),
        ("PUT", f"/roles/{rand_id()}/permissions", {"permissions": []}),
        ("GET", "/audit-logs", None),
    ]


async def test_employee_gets_403_on_every_admin_api(as_emp_a, world):
    for method, path, body in admin_calls(world):
        res = await as_emp_a.request(method, f"{API}{path}", json=body)
        assert res.status_code == 403, (method, path, res.status_code, res.text)
        assert res.json()["error"]["code"] == "PERMISSION_DENIED"


async def test_anonymous_gets_401_on_every_admin_api(client, world):
    for method, path, body in admin_calls(world):
        res = await client.request(method, f"{API}{path}", json=body)
        assert res.status_code == 401, (method, path, res.status_code)


async def test_super_admin_can_call_admin_apis(as_admin, world):
    for path in (
        "/users",
        "/roles",
        "/permissions",
        "/audit-logs",
        f"/companies/{world.company_a.id}",
    ):
        assert (await as_admin.get(f"{API}{path}")).status_code == 200, path


async def test_employee_lists_only_own_companies(as_emp_a, as_emp_ab, world):
    res = await as_emp_a.get(f"{API}/companies", params={"page_size": 100})
    assert [c["id"] for c in res.json()["items"]] == [str(world.company_a.id)]
    res = await as_emp_ab.get(f"{API}/companies", params={"page_size": 100})
    assert {c["id"] for c in res.json()["items"]} == {
        str(world.company_a.id),
        str(world.company_b.id),
    }
    me = (await as_emp_ab.get(f"{API}/auth/me")).json()
    assert {c["id"] for c in me["companies"]} == {str(world.company_a.id), str(world.company_b.id)}
    assert all(c["role_code"] == "EMPLOYEE" for c in me["companies"])
    assert "profile.own.edit" in me["companies"][0]["permissions"]
    assert "member.manage" not in me["companies"][0]["permissions"]


async def test_company_context_header(as_emp_a, as_admin, world):
    own = await as_emp_a.get(f"{API}/dashboard", headers={"X-Company-Id": str(world.company_a.id)})
    assert own.status_code == 200
    assert own.json()["company"]["id"] == str(world.company_a.id)

    other = await as_emp_a.get(
        f"{API}/dashboard", headers={"X-Company-Id": str(world.company_b.id)}
    )
    assert other.status_code == 403
    assert other.json()["error"]["code"] == "COMPANY_ACCESS_DENIED"
    # Công ty không tồn tại: nhân viên cũng nhận 403 (không lộ sự tồn tại).
    ghost = await as_emp_a.get(f"{API}/dashboard", headers={"X-Company-Id": rand_id()})
    assert ghost.json()["error"]["code"] == "COMPANY_ACCESS_DENIED"
    bad = await as_emp_a.get(f"{API}/dashboard", headers={"X-Company-Id": "abc"})
    assert bad.status_code == 422

    # Super Admin chọn được mọi công ty, công ty không tồn tại ⇒ 404.
    sa = await as_admin.get(f"{API}/dashboard", headers={"X-Company-Id": str(world.company_b.id)})
    assert sa.status_code == 200
    sa_ghost = await as_admin.get(f"{API}/dashboard", headers={"X-Company-Id": rand_id()})
    assert sa_ghost.status_code == 404


async def test_terminated_membership_loses_only_that_company(as_admin, as_emp_ab, world):
    m = world.memberships[("emp_ab", "A")]
    res = await as_admin.patch(
        f"{API}/companies/{world.company_a.id}/members/{m.id}",
        json={"employment_status": "TERMINATED", "end_date": "2026-12-31"},
    )
    assert res.status_code == 200
    a = await as_emp_ab.get(f"{API}/dashboard", headers={"X-Company-Id": str(world.company_a.id)})
    b = await as_emp_ab.get(f"{API}/dashboard", headers={"X-Company-Id": str(world.company_b.id)})
    assert a.status_code == 403
    assert b.status_code == 200
    me = (await as_emp_ab.get(f"{API}/auth/me")).json()
    assert [c["id"] for c in me["companies"]] == [str(world.company_b.id)]


async def test_inactive_company_hidden_from_employee(as_admin, as_emp_a, world):
    res = await as_admin.patch(
        f"{API}/companies/{world.company_a.id}/status", json={"status": "INACTIVE"}
    )
    assert res.status_code == 200
    assert (await as_emp_a.get(f"{API}/companies")).json()["items"] == []
    ctx = await as_emp_a.get(f"{API}/dashboard", headers={"X-Company-Id": str(world.company_a.id)})
    assert ctx.status_code == 403


async def test_cross_company_ids_in_url_are_404(as_admin, world):
    a, b = world.company_a.id, world.company_b.id
    # Phòng ban của B gọi qua đường dẫn công ty A.
    res = await as_admin.patch(
        f"{API}/companies/{a}/departments/{world.dept_b.id}", json={"name": "X"}
    )
    assert res.status_code == 404
    # Nhân viên của B gọi qua đường dẫn công ty A.
    mb = world.memberships[("emp_b", "B")].id
    assert (await as_admin.get(f"{API}/companies/{a}/members/{mb}")).status_code == 404
    assert (
        await as_admin.patch(f"{API}/companies/{a}/members/{mb}", json={"employee_code": "Z"})
    ).status_code == 404
    # Gán phòng ban của B cho nhân viên ở A.
    ma = world.memberships[("emp_a", "A")].id
    res = await as_admin.patch(
        f"{API}/companies/{a}/members/{ma}", json={"department_id": str(world.dept_b.id)}
    )
    assert res.status_code == 422
    assert res.json()["error"]["code"] == "INVALID_DEPARTMENT"
    # Phòng ban cha thuộc công ty khác.
    res = await as_admin.post(
        f"{API}/companies/{b}/departments",
        json={"code": "CON", "name": "Con", "parent_id": str(world.dept_a.id)},
    )
    assert res.json()["error"]["code"] == "INVALID_PARENT_DEPARTMENT"


async def test_last_super_admin_protection(as_admin, world):
    res = await as_admin.patch(f"{API}/users/{world.admin.id}", json={"is_super_admin": False})
    assert (res.status_code, res.json()["error"]["code"]) == (409, "LAST_SUPER_ADMIN")
    res = await as_admin.patch(f"{API}/users/{world.admin.id}/status", json={"status": "LOCKED"})
    assert (res.status_code, res.json()["error"]["code"]) == (409, "LAST_SUPER_ADMIN")


async def test_promoted_employee_becomes_super_admin(as_admin, make_client, world):
    c = make_client()
    c.headers.update(await login(c, world.emp_b.email))
    assert (await c.get(f"{API}/users")).status_code == 403
    res = await as_admin.patch(f"{API}/users/{world.emp_b.id}", json={"is_super_admin": True})
    assert res.json()["is_super_admin"] is True
    assert (await c.get(f"{API}/users")).status_code == 200
    me = (await c.get(f"{API}/auth/me")).json()
    assert "system.user.manage" in me["permissions"]
