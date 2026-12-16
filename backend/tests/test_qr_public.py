"""Đợt 5: QR (vòng đời độc lập hồ sơ), trang công khai, lượt quét + IP, vCard,
nghỉ việc theo từng công ty, cài đặt hệ thống."""

from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy import delete, select, text, update

from app.db.models import AuditLog, Membership, OffboardingAction, QrCode, QrScan, SystemSetting
from app.db.session import SessionLocal
from app.worker.main import expire_qr_codes, purge_old_scan_ips
from tests.factories import login
from tests.test_profiles import create, set_field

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
async def as_emp_b(make_client, world):
    c = make_client()
    c.headers.update(await login(c, world.emp_b.email))
    return c


@pytest.fixture
async def as_emp_ab(make_client, world):
    c = make_client()
    c.headers.update(await login(c, world.emp_ab.email))
    return c


@pytest.fixture
async def anon(make_client):
    return make_client()


@pytest.fixture
async def clean_settings():
    yield
    async with SessionLocal() as db:
        await db.execute(delete(SystemSetting))
        await db.commit()


async def public(anon, token, ip="203.0.113.7"):
    res = await anon.get(
        f"{API}/public/cards/{token}",
        headers={"X-Real-IP": ip, "User-Agent": "Zalo/1.0", "Referer": "https://zalo.me/"},
    )
    assert res.status_code == 200, res.text
    return res.json()


async def scans_of(token) -> list[QrScan]:
    async with SessionLocal() as db:
        return list(
            (
                await db.execute(
                    select(QrScan)
                    .join(QrCode, QrCode.id == QrScan.qr_code_id)
                    .where(QrCode.token == token)
                    .order_by(QrScan.id)
                )
            )
            .scalars()
            .all()
        )


async def set_qr_expiry_raw(token, when) -> None:
    async with SessionLocal() as db:
        await db.execute(update(QrCode).where(QrCode.token == token).values(expires_at=when))
        await db.commit()


# ---------------------------------------------------------------- QR của hồ sơ


async def test_employee_sees_and_downloads_own_qr(as_emp_a, as_emp_b, world):
    p = await create(as_emp_a, world.company_a.id)
    res = await as_emp_a.get(f"{API}/profiles/{p['id']}/qr")
    assert res.status_code == 200, res.text
    qr = res.json()
    assert qr["current"]["status"] == "ACTIVE"
    assert qr["current"]["public_url"].endswith(f"/card/{qr['current']['token']}")
    assert qr["can_manage"] is False and qr["history"] == []

    png = await as_emp_a.get(f"{API}/profiles/{p['id']}/qr/image?format=png&size=256&download=1")
    assert png.status_code == 200
    assert png.headers["content-type"] == "image/png"
    assert png.content.startswith(b"\x89PNG")
    assert "attachment" in png.headers["content-disposition"]
    assert "qr-A-emp_a.png" in png.headers["content-disposition"]
    svg = await as_emp_a.get(f"{API}/profiles/{p['id']}/qr/image?format=svg")
    assert svg.headers["content-type"].startswith("image/svg+xml")
    assert b"<svg" in svg.content

    # Người khác không thấy QR (404), nhân viên không đổi trạng thái QR (403).
    assert (await as_emp_b.get(f"{API}/profiles/{p['id']}/qr")).status_code == 404
    assert (await as_emp_b.get(f"{API}/profiles/{p['id']}/qr/image")).status_code == 404
    res = await as_emp_a.post(f"{API}/profiles/{p['id']}/qr/suspend", json={})
    assert res.status_code == 403
    assert (await as_emp_a.get(f"{API}/profiles/{p['id']}/qr/scans")).status_code == 403


