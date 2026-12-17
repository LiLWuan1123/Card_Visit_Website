"""Đợt 6: thư viện mẫu, version mẫu, chọn mẫu / đổi mẫu (QR giữ nguyên), xem trước 2 mặt,
xuất PDF 90×54 mm (từng người, hàng loạt, lịch sử), báo cáo."""

import asyncio
import io
import uuid

import pytest
from sqlalchemy import delete, select

from app.db.models import Membership, Permission, QrCode, Role, RolePermission
from app.db.session import SessionLocal
from app.rendering.card import PrintSpec
from tests.factories import login, suffix
from tests.test_profiles import create

API = "/api/v1"
MM_TO_PT = 72 / 25.4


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


_chromium_ok: bool | None = None


@pytest.fixture
async def chromium():
    """Bỏ qua test cần Chromium khi môi trường chưa cài (đặt PDF_CHROMIUM_PATH nếu cần)."""
    global _chromium_ok
    if _chromium_ok is None:
        from app.rendering.pdf import PdfRenderError, html_to_pdf

        try:
            await asyncio.wait_for(html_to_pdf(["<p>x</p>"], PrintSpec()), 60)
            _chromium_ok = True
        except (PdfRenderError, TimeoutError):
            _chromium_ok = False
    if not _chromium_ok:
        pytest.skip("Chromium (Playwright) không khả dụng")


async def available(client, company_id) -> list[dict]:
    res = await client.get(f"{API}/companies/{company_id}/templates")
    assert res.status_code == 200, res.text
    return res.json()


async def new_template(admin, *, scope="COMPANY", company_id=None, base="CORPORATE_BLUE", **kw):
    templates = (await admin.get(f"{API}/templates", params={"scope": "SYSTEM"})).json()
    base_id = next(t["id"] for t in templates if t["code"] == base)
    body = {
        "scope": scope,
        "company_id": str(company_id) if company_id else None,
        "code": f"T{suffix()}",
        "name": f"Mẫu {suffix()}",
        "base_template_id": base_id,
        **kw,
    }
    res = await admin.post(f"{API}/templates", json=body)
    assert res.status_code == 201, res.text
    return res.json()


async def publish(admin, t, *, apply=False) -> dict:
    res = await admin.post(
        f"{API}/templates/{t['id']}/versions/{t['draft_version']['id']}/publish",
        json={"apply_to_profiles": apply},
    )
    assert res.status_code == 200, res.text
    return res.json()


# ------------------------------------------------------------------ thư viện mẫu


async def test_concept_templates_seeded_and_available(as_emp_a, as_admin, world):
    items = await available(as_emp_a, world.company_a.id)
    codes = {i["code"] for i in items}
    assert {"LUXURY_BLACK_GOLD", "CORPORATE_BLUE", "MINIMAL_WHITE", "MODERN_GREEN"} <= codes
    assert sum(i["is_default"] for i in items) == 1
    detail = (await as_admin.get(f"{API}/templates/{items[0]['template_id']}")).json()
    assert detail["status"] == "ACTIVE"
    assert detail["versions"][0]["published_at"] is not None
    # Nhân viên không quản lý thư viện mẫu, không xem mẫu công ty khác.
    assert (await as_emp_a.get(f"{API}/templates")).status_code == 403
    res = await as_emp_a.get(f"{API}/companies/{world.company_b.id}/templates")
    assert res.status_code == 404


