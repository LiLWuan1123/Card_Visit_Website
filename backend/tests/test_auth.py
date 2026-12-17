"""Đăng nhập, refresh xoay vòng, đăng xuất, khóa tài khoản, bắt đổi mật khẩu."""

from datetime import timedelta

from sqlalchemy import func, select, update

from app.db.models import LoginHistory, User, UserSession
from app.db.session import SessionLocal
from tests.factories import PASSWORD, create_user, login, suffix

API = "/api/v1"


async def test_login_me_and_refresh_cookie(client):
    user = await create_user(f"login-{suffix()}@test.vn")
    res = await client.post(f"{API}/auth/login", json={"email": user.email, "password": PASSWORD})
    assert res.status_code == 200
    body = res.json()
    assert body["password_change_required"] is False
    cookie = res.headers["set-cookie"]
    assert "dbc_refresh=" in cookie and "HttpOnly" in cookie and "SameSite=strict" in cookie

    me = await client.get(
        f"{API}/auth/me", headers={"Authorization": f"Bearer {body['access_token']}"}
    )
    assert me.status_code == 200
    assert me.json()["email"] == user.email
    assert me.json()["is_super_admin"] is False
    assert me.json()["permissions"] == []


async def test_login_email_is_case_insensitive(client):
    user = await create_user(f"case-{suffix()}@test.vn")
    res = await client.post(
        f"{API}/auth/login", json={"email": user.email.upper(), "password": PASSWORD}
    )
    assert res.status_code == 200


async def test_wrong_password_and_unknown_email_look_the_same(client):
    user = await create_user(f"wrong-{suffix()}@test.vn")
    bad = await client.post(
        f"{API}/auth/login", json={"email": user.email, "password": "sai123456"}
    )
    unknown = await client.post(
        f"{API}/auth/login", json={"email": f"none-{suffix()}@test.vn", "password": "sai123456"}
    )
    assert bad.status_code == unknown.status_code == 401
    assert bad.json()["error"]["code"] == unknown.json()["error"]["code"] == "INVALID_CREDENTIALS"

    async with SessionLocal() as db:
        rows = (await db.scalars(select(LoginHistory).where(LoginHistory.user_id == user.id))).all()
    assert [(r.success, r.failure_reason) for r in rows] == [(False, "BAD_PASSWORD")]


async def test_too_many_failures_locks_temporarily(client):
    user = await create_user(f"brute-{suffix()}@test.vn")
    for _ in range(10):
        await client.post(f"{API}/auth/login", json={"email": user.email, "password": "sai123456"})
    res = await client.post(f"{API}/auth/login", json={"email": user.email, "password": PASSWORD})
    assert res.status_code == 403
    assert res.json()["error"]["code"] == "ACCOUNT_TEMPORARILY_LOCKED"


async def test_locked_and_disabled_accounts_cannot_login(client):
    locked = await create_user(f"locked-{suffix()}@test.vn", status="LOCKED")
    disabled = await create_user(f"disabled-{suffix()}@test.vn", status="DISABLED")
    r1 = await client.post(f"{API}/auth/login", json={"email": locked.email, "password": PASSWORD})
    r2 = await client.post(
        f"{API}/auth/login", json={"email": disabled.email, "password": PASSWORD}
    )
    assert (r1.status_code, r1.json()["error"]["code"]) == (403, "ACCOUNT_LOCKED")
    assert (r2.status_code, r2.json()["error"]["code"]) == (403, "ACCOUNT_DISABLED")