async def test_qr_lifecycle(as_admin, as_emp_a, anon, world):
    p = await create(as_emp_a, world.company_a.id)
    pid = p["id"]
    token = p["qr"]["token"]

    res = await as_admin.post(f"{API}/profiles/{pid}/qr/suspend", json={"reason": "Kiểm tra"})
    assert res.status_code == 200, res.text
    assert res.json()["current"]["status"] == "SUSPENDED"
    assert res.json()["current"]["status_reason"] == "Kiểm tra"
    assert (await public(anon, token))["state"] == "SUSPENDED"
    # Hồ sơ vẫn ACTIVE: trạng thái QR độc lập với hồ sơ.
    assert (await as_admin.get(f"{API}/profiles/{pid}")).json()["status"] == "ACTIVE"

    res = await as_admin.post(f"{API}/profiles/{pid}/qr/activate")
    assert res.json()["current"]["status"] == "ACTIVE"
    assert (await public(anon, token))["state"] == "ACTIVE"

    res = await as_admin.post(f"{API}/profiles/{pid}/qr/activate")
    assert res.status_code == 409
    assert res.json()["error"]["code"] == "QR_INVALID_TRANSITION"

    # Còn QR hiệu lực ⇒ không cấp QR mới.
    res = await as_admin.post(f"{API}/profiles/{pid}/qr/reissue", json={})
    assert res.status_code == 409
    assert res.json()["error"]["code"] == "QR_STILL_LIVE"

    assert (await as_admin.post(f"{API}/profiles/{pid}/qr/revoke", json={})).status_code == 422
    res = await as_admin.post(f"{API}/profiles/{pid}/qr/revoke", json={"reason": "Mất thẻ"})
    assert res.json()["current"]["status"] == "REVOKED"
    assert (await public(anon, token))["state"] == "REVOKED"
    # REVOKED là trạng thái cuối.
    assert (await as_admin.post(f"{API}/profiles/{pid}/qr/activate")).status_code == 409

    res = await as_admin.post(f"{API}/profiles/{pid}/qr/reissue", json={})
    assert res.status_code == 200, res.text
    body = res.json()
    new_token = body["current"]["token"]
    assert new_token != token and body["current"]["status"] == "ACTIVE"
    assert [h["token"] for h in body["history"]] == [token]
    assert (await public(anon, new_token))["state"] == "ACTIVE"
    assert (await public(anon, token))["state"] == "REVOKED"

    async with SessionLocal() as db:
        actions = (
            await db.execute(
                select(AuditLog.action)
                .where(AuditLog.action.like("qr.%"), AuditLog.company_id == world.company_a.id)
                .order_by(AuditLog.created_at)
            )
        ).scalars()
        assert list(actions) == ["qr.suspend", "qr.activate", "qr.revoke", "qr.reissue"]


async def test_qr_expiry(as_admin, as_emp_a, anon, world):
    p = await create(as_emp_a, world.company_a.id)
    pid, token = p["id"], p["qr"]["token"]
    past = (datetime.now(UTC) - timedelta(days=1)).isoformat()
    res = await as_admin.patch(f"{API}/profiles/{pid}/qr/expiry", json={"expires_at": past})
    assert res.status_code == 422
    assert res.json()["error"]["code"] == "QR_EXPIRY_IN_PAST"

    future = (datetime.now(UTC) + timedelta(days=30)).isoformat()
    res = await as_admin.patch(f"{API}/profiles/{pid}/qr/expiry", json={"expires_at": future})
    assert res.status_code == 200 and res.json()["current"]["expires_at"]

    # X10: quá hạn nhưng job chưa chạy ⇒ trang công khai vẫn chặn.
    await set_qr_expiry_raw(token, datetime.now(UTC) - timedelta(minutes=1))
    assert (await public(anon, token))["state"] == "EXPIRED"
    detail = (await as_admin.get(f"{API}/profiles/{pid}")).json()
    assert detail["qr"]["status"] == "EXPIRED"
    lst = await as_admin.get(
        f"{API}/qr?status=EXPIRED", headers={"X-Company-Id": str(world.company_a.id)}
    )
    assert [i["token"] for i in lst.json()["items"]] == [token]
    assert (await as_admin.post(f"{API}/profiles/{pid}/qr/activate")).status_code == 422

    # Job worker ghi nhận EXPIRED.
    assert await expire_qr_codes() >= 1
    async with SessionLocal() as db:
        assert await db.scalar(select(QrCode.status).where(QrCode.token == token)) == "EXPIRED"

    # Gia hạn ⇒ hoạt động lại, giữ nguyên token đã in.
    res = await as_admin.patch(f"{API}/profiles/{pid}/qr/expiry", json={"expires_at": None})
    assert res.json()["current"]["status"] == "ACTIVE"
    assert res.json()["current"]["token"] == token
    assert (await public(anon, token))["state"] == "ACTIVE"