async def test_company_template_draft_publish_versioning(as_admin, as_emp_a, as_emp_b, world):
    t = await new_template(as_admin, company_id=world.company_a.id)
    assert t["status"] == "DRAFT" and t["current_version"] is None
    assert t["draft_version"]["version_number"] == 1
    # Chưa phát hành ⇒ chưa dùng được.
    assert t["id"] not in {i["template_id"] for i in await available(as_emp_a, world.company_a.id)}

    vid = t["draft_version"]["id"]
    cfg = t["versions"][0]["config"]
    cfg["front"]["accent_color"] = "#123456"
    res = await as_admin.put(f"{API}/templates/{t['id']}/versions/{vid}", json={"config": cfg})
    assert res.status_code == 200, res.text
    # Cấu hình không hợp lệ: QR quá nhỏ, màu QR thiếu tương phản, khóa lạ.
    for bad in (
        {**cfg, "qr": {**cfg["qr"], "size_mm": 10}},
        {**cfg, "qr": {**cfg["qr"], "dark_color": "#DDDDDD", "light_color": "#FFFFFF"}},
        {**cfg, "front": {**cfg["front"], "html": "<script>"}},
        {**cfg, "front": {**cfg["front"], "background": "red;}"}},
    ):
        res = await as_admin.put(f"{API}/templates/{t['id']}/versions/{vid}", json={"config": bad})
        assert res.status_code == 422, bad

    t = await publish(as_admin, t)
    assert t["status"] == "ACTIVE" and t["current_version"]["version_number"] == 1
    assert t["versions"][0]["config"]["front"]["accent_color"] == "#123456"
    # Mẫu riêng: chỉ công ty A thấy.
    assert t["id"] in {i["template_id"] for i in await available(as_emp_a, world.company_a.id)}
    assert t["id"] not in {i["template_id"] for i in await available(as_emp_b, world.company_b.id)}

    # Version đã phát hành bất biến; mỗi mẫu tối đa 1 nháp.
    res = await as_admin.put(f"{API}/templates/{t['id']}/versions/{vid}", json={"config": cfg})
    assert res.status_code == 422 and res.json()["error"]["code"] == "TEMPLATE_VERSION_PUBLISHED"
    res = await as_admin.post(f"{API}/templates/{t['id']}/versions", json={})
    assert res.status_code == 201
    assert res.json()["draft_version"]["version_number"] == 2
    res = await as_admin.post(f"{API}/templates/{t['id']}/versions", json={})
    assert res.status_code == 409 and res.json()["error"]["code"] == "TEMPLATE_DRAFT_EXISTS"
    # Bỏ nháp.
    draft_id = (await as_admin.get(f"{API}/templates/{t['id']}")).json()["draft_version"]["id"]
    d2 = await as_admin.delete(f"{API}/templates/{t['id']}/versions/{draft_id}")
    assert d2.status_code == 200 and d2.json()["draft_version"] is None

    # Mã trùng trong cùng phạm vi.
    res = await as_admin.post(
        f"{API}/templates",
        json={
            "scope": "COMPANY",
            "company_id": str(world.company_a.id),
            "code": t["code"],
            "name": "x",
        },
    )
    assert res.status_code == 409


async def test_system_template_grants_and_default(as_admin, as_emp_a, as_emp_b, world):
    t = await new_template(as_admin, scope="SYSTEM", available_to_all=False, base="MODERN_GREEN")
    t = await publish(as_admin, t)
    assert t["id"] not in {i["template_id"] for i in await available(as_emp_a, world.company_a.id)}
    res = await as_admin.put(
        f"{API}/templates/{t['id']}/grants", json={"company_ids": [str(world.company_b.id)]}
    )
    assert res.status_code == 200 and res.json()["granted_company_ids"] == [str(world.company_b.id)]
    assert t["id"] in {i["template_id"] for i in await available(as_emp_b, world.company_b.id)}
    assert t["id"] not in {i["template_id"] for i in await available(as_emp_a, world.company_a.id)}

    # Mẫu mặc định: chỉ đặt được mẫu công ty được dùng.
    res = await as_admin.put(
        f"{API}/companies/{world.company_a.id}/default-template", json={"template_id": t["id"]}
    )
    assert res.status_code == 422 and res.json()["error"]["code"] == "TEMPLATE_NOT_AVAILABLE"
    res = await as_admin.put(
        f"{API}/companies/{world.company_b.id}/default-template", json={"template_id": t["id"]}
    )
    assert res.status_code == 200
    assert [i["template_id"] for i in res.json() if i["is_default"]] == [t["id"]]
    # Nhân viên không đặt mặc định.
    res = await as_emp_b.put(
        f"{API}/companies/{world.company_b.id}/default-template", json={"template_id": None}
    )
    assert res.status_code == 403

    # Ngừng dùng ⇒ không còn trong danh sách.
    res = await as_admin.patch(f"{API}/templates/{t['id']}", json={"status": "RETIRED"})
    assert res.status_code == 200
    assert t["id"] not in {i["template_id"] for i in await available(as_emp_b, world.company_b.id)}