async def test_refresh_rotates_and_detects_reuse(make_client):
    user = await create_user(f"refresh-{suffix()}@test.vn")
    c = make_client()
    await login(c, user.email)
    old_cookie = c.cookies.get("dbc_refresh")

    r1 = await c.post(f"{API}/auth/refresh")
    assert r1.status_code == 200
    new_cookie = c.cookies.get("dbc_refresh")
    assert new_cookie and new_cookie != old_cookie

    # Gửi lại token cũ ngay sau khi xoay vòng (2 tab cùng refresh) ⇒ 409, phiên vẫn sống.
    other_tab = make_client()
    other_tab.cookies.set("dbc_refresh", old_cookie)
    race = await other_tab.post(f"{API}/auth/refresh")
    assert (race.status_code, race.json()["error"]["code"]) == (409, "REFRESH_RACE")
    assert (
        await c.get(
            f"{API}/auth/me", headers={"Authorization": f"Bearer {r1.json()['access_token']}"}
        )
    ).status_code == 200

    # Hết thời gian ân hạn mà token cũ vẫn bị dùng lại ⇒ coi là bị đánh cắp, thu hồi phiên.
    async with SessionLocal() as db:
        await db.execute(
            update(UserSession)
            .values(rotated_at=func.now() - timedelta(minutes=5))
            .where(UserSession.user_id == user.id)
        )
        await db.commit()
    thief = make_client()
    thief.cookies.set("dbc_refresh", old_cookie)
    r2 = await thief.post(f"{API}/auth/refresh")
    assert r2.status_code == 401
    assert r2.json()["error"]["code"] == "REFRESH_TOKEN_REUSED"
    r3 = await c.post(f"{API}/auth/refresh")
    assert r3.status_code == 401
    me = await c.get(
        f"{API}/auth/me", headers={"Authorization": f"Bearer {r1.json()['access_token']}"}
    )
    assert me.status_code == 401


async def test_refresh_without_cookie_is_401(client):
    res = await client.post(f"{API}/auth/refresh")
    assert res.status_code == 401


async def test_logout_revokes_session_immediately(make_client):
    user = await create_user(f"logout-{suffix()}@test.vn")
    c = make_client()
    headers = await login(c, user.email)
    assert (await c.get(f"{API}/auth/me", headers=headers)).status_code == 200
    res = await c.post(f"{API}/auth/logout")
    assert res.status_code == 204
    me = await c.get(f"{API}/auth/me", headers=headers)
    assert me.status_code == 401
    assert me.json()["error"]["code"] == "SESSION_REVOKED"
    assert (await c.post(f"{API}/auth/refresh")).status_code == 401


async def test_logout_all_revokes_every_session(make_client):
    user = await create_user(f"logoutall-{suffix()}@test.vn")
    c1, c2 = make_client(), make_client()
    h1 = await login(c1, user.email)
    h2 = await login(c2, user.email)
    assert (await c1.post(f"{API}/auth/logout-all", headers=h1)).status_code == 204
    assert (await c2.get(f"{API}/auth/me", headers=h2)).status_code == 401
    assert (await c2.post(f"{API}/auth/refresh")).status_code == 401


async def test_no_token_or_garbage_token_is_401(client):
    assert (await client.get(f"{API}/auth/me")).status_code == 401
    res = await client.get(f"{API}/users", headers={"Authorization": "Bearer abc.def.ghi"})
    assert res.status_code == 401
    assert res.json()["error"]["code"] == "TOKEN_INVALID"


async def test_admin_reset_password_forces_new_password(make_client, world):
    admin_c, emp_c = make_client(), make_client()
    admin_h = await login(admin_c, world.admin.email)
    emp_h = await login(emp_c, world.emp_a.email)

    res = await admin_c.post(f"{API}/users/{world.emp_a.id}/reset-password", headers=admin_h)
    assert res.status_code == 200
    temp = res.json()["temp_password"]

    # Phiên cũ của nhân viên bị thu hồi ngay.
    assert (await emp_c.get(f"{API}/auth/me", headers=emp_h)).status_code == 401
    # Mật khẩu cũ không dùng được nữa.
    old = await emp_c.post(
        f"{API}/auth/login", json={"email": world.emp_a.email, "password": PASSWORD}
    )
    assert old.status_code == 401

    res = await emp_c.post(f"{API}/auth/login", json={"email": world.emp_a.email, "password": temp})
    assert res.json()["password_change_required"] is True
    h = {"Authorization": f"Bearer {res.json()['access_token']}"}

    # Mọi API khác trả 423 cho tới khi đổi mật khẩu; /auth/me vẫn dùng được.
    blocked = await emp_c.get(f"{API}/companies", headers=h)
    assert blocked.status_code == 423
    assert blocked.json()["error"]["code"] == "PASSWORD_CHANGE_REQUIRED"
    assert (await emp_c.get(f"{API}/auth/me", headers=h)).json()["must_change_password"] is True

    # Đang buộc đổi: chỉ cần mật khẩu mới, không hỏi mật khẩu hiện tại.
    weak = await emp_c.post(
        f"{API}/auth/change-password", headers=h, json={"new_password": "ngan"}
    )
    assert weak.status_code == 422
    same = await emp_c.post(
        f"{API}/auth/change-password", headers=h, json={"new_password": temp}
    )
    assert same.json()["error"]["code"] == "PASSWORD_REUSED"

    ok = await emp_c.post(
        f"{API}/auth/change-password", headers=h, json={"new_password": "MoiMoi2026"}
    )
    assert ok.status_code == 200
    assert ok.json()["password_change_required"] is False
    new_h = {"Authorization": f"Bearer {ok.json()['access_token']}"}
    assert (await emp_c.get(f"{API}/companies", headers=new_h)).status_code == 200
    # Token trước khi đổi mật khẩu không còn dùng được.
    assert (await emp_c.get(f"{API}/auth/me", headers=h)).status_code == 401