async def test_qr_list(as_admin, as_emp_a, as_emp_ab, anon, world):
    pa = await create(as_emp_a, world.company_a.id)
    pab = await create(as_emp_ab, world.company_a.id)
    await create(as_emp_ab, world.company_b.id)
    await public(anon, pa["qr"]["token"])
    await as_admin.post(f"{API}/profiles/{pab['id']}/qr/suspend", json={})

    headers = {"X-Company-Id": str(world.company_a.id)}
    res = await as_admin.get(f"{API}/qr", headers=headers)
    assert res.status_code == 200, res.text
    items = {i["profile_id"]: i for i in res.json()["items"]}
    assert set(items) == {pa["id"], pab["id"]}  # không lẫn công ty B
    assert items[pa["id"]]["scan_count"] == 1
    assert items[pa["id"]]["employee_code"] == "A-emp_a"
    res = await as_admin.get(f"{API}/qr?status=SUSPENDED", headers=headers)
    assert [i["profile_id"] for i in res.json()["items"]] == [pab["id"]]
    res = await as_admin.get(f"{API}/qr?q=emp_a-{world.sfx}", headers=headers)
    assert [i["profile_id"] for i in res.json()["items"]] == [pa["id"]]
    assert (await as_admin.get(f"{API}/qr")).status_code == 422  # thiếu X-Company-Id


# ---------------------------------------------------------------- trang công khai


async def test_public_card_shows_only_public_fields(as_admin, as_emp_a, anon, world):
    await set_field(as_admin, world.company_a.id, "website", visible_on_public_page=False)
    p = await create(
        as_emp_a,
        world.company_a.id,
        contact={
            "phone": "0901 234 567",
            "work_email": "a@congty.vn",
            "website": "https://a.vn",
            "zalo": "0901234567",
        },
        visibility={"zalo": {"card": True, "public": False}},
    )
    data = await public(anon, p["qr"]["token"])
    assert data["state"] == "ACTIVE"
    card = data["card"]
    assert card["full_name"] == "Nguyễn Văn A"
    assert card["display_name"] == "Anh A"
    assert card["position_name"] == "Chuyên viên"
    assert card["department_name"] == "Kinh doanh"
    assert card["company"]["name"] == world.company_a.name
    keys = [f["key"] for f in card["fields"]]
    assert "phone" in keys and "work_email" in keys and "office_address" in keys
    assert "website" not in keys  # công ty tắt hiển thị trên trang QR
    assert "zalo" not in keys  # nhân viên tắt
    assert "employee_code" not in keys  # dữ liệu nội bộ
    assert "full_name" not in keys  # đã ở phần đầu trang
    phone = next(f for f in card["fields"] if f["key"] == "phone")
    assert phone["label"]["vi"] == "Điện thoại" and phone["label"]["en"] == "Phone"
    # Không lộ UUID nội bộ.
    raw = str(data)
    for secret in (p["id"], p["user_id"], p["company_id"], p["qr"]["id"]):
        assert secret not in raw

    # Lượt quét: IP, user agent, referer.
    scans = await scans_of(p["qr"]["token"])
    assert len(scans) == 1
    assert str(scans[0].ip_address) == "203.0.113.7"
    assert scans[0].user_agent == "Zalo/1.0"
    assert scans[0].referer == "https://zalo.me/"
    assert scans[0].outcome == "SHOWN"
    # Tải lại khi đổi ngôn ngữ (track=false) không tính lượt quét.
    res = await anon.get(f"{API}/public/cards/{p['qr']['token']}?track=false")
    assert res.json()["state"] == "ACTIVE"
    assert len(await scans_of(p["qr"]["token"])) == 1