# ------------------------------------------------------------------ chọn / đổi mẫu


async def test_profile_template_choice_and_change_keeps_qr(as_admin, as_emp_a, world):
    items = await available(as_emp_a, world.company_a.id)
    default = next(i for i in items if i["is_default"])
    other = next(i for i in items if not i["is_default"])

    # Không chọn ⇒ mẫu mặc định công ty.
    p = await create(as_emp_a, world.company_a.id)
    assert p["template"]["version_id"] == default["version_id"]
    assert p["current_version"]["template_version_id"] == default["version_id"]
    assert p["can_change_template"] is True
    token = p["qr"]["token"]

    res = await as_emp_a.put(
        f"{API}/profiles/{p['id']}/template",
        json={"lock_version": p["lock_version"], "template_version_id": other["version_id"]},
    )
    assert res.status_code == 200, res.text
    p2 = res.json()
    assert p2["template"]["template_id"] == other["template_id"]
    assert p2["version_number"] == p["version_number"] + 1
    assert p2["current_version"]["source"] == "TEMPLATE_CHANGE"
    assert p2["current_version"]["data"] == p["current_version"]["data"]
    # Đổi mẫu không tạo QR mới.
    assert p2["qr"]["token"] == token
    async with SessionLocal() as db:
        n = len(
            (await db.scalars(select(QrCode).where(QrCode.profile_id == uuid.UUID(p["id"])))).all()
        )
    assert n == 1

    # Chọn lại đúng mẫu đang dùng ⇒ không có thay đổi.
    res = await as_emp_a.put(
        f"{API}/profiles/{p['id']}/template",
        json={"lock_version": p2["lock_version"], "template_version_id": other["version_id"]},
    )
    assert res.status_code == 422
    # lock_version cũ ⇒ 409.
    res = await as_emp_a.put(
        f"{API}/profiles/{p['id']}/template",
        json={"lock_version": p["lock_version"], "template_version_id": default["version_id"]},
    )
    assert res.status_code == 409

    # Đổi mẫu cùng lúc khi sửa hồ sơ, dữ liệu không đổi ⇒ TEMPLATE_CHANGE.
    data = p2["current_version"]["data"]
    res = await as_emp_a.put(
        f"{API}/profiles/{p['id']}",
        json={
            "lock_version": p2["lock_version"],
            "template_version_id": default["version_id"],
            "data": {k: data.get(k) or {} for k in ("personal", "contact", "extra", "visibility")},
        },
    )
    assert res.status_code == 200, res.text
    assert res.json()["current_version"]["source"] == "TEMPLATE_CHANGE"


async def test_cannot_pick_template_of_other_company_or_unpublished(as_admin, as_emp_b, world):
    t_a = await publish(as_admin, await new_template(as_admin, company_id=world.company_a.id))
    draft_b = await new_template(as_admin, company_id=world.company_b.id)
    for vid in (t_a["current_version"]["id"], draft_b["draft_version"]["id"], str(uuid.uuid4())):
        res = await as_emp_b.post(
            f"{API}/profiles",
            json={
                "company_id": str(world.company_b.id),
                "template_version_id": vid,
                "data": {"personal": {"full_name": "B"}},
            },
        )
        assert res.status_code == 422, vid
        assert res.json()["error"]["code"] == "TEMPLATE_NOT_AVAILABLE"


async def test_new_template_version_does_not_change_profiles_unless_applied(
    as_admin, as_emp_a, world
):
    t = await publish(as_admin, await new_template(as_admin, company_id=world.company_a.id))
    v1 = t["current_version"]["id"]
    p = await create(as_emp_a, world.company_a.id)
    if p["template"]["version_id"] != v1:
        res = await as_emp_a.put(
            f"{API}/profiles/{p['id']}/template",
            json={"lock_version": p["lock_version"], "template_version_id": v1},
        )
        assert res.status_code == 200

    t = (await as_admin.post(f"{API}/templates/{t['id']}/versions", json={})).json()
    t = await publish(as_admin, t)
    v2 = t["current_version"]["id"]
    p = (await as_emp_a.get(f"{API}/profiles/{p['id']}")).json()
    # X5: hồ sơ giữ version cũ, được báo có version mới.
    assert p["template"]["version_id"] == v1
    assert p["template"]["latest_version_id"] == v2
    # Version cũ không còn chọn mới được, nhưng hồ sơ đang dùng vẫn giữ được.
    res = await as_admin.post(
        f"{API}/templates/preview",
        json={"profile_id": p["id"], "template_version_ids": [v1]},
    )
    assert res.status_code == 200

    # Áp dụng cho hồ sơ khi phát hành version 3.
    t = (await as_admin.post(f"{API}/templates/{t['id']}/versions", json={})).json()
    t = await publish(as_admin, t, apply=True)
    p = (await as_emp_a.get(f"{API}/profiles/{p['id']}")).json()
    assert p["template"]["version_id"] == t["current_version"]["id"]
    assert p["current_version"]["source"] == "TEMPLATE_CHANGE"
    assert t["profile_count"] == 1