async def test_user_cannot_change_own_email(make_client):
    user = await create_user(f"self-{suffix()}@test.vn")
    c = make_client()
    h = await login(c, user.email)
    res = await c.patch(f"{API}/auth/me", headers=h, json={"email": "khac@test.vn"})
    assert res.status_code == 422
    res = await c.patch(
        f"{API}/auth/me", headers=h, json={"full_name": "Tên Mới", "preferred_locale": "en"}
    )
    assert res.status_code == 200
    assert (res.json()["full_name"], res.json()["preferred_locale"]) == ("Tên Mới", "en")


async def test_admin_lock_and_email_change_revoke_sessions(make_client, world):
    admin_c, emp_c = make_client(), make_client()
    admin_h = await login(admin_c, world.admin.email)

    emp_h = await login(emp_c, world.emp_b.email)
    new_email = f"moi-{world.sfx}@test.vn"
    res = await admin_c.patch(
        f"{API}/users/{world.emp_b.id}/email", headers=admin_h, json={"email": new_email}
    )
    assert res.status_code == 200 and res.json()["email"] == new_email
    assert (await emp_c.get(f"{API}/auth/me", headers=emp_h)).status_code == 401
    emp_h = await login(emp_c, new_email)

    res = await admin_c.patch(
        f"{API}/users/{world.emp_b.id}/status", headers=admin_h, json={"status": "LOCKED"}
    )
    assert res.status_code == 200
    assert (await emp_c.get(f"{API}/auth/me", headers=emp_h)).status_code == 401
    assert (await emp_c.post(f"{API}/auth/refresh")).status_code == 401

    await admin_c.patch(
        f"{API}/users/{world.emp_b.id}/status", headers=admin_h, json={"status": "ACTIVE"}
    )
    await login(emp_c, new_email)
    async with SessionLocal() as db:
        assert (await db.get(User, world.emp_b.id)).status == "ACTIVE"


async def test_voluntary_change_password_requires_current(make_client):
    user = await create_user(f"tudoi-{suffix()}@test.vn")
    c = make_client()
    res = await c.post(f"{API}/auth/login", json={"email": user.email, "password": PASSWORD})
    h = {"Authorization": f"Bearer {res.json()['access_token']}"}
    missing = await c.post(
        f"{API}/auth/change-password", headers=h, json={"new_password": "MoiMoi2026"}
    )
    assert missing.json()["error"]["code"] == "CURRENT_PASSWORD_INVALID"
    wrong = await c.post(
        f"{API}/auth/change-password",
        headers=h,
        json={"current_password": "khongdung1", "new_password": "MoiMoi2026"},
    )
    assert wrong.json()["error"]["code"] == "CURRENT_PASSWORD_INVALID"
    ok = await c.post(
        f"{API}/auth/change-password",
        headers=h,
        json={"current_password": PASSWORD, "new_password": "MoiMoi2026"},
    )
    assert ok.status_code == 200