async def test_public_card_unavailable_and_not_found(as_admin, as_emp_a, anon, world):
    p = await create(as_emp_a, world.company_a.id)
    token = p["qr"]["token"]
    assert (await public(anon, "khong-ton-tai"))["state"] == "NOT_FOUND"
    assert (await public(anon, "x" * 100))["state"] == "NOT_FOUND"

    await as_admin.patch(f"{API}/profiles/{p['id']}/settings", json={"is_public": False})
    assert (await public(anon, token))["state"] == "UNAVAILABLE"
    await as_admin.patch(f"{API}/profiles/{p['id']}/settings", json={"is_public": True})
    await as_admin.patch(f"{API}/profiles/{p['id']}/status", json={"status": "ARCHIVED"})
    data = await public(anon, token)
    assert data["state"] == "UNAVAILABLE" and data["card"] is None
    outcomes = [s.outcome for s in await scans_of(token)]
    assert outcomes == ["BLOCKED", "BLOCKED"]
    assert (await anon.get(f"{API}/public/cards/{token}/vcard")).status_code == 404


async def test_vcard(as_emp_a, anon, world):
    p = await create(
        as_emp_a,
        world.company_a.id,
        personal={"full_name": "Nguyễn Văn An"},
        extra={"bio": "Tư vấn; bán hàng, hỗ trợ\nkhách"},
    )
    token = p["qr"]["token"]
    res = await anon.get(f"{API}/public/cards/{token}/vcard")
    assert res.status_code == 200, res.text
    assert res.headers["content-type"].startswith("text/vcard")
    assert 'filename="Nguyen-Van-An.vcf"' in res.headers["content-disposition"]
    body = res.text
    assert body.startswith("BEGIN:VCARD\r\nVERSION:3.0\r\n")
    assert "N:Nguyễn Văn;An;;;" in body
    assert "FN:Nguyễn Văn An" in body
    assert "TEL;TYPE=CELL,VOICE:0901 234 567" in body
    assert "EMAIL;TYPE=INTERNET,WORK:a@congty.vn" in body
    assert "TITLE:Chuyên viên" in body
    assert "NOTE:Tư vấn\\; bán hàng\\, hỗ trợ\\nkhách" in body
    assert f"/card/{token}" in body
    for line in body.split("\r\n"):
        assert len(line.encode()) <= 75
    # Tải vCard không tính là lượt quét.
    assert await scans_of(token) == []


# ---------------------------------------------------------------- lượt quét + IP