# ------------------------------------------------------------------ xem trước


async def test_preview_two_sides_escapes_and_access(as_admin, as_emp_a, as_emp_b, world):
    items = await available(as_emp_a, world.company_a.id)
    res = await as_emp_a.post(
        f"{API}/templates/preview",
        json={
            "company_id": str(world.company_a.id),
            "template_version_ids": [i["version_id"] for i in items[:2]],
            "data": {
                "personal": {"full_name": "<script>alert(1)</script> Trần Thị Bích"},
                "contact": {"phone": "0909 000 111", "work_email": "b@a.vn"},
            },
        },
    )
    assert res.status_code == 200, res.text
    body = res.json()
    assert len(body["items"]) == 2
    front = body["items"][0]["front_html"]
    assert "Trần Thị Bích" in front and "<script>alert" not in front
    assert "&lt;script&gt;" in front
    assert "90mm" in front or "width:90" in front
    # Nhóm business lấy từ tổ chức (phòng ban của nhân viên A).
    combined = front + body["items"][0]["back_html"]
    assert "Kinh doanh" in combined
    assert "QR_SAMPLE" in body["items"][0]["warnings"]
    # QR (SVG) nằm ở mặt sau theo cấu hình mẫu concept.
    assert "<svg viewBox" in body["items"][0]["back_html"]

    # Nhân viên: không xem trước bằng cấu hình tùy ý, không xem công ty khác / hồ sơ người khác.
    res = await as_emp_a.post(f"{API}/templates/preview", json={"config": {}})
    assert res.status_code == 403
    res = await as_emp_b.post(
        f"{API}/templates/preview", json={"company_id": str(world.company_a.id)}
    )
    assert res.status_code == 404
    p = await create(as_emp_a, world.company_a.id)
    res = await as_emp_b.post(f"{API}/templates/preview", json={"profile_id": p["id"]})
    assert res.status_code == 404
    # Hồ sơ đã có QR ⇒ xem trước dùng QR thật, không cảnh báo QR mẫu.
    res = await as_emp_a.post(f"{API}/templates/preview", json={"profile_id": p["id"]})
    assert res.status_code == 200
    assert res.json()["items"][0]["warnings"] == []

    # Super Admin: trình sửa mẫu xem trước cấu hình chưa lưu, có đường dẫn vùng an toàn + bleed.
    res = await as_admin.post(
        f"{API}/templates/preview",
        json={"config": {"front": {"layout": "split"}}, "guides": True, "bleed_mm": 2},
    )
    assert res.status_code == 200
    html = res.json()["items"][0]["front_html"]
    assert "safe-guide" in html and "94mm" in html


# ------------------------------------------------------------------ in / xuất PDF


async def _profiles_for_export(as_admin, make_client, world):
    """3 nhân viên A có hồ sơ (1 QR tạm khóa) + 1 nhân viên A chưa có hồ sơ."""
    from tests.factories import PASSWORD, create_user

    async with SessionLocal() as db:
        role = await db.scalar(select(Role).where(Role.code == "EMPLOYEE"))
    tag = suffix()
    profiles = []
    for i in range(4):
        u = await create_user(f"in{i}-{tag}@test.vn", full_name=f"Người in {i} {tag}")
        async with SessionLocal() as db:
            db.add(
                Membership(
                    user_id=u.id,
                    company_id=world.company_a.id,
                    role_id=role.id,
                    department_id=world.dept_a.id,
                    employee_code=f"IN{i}-{tag}",
                )
            )
            await db.commit()
        if i == 3:
            continue
        c = make_client()
        c.headers.update(await login(c, u.email, PASSWORD))
        profiles.append(
            await create(c, world.company_a.id, personal={"full_name": f"Người in {i} {tag}"})
        )
    res = await as_admin.post(f"{API}/profiles/{profiles[2]['id']}/qr/suspend", json={})
    assert res.status_code == 200, res.text
    return profiles, tag