async def test_scan_stats_and_ip_retention(as_admin, as_emp_a, anon, world):
    p = await create(as_emp_a, world.company_a.id)
    token = p["qr"]["token"]
    await public(anon, token, ip="198.51.100.1")
    await public(anon, token, ip="198.51.100.2")
    await public(anon, token, ip="198.51.100.2")

    res = await as_admin.get(f"{API}/profiles/{p['id']}/qr/scans")
    assert res.status_code == 200, res.text
    s = res.json()
    assert s["total"] == 3 and s["last_30_days"] == 3 and s["unique_ips_30_days"] == 2
    assert s["by_outcome"] == {"SHOWN": 3}
    assert len(s["by_day"]) == 30 and s["by_day"][-1]["count"] == 3
    assert s["items"][0]["ip_address"] == "198.51.100.2"
    assert s["ip_retention_months"] == 12

    # Lượt quét cũ hơn 12 tháng: job gỡ IP nhưng vẫn giữ lượt để đếm.
    async with SessionLocal() as db:
        qr_id = await db.scalar(select(QrCode.id).where(QrCode.token == token))
        await db.execute(
            text(
                "INSERT INTO qr_scans (qr_code_id, company_id, scanned_at, ip_address, outcome) "
                "VALUES (:q, :c, now() - interval '13 months', '192.0.2.9', 'SHOWN'),"
                "       (:q, :c, now() - interval '11 months', '192.0.2.10', 'SHOWN')"
            ),
            {"q": qr_id, "c": world.company_a.id},
        )
        await db.commit()
    assert await purge_old_scan_ips() >= 1
    ips = {str(s.ip_address) if s.ip_address else None for s in await scans_of(token)}
    assert "192.0.2.9" not in ips and None in ips and "192.0.2.10" in ips
    assert (await as_admin.get(f"{API}/profiles/{p['id']}/qr/scans")).json()["total"] == 5


async def test_ip_retention_follows_system_setting(as_admin, as_emp_a, anon, world, clean_settings):
    p = await create(as_emp_a, world.company_a.id)
    token = p["qr"]["token"]
    async with SessionLocal() as db:
        qr_id = await db.scalar(select(QrCode.id).where(QrCode.token == token))
        await db.execute(
            text(
                "INSERT INTO qr_scans (qr_code_id, company_id, scanned_at, ip_address, outcome) "
                "VALUES (:q, :c, now() - interval '4 months', '192.0.2.20', 'SHOWN')"
            ),
            {"q": qr_id, "c": world.company_a.id},
        )
        await db.commit()
    await purge_old_scan_ips()
    assert str((await scans_of(token))[0].ip_address) == "192.0.2.20"
    res = await as_admin.patch(f"{API}/system/settings", json={"qr_scan_ip_retention_months": 3})
    assert res.status_code == 200, res.text
    await purge_old_scan_ips()
    assert (await scans_of(token))[0].ip_address is None


# ---------------------------------------------------------------- nghỉ việc


async def test_offboard_only_affects_one_company(as_admin, as_emp_ab, anon, world, clean_settings):
    await as_admin.patch(
        f"{API}/system/settings", json={"left_company_message": "Vui lòng liên hệ tổng đài."}
    )
    pa = await create(as_emp_ab, world.company_a.id)
    pb = await create(as_emp_ab, world.company_b.id)
    m_a = world.memberships[("emp_ab", "A")]
    until = (datetime.now(UTC) + timedelta(days=60)).isoformat()
    url = f"{API}/companies/{world.company_a.id}/members/{m_a.id}/offboard"

    bad = {
        "actions": ["QR_REVOKE", "SHOW_LEFT_NOTICE"],
        "reason": "Nghỉ việc",
        "effective_date": "2026-12-31",
    }
    res = await as_admin.post(url, json=bad)
    assert res.status_code == 422
    assert res.json()["error"]["code"] == "OFFBOARD_CONFLICTING_ACTIONS"
    bad["actions"] = ["QR_EXPIRE_ON"]
    res = await as_admin.post(url, json=bad)
    assert res.json()["error"]["code"] == "OFFBOARD_EXPIRY_REQUIRED"
    bad["actions"] = []
    res = await as_admin.post(url, json=bad)
    assert res.json()["error"]["code"] == "OFFBOARD_ACTION_REQUIRED"
    assert (await as_emp_ab.post(url, json=bad)).status_code == 403

    body = {
        "actions": ["SHOW_LEFT_NOTICE", "QR_EXPIRE_ON", "REVOKE_EDIT"],
        "reason": "Chuyển công tác",
        "effective_date": "2026-12-31",
        "qr_expires_at": until,
    }
    res = await as_admin.post(url, json=body)
    assert res.status_code == 200, res.text
    out = res.json()
    assert out["member"]["employment_status"] == "TERMINATED"
    assert out["member"]["end_date"] == "2026-12-31"
    assert out["public_mode"] == "LEFT_COMPANY" and out["employee_can_edit"] is False
    assert out["qr_status"] == "ACTIVE" and out["qr_expires_at"]
    assert {a["action"] for a in out["actions"]} == set(body["actions"])
    assert all(a["reason"] == "Chuyển công tác" for a in out["actions"])
    assert out["actions"][0]["actor_name"] == world.admin.full_name

    # Công ty A: trang thông báo đã nghỉ; công ty B: giữ nguyên.
    a = await public(anon, pa["qr"]["token"])
    assert a["state"] == "LEFT_COMPANY" and a["card"] is None
    assert a["notice"]["full_name"] == "Nguyễn Văn A"
    assert a["notice"]["company_name"] == world.company_a.name
    assert a["notice"]["message"] == "Vui lòng liên hệ tổng đài."
    assert (await scans_of(pa["qr"]["token"]))[-1].outcome == "LEFT_NOTICE"
    b = await public(anon, pb["qr"]["token"])
    assert b["state"] == "ACTIVE"
    detail_b = (await as_emp_ab.get(f"{API}/profiles/{pb['id']}")).json()
    assert detail_b["can_edit"] is True and detail_b["public_mode"] == "NORMAL"
    async with SessionLocal() as db:
        m_b = await db.get(Membership, world.memberships[("emp_ab", "B")].id)
        assert m_b.employment_status == "ACTIVE"
        n = await db.scalar(
            select(text("count(*)"))
            .select_from(OffboardingAction)
            .where(OffboardingAction.membership_id == m_a.id)
        )
        assert n == 3
        log = await db.scalar(
            select(AuditLog).where(
                AuditLog.action == "member.offboard", AuditLog.entity_id == m_a.id
            )
        )
        assert log.new_data["reason"] == "Chuyển công tác"
        assert log.old_data["public_mode"] == "NORMAL"

    # Nhân viên không sửa được hồ sơ công ty A nữa nhưng vẫn xem được.
    detail_a = await as_emp_ab.get(f"{API}/profiles/{pa['id']}")
    assert detail_a.status_code == 200 and detail_a.json()["can_edit"] is False

    # Đã nghỉ ⇒ không xử lý lại.
    res = await as_admin.post(url, json=body)
    assert res.status_code == 409
    assert res.json()["error"]["code"] == "MEMBER_ALREADY_TERMINATED"
    hist = await as_admin.get(f"{API}/companies/{world.company_a.id}/members/{m_a.id}/offboarding")
    assert len(hist.json()) == 3

    # X7: quay lại làm việc ⇒ bỏ trang "đã nghỉ việc".
    res = await as_admin.patch(
        f"{API}/companies/{world.company_a.id}/members/{m_a.id}",
        json={"employment_status": "ACTIVE", "end_date": None},
    )
    assert res.status_code == 200, res.text
    assert (await public(anon, pa["qr"]["token"]))["state"] == "ACTIVE"


async def test_offboard_revoke_and_archive(as_admin, as_emp_a, anon, world):
    p = await create(as_emp_a, world.company_a.id)
    m = world.memberships[("emp_a", "A")]
    res = await as_admin.post(
        f"{API}/companies/{world.company_a.id}/members/{m.id}/offboard",
        json={
            "actions": ["QR_REVOKE", "ARCHIVE_PROFILE"],
            "reason": "Nghỉ việc",
            "effective_date": "2026-12-20",
        },
    )
    assert res.status_code == 200, res.text
    assert res.json()["qr_status"] == "REVOKED"
    assert res.json()["profile_status"] == "ARCHIVED"
    assert (await public(anon, p["qr"]["token"]))["state"] == "REVOKED"
    # Nhân viên mất quyền vào công ty A; hồ sơ không bị xóa.
    res = await as_emp_a.get(f"{API}/me/profiles")
    assert [x["id"] for x in res.json()] == [p["id"]]