async def test_export_check_reasons_and_batch_pdf(as_admin, as_emp_a, make_client, world, chromium):
    from pypdf import PdfReader

    profiles, tag = await _profiles_for_export(as_admin, make_client, world)
    res = await as_admin.post(
        f"{API}/exports/cards/check",
        json={
            "company_id": str(world.company_a.id),
            "department_ids": [str(world.dept_a.id)],
            "q": tag,
        },
    )
    assert res.status_code == 200, res.text
    check = res.json()
    by_name = {i["full_name"]: i for i in check["items"]}
    assert by_name[f"Người in 0 {tag}"]["eligible"] and by_name[f"Người in 1 {tag}"]["eligible"]
    assert by_name[f"Người in 2 {tag}"]["reasons"] == ["QR_NOT_ACTIVE"]
    assert by_name[f"Người in 3 {tag}"]["reasons"] == ["NO_PROFILE"]
    assert check["eligible_count"] == 2 and check["ineligible_count"] == 2

    # Nhân viên không in hàng loạt.
    assert (
        await as_emp_a.post(
            f"{API}/exports/cards/check", json={"company_id": str(world.company_a.id)}
        )
    ).status_code == 403

    res = await as_admin.post(
        f"{API}/exports/cards",
        json={
            "company_id": str(world.company_a.id),
            "profile_ids": [p["id"] for p in profiles],
            "print_settings": {"bleed_mm": 2, "crop_marks": False},
            "filters": {"department_ids": [str(world.dept_a.id)]},
        },
    )
    assert res.status_code == 201, res.text
    export = res.json()
    assert export["export_type"] == "BATCH"
    assert export["status"] == "DONE", export
    assert (export["success_records"], export["skipped_records"], export["failed_records"]) == (
        2,
        1,
        0,
    )
    statuses = {i["full_name"]: (i["status"], i["error_code"]) for i in export["items"]}
    assert statuses[f"Người in 2 {tag}"] == ("SKIPPED", "QR_NOT_ACTIVE")
    assert all(i["version_number"] == 1 for i in export["items"])

    res = await as_admin.get(f"{API}/exports/{export['id']}/download")
    assert res.status_code == 200 and res.headers["content-type"] == "application/pdf"
    assert "attachment" in res.headers["content-disposition"]
    reader = PdfReader(io.BytesIO(res.content))
    # 2 người × 2 mặt; khổ 94×58 mm (90×54 + bleed 2 mm mỗi cạnh).
    assert len(reader.pages) == 4
    box = reader.pages[0].mediabox
    assert abs(float(box.width) - 94 * MM_TO_PT) < 1.5
    assert abs(float(box.height) - 58 * MM_TO_PT) < 1.5

    # Lịch sử xuất.
    res = await as_admin.get(f"{API}/exports", params={"company_id": str(world.company_a.id)})
    assert res.status_code == 200
    assert res.json()["items"][0]["id"] == export["id"]
    assert (await as_emp_a.get(f"{API}/exports/{export['id']}/download")).status_code == 403

    # Không còn ai đủ điều kiện ⇒ 422.
    res = await as_admin.post(
        f"{API}/exports/cards",
        json={"company_id": str(world.company_a.id), "profile_ids": [profiles[2]["id"]]},
    )
    assert res.status_code == 422 and res.json()["error"]["code"] == "EXPORT_NOTHING_ELIGIBLE"
    # Hồ sơ công ty khác ⇒ 422.
    res = await as_admin.post(
        f"{API}/exports/cards",
        json={"company_id": str(world.company_b.id), "profile_ids": [profiles[0]["id"]]},
    )
    assert res.status_code == 422