async def test_patch_terminated_requires_offboard_when_profile(as_admin, as_emp_a, world):
    await create(as_emp_a, world.company_a.id)
    m = world.memberships[("emp_a", "A")]
    res = await as_admin.patch(
        f"{API}/companies/{world.company_a.id}/members/{m.id}",
        json={"employment_status": "TERMINATED"},
    )
    assert res.status_code == 422
    assert res.json()["error"]["code"] == "OFFBOARD_REQUIRED"


async def test_offboard_member_without_profile(as_admin, world):
    m = world.memberships[("emp_b", "B")]
    url = f"{API}/companies/{world.company_b.id}/members/{m.id}/offboard"
    body = {"actions": ["QR_REVOKE"], "reason": "Nghỉ", "effective_date": "2026-12-20"}
    res = await as_admin.post(url, json=body)
    assert res.json()["error"]["code"] == "OFFBOARD_NO_PROFILE"
    body["actions"] = []
    res = await as_admin.post(url, json=body)
    assert res.status_code == 200 and res.json()["profile_id"] is None
    # Sai công ty ⇒ 404.
    res = await as_admin.post(
        f"{API}/companies/{world.company_a.id}/members/{m.id}/offboard", json=body
    )
    assert res.status_code == 404


# ---------------------------------------------------------------- cài đặt hệ thống


async def test_system_settings(as_admin, as_emp_a, anon, world, clean_settings):
    res = await as_admin.get(f"{API}/system/settings")
    assert res.status_code == 200, res.text
    s = res.json()
    assert s["values"]["qr_scan_ip_retention_months"] == 12
    assert s["values"]["public_base_url"] == "http://localhost"
    assert (await as_emp_a.get(f"{API}/system/settings")).status_code == 403
    assert (await as_emp_a.patch(f"{API}/system/settings", json={})).status_code == 403

    res = await as_admin.patch(f"{API}/system/settings", json={"public_base_url": "ftp://x"})
    assert res.status_code == 422
    res = await as_admin.patch(f"{API}/system/settings", json={"qr_scan_ip_retention_months": 0})
    assert res.status_code == 422

    res = await as_admin.patch(
        f"{API}/system/settings",
        json={
            "public_base_url": "https://card.congty.vn/",
            "support_contact": "  1900 1234 ",
            "max_upload_mb": 1,
        },
    )
    assert res.status_code == 200, res.text
    v = res.json()["values"]
    assert v["public_base_url"] == "https://card.congty.vn"
    assert v["support_contact"] == "1900 1234"
    assert res.json()["defaults"]["public_base_url"] == "http://localhost"

    p = await create(as_emp_a, world.company_a.id)
    qr = (await as_emp_a.get(f"{API}/profiles/{p['id']}/qr")).json()["current"]
    assert qr["public_url"] == f"https://card.congty.vn/card/{qr['token']}"
    await as_admin.post(f"{API}/profiles/{p['id']}/qr/suspend", json={})
    assert (await public(anon, qr["token"]))["support_contact"] == "1900 1234"

    # Giới hạn upload lấy từ cài đặt.
    big = b"\x89PNG\r\n\x1a\n" + b"0" * (1024 * 1024 + 10)
    res = await as_emp_a.post(f"{API}/uploads/images", files={"file": ("a.png", big, "image/png")})
    assert res.status_code == 422 and res.json()["error"]["details"]["max_mb"] == 1

    # Bỏ trống trường tùy chọn ⇒ về mặc định.
    res = await as_admin.patch(f"{API}/system/settings", json={"support_contact": ""})
    assert res.json()["values"]["support_contact"] is None
    async with SessionLocal() as db:
        n = await db.scalar(
            select(text("count(*)"))
            .select_from(AuditLog)
            .where(AuditLog.action == "system.settings")
        )
        assert n >= 2