async def test_single_export_with_crop_marks_and_template_override(
    as_admin, as_emp_a, world, chromium
):
    from pypdf import PdfReader

    p = await create(as_emp_a, world.company_a.id)
    items = await available(as_emp_a, world.company_a.id)
    lux = next(i for i in items if i["code"] == "LUXURY_BLACK_GOLD")
    res = await as_admin.post(
        f"{API}/exports/cards",
        json={
            "company_id": str(world.company_a.id),
            "profile_ids": [p["id"]],
            "template_version_id": lux["version_id"],
            "print_settings": {"bleed_mm": 3, "crop_marks": True},
        },
    )
    assert res.status_code == 201, res.text
    export = res.json()
    assert export["export_type"] == "SINGLE" and export["status"] == "DONE"
    assert export["items"][0]["template_name"].startswith("Luxury Black & Gold")
    pdf = (await as_admin.get(f"{API}/exports/{export['id']}/download")).content
    reader = PdfReader(io.BytesIO(pdf))
    assert len(reader.pages) == 2
    # 90 + 2×(3 bleed + 5 lề dấu cắt) = 106 mm.
    assert abs(float(reader.pages[0].mediabox.width) - 106 * MM_TO_PT) < 1.5


async def test_employee_own_pdf_requires_permission(as_admin, as_emp_a, world, chromium):
    p = await create(as_emp_a, world.company_a.id)
    assert p["can_download_pdf"] is False
    res = await as_emp_a.get(f"{API}/me/profiles/{p['id']}/pdf")
    assert res.status_code == 403
    async with SessionLocal() as db:
        role = await db.scalar(select(Role).where(Role.code == "EMPLOYEE"))
        perm = await db.scalar(select(Permission).where(Permission.code == "export.own"))
        db.add(RolePermission(role_id=role.id, permission_id=perm.id))
        await db.commit()
    try:
        p = (await as_emp_a.get(f"{API}/profiles/{p['id']}")).json()
        assert p["can_download_pdf"] is True
        res = await as_emp_a.get(f"{API}/me/profiles/{p['id']}/pdf")
        assert res.status_code == 200, res.text
        assert res.content.startswith(b"%PDF")
    finally:
        async with SessionLocal() as db:
            await db.execute(
                delete(RolePermission).where(
                    RolePermission.role_id == role.id, RolePermission.permission_id == perm.id
                )
            )
            await db.commit()


# ------------------------------------------------------------------ báo cáo


async def test_reports_overview(as_admin, as_emp_a, world):
    p = await create(as_emp_a, world.company_a.id)
    res = await as_admin.get(
        f"{API}/reports/overview", params={"company_id": str(world.company_a.id), "days": 7}
    )
    assert res.status_code == 200, res.text
    body = res.json()
    assert body["profiles_by_status"].get("ACTIVE", 0) >= 1
    assert body["qr_by_status"].get("ACTIVE", 0) >= 1
    assert len(body["scans_by_day"]) == 7
    assert [c["company_id"] for c in body["companies"]] == [str(world.company_a.id)]
    assert body["companies"][0]["profiles"] >= 1
    assert any(u["profiles"] >= 1 for u in body["template_usage"])
    assert p["id"]
    res = await as_admin.get(f"{API}/reports/overview")
    assert res.status_code == 200 and len(res.json()["companies"]) >= 2
    assert (await as_emp_a.get(f"{API}/reports/overview")).status_code == 403


async def test_export_fails_cleanly_when_pdf_folder_not_writable(
    as_admin, as_emp_a, world, chromium, tmp_path, monkeypatch
):
    """Thư mục lưu PDF không ghi được (vd. volume thuộc root) ⇒ lô FAILED có lý do, không 500."""
    from app.core.config import get_settings

    blocker = tmp_path / "not-a-dir"
    blocker.write_text("x")
    monkeypatch.setattr(get_settings(), "private_root", str(blocker))

    p = await create(as_emp_a, world.company_a.id)
    res = await as_admin.post(
        f"{API}/exports/cards",
        json={"company_id": str(world.company_a.id), "profile_ids": [p["id"]]},
    )
    assert res.status_code == 201, res.text
    export = res.json()
    assert export["status"] == "FAILED"
    assert export["error_message"].startswith("Không lưu được file PDF")
    assert export["success_records"] == 0 and export["failed_records"] == 1
    assert export["items"][0]["error_code"] == "WRITE_ERROR"
