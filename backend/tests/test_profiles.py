"""Đợt 4: hồ sơ danh thiếp, trường động, phiên bản (không phê duyệt)."""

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
async def as_emp_b(make_client, world):
    c = make_client()
    c.headers.update(await login(c, world.emp_b.email))
    return c


@pytest.fixture
async def as_emp_ab(make_client, world):
    c = make_client()
    c.headers.update(await login(c, world.emp_ab.email))
    return c


def payload(company_id, **data) -> dict:
    body = {
        "company_id": str(company_id),
        "data": {
            "personal": {"full_name": "Nguyễn Văn A", "display_name": "Anh A"},
            "contact": {"phone": "0901 234 567", "work_email": "a@congty.vn"},
            "extra": {
                "expertise": ["Bán hàng", " "],
                "links": [{"label": "Blog", "url": "https://a.vn"}],
            },
        },
    }
    for k, v in data.items():
        body["data"][k] = v
    return body


async def create(client, company_id, **data) -> dict:
    res = await client.post(f"{API}/profiles", json=payload(company_id, **data))
    assert res.status_code == 201, res.text
    return res.json()


async def set_field(admin, company_id, field_key, **settings) -> None:
    res = await admin.get(f"{API}/companies/{company_id}/profile-fields")
    assert res.status_code == 200, res.text
    items = []
    for f in res.json()["fields"]:
        item = {
            k: f[k]
            for k in (
                "is_enabled",
                "is_required",
                "visible_on_card",
                "visible_on_public_page",
                "employee_can_edit",
                "display_order",
                "default_value",
            )
        }
        item["field_id"] = f["id"]
        if f["field_key"] == field_key:
            item.update(settings)
        items.append(item)
    res = await admin.put(f"{API}/companies/{company_id}/profile-fields", json={"items": items})
    assert res.status_code == 200, res.text


# ---------------------------------------------------------------- tạo hồ sơ


async def test_employee_creates_profile_public_immediately(as_emp_a, world):
    options = (await as_emp_a.get(f"{API}/me/profile-options")).json()
    assert [o["company_id"] for o in options] == [str(world.company_a.id)]
    assert options[0]["prefill"]["personal"]["full_name"] == world.emp_a.full_name

    p = await create(as_emp_a, world.company_a.id)
    v = p["current_version"]
    assert v["version_number"] == 1 and v["source"] == "CREATE" and v["is_current"]
    # Không phê duyệt: QR ACTIVE, hồ sơ ACTIVE + công khai ngay.
    assert p["status"] == "ACTIVE" and p["is_public"] is True
    assert p["qr"]["status"] == "ACTIVE" and len(p["qr"]["token"]) >= 22
    # Nhóm business lấy từ membership, không từ dữ liệu gửi lên.
    assert v["data"]["business"]["department_name"] == "Kinh doanh"
    assert v["data"]["business"]["employee_code"] == "A-emp_a"
    assert v["data"]["contact"]["work_email"] == "a@congty.vn"
    assert v["data"]["extra"]["expertise"] == ["Bán hàng"]
    assert p["can_edit"] is True and p["lock_version"] == 1

    assert (await as_emp_a.get(f"{API}/me/profile-options")).json() == []
    mine = (await as_emp_a.get(f"{API}/me/profiles")).json()
    assert [m["id"] for m in mine] == [p["id"]]


async def test_one_profile_per_company(as_emp_ab, world):
    await create(as_emp_ab, world.company_a.id)
    res = await as_emp_ab.post(f"{API}/profiles", json=payload(world.company_a.id))
    assert res.status_code == 409
    assert res.json()["error"]["code"] == "PROFILE_ALREADY_EXISTS"
    # Ở công ty khác vẫn tạo được; không sao chép dữ liệu công ty A sang B.
    p_b = await create(as_emp_ab, world.company_b.id)
    assert p_b["current_version"]["data"]["business"]["department_name"] == "Kỹ thuật"
    assert len((await as_emp_ab.get(f"{API}/me/profiles")).json()) == 2


async def test_employee_cannot_create_in_other_company_or_for_others(as_emp_a, world):
    res = await as_emp_a.post(f"{API}/profiles", json=payload(world.company_b.id))
    assert res.status_code == 404
    body = payload(world.company_a.id)
    body["user_id"] = str(world.emp_ab.id)
    assert (await as_emp_a.post(f"{API}/profiles", json=body)).status_code == 403


async def test_admin_creates_on_behalf(as_admin, world):
    body = payload(world.company_b.id)
    body["user_id"] = str(world.emp_b.id)
    res = await as_admin.post(f"{API}/profiles", json=body)
    assert res.status_code == 201, res.text
    assert res.json()["user_id"] == str(world.emp_b.id)
    body["user_id"] = str(world.emp_a.id)  # emp_a không thuộc công ty B
    res = await as_admin.post(f"{API}/profiles", json=body)
    assert res.status_code == 422
    assert res.json()["error"]["code"] == "MEMBERSHIP_NOT_ACTIVE"


async def test_validation_errors(as_emp_a, world):
    res = await as_emp_a.post(
        f"{API}/profiles",
        json=payload(
            world.company_a.id,
            personal={"full_name": "  "},
            contact={"phone": "abc", "work_email": "khong-phai-email", "website": "ftp://x"},
        ),
    )
    assert res.status_code == 422
    err = res.json()["error"]
    assert err["code"] == "PROFILE_VALIDATION_FAILED"
    assert err["details"]["fields"] == {
        "full_name": "REQUIRED",
        "phone": "INVALID_PHONE",
        "work_email": "INVALID_EMAIL",
        "website": "INVALID_URL",
    }
    res = await as_emp_a.post(
        f"{API}/profiles", json=payload(world.company_a.id, contact={"hack": "1"})
    )
    assert res.json()["error"]["details"]["fields"] == {"hack": "UNKNOWN_FIELD"}


# ---------------------------------------------------------------- trường động


async def test_company_field_config(as_admin, as_emp_a, world):
    a = world.company_a.id
    await set_field(as_admin, a, "zalo", is_required=True)
    await set_field(as_admin, a, "facebook", is_enabled=False)
    await set_field(as_admin, a, "phone", visible_on_public_page=False)

    cfg = (await as_emp_a.get(f"{API}/companies/{a}/profile-fields")).json()
    by_key = {f["field_key"]: f for f in cfg["fields"]}
    assert by_key["zalo"]["is_required"] and not by_key["facebook"]["is_enabled"]
    assert by_key["company_name"]["is_input"] is False

    res = await as_emp_a.post(f"{API}/profiles", json=payload(a))
    assert res.json()["error"]["details"]["fields"] == {"zalo": "REQUIRED"}

    p = await create(
        as_emp_a,
        a,
        contact={"zalo": "0901234567", "facebook": "https://fb.com/a", "phone": "0901234567"},
        visibility={
            "phone": {"card": True, "public": True},
            "zalo": {"card": False, "public": True},
        },
    )
    data = p["current_version"]["data"]
    assert "facebook" not in data["contact"]  # trường bị tắt không được lưu
    assert data["visibility"]["phone"] == {"card": True, "public": False}  # công ty đã tắt
    assert data["visibility"]["zalo"] == {"card": False, "public": True}

    # Nhân viên khác công ty không xem được cấu hình công ty B.
    res = await as_emp_a.get(f"{API}/companies/{world.company_b.id}/profile-fields")
    assert res.status_code == 404


async def test_full_name_always_required(as_admin, world):
    with pytest.raises(AssertionError):
        await set_field(as_admin, world.company_a.id, "full_name", is_required=False)


async def test_employee_cannot_change_locked_field(as_admin, as_emp_a, world):
    a = world.company_a.id
    await set_field(as_admin, a, "website", employee_can_edit=False, default_value="https://cty.vn")
    p = await create(as_emp_a, a, contact={"website": "https://cua-toi.vn", "phone": "0901234567"})
    assert p["current_version"]["data"]["contact"]["website"] == "https://cty.vn"
    res = await as_emp_a.put(
        f"{API}/profiles/{p['id']}",
        json={
            "lock_version": p["lock_version"],
            "data": {"contact": {"website": "https://hack.vn", "phone": "0909999999"}},
        },
    )
    assert res.status_code == 200, res.text
    contact = res.json()["current_version"]["data"]["contact"]
    assert contact["website"] == "https://cty.vn" and contact["phone"] == "0909999999"


async def test_custom_field_definition(as_admin, as_emp_a, world):
    key = f"tiktok_{world.sfx}"
    res = await as_admin.post(
        f"{API}/field-definitions",
        json={
            "field_key": key,
            "group_code": "CONTACT",
            "field_type": "URL",
            "label_i18n": {"vi": "TikTok", "en": "TikTok"},
        },
    )
    assert res.status_code == 201, res.text
    res = await as_admin.post(
        f"{API}/field-definitions",
        json={
            "field_key": key,
            "group_code": "CONTACT",
            "field_type": "URL",
            "label_i18n": {"vi": "X"},
        },
    )
    assert res.status_code == 409
    p = await create(as_emp_a, world.company_a.id, contact={key: "https://tiktok.com/@a"})
    assert p["current_version"]["data"]["contact"][key] == "https://tiktok.com/@a"
    # Nhân viên không quản lý được định nghĩa trường.
    assert (await as_emp_a.get(f"{API}/field-definitions")).status_code == 403


# ---------------------------------------------------------------- sửa + phiên bản


async def test_edit_creates_new_version_and_history(as_emp_a, world):
    p = await create(as_emp_a, world.company_a.id)
    res = await as_emp_a.put(
        f"{API}/profiles/{p['id']}",
        json={
            "lock_version": p["lock_version"],
            "data": {"contact": {"phone": "0911111111"}},
            "change_note": "Đổi số",
        },
    )
    assert res.status_code == 200, res.text
    p2 = res.json()
    v2 = p2["current_version"]
    assert v2["version_number"] == 2 and v2["source"] == "EDIT"
    assert v2["data"]["contact"]["phone"] == "0911111111"
    # Trường không gửi lên giữ nguyên giá trị cũ.
    assert v2["data"]["contact"]["work_email"] == "a@congty.vn"
    assert v2["data"]["personal"]["full_name"] == "Nguyễn Văn A"

    history = (await as_emp_a.get(f"{API}/profiles/{p['id']}/versions")).json()
    assert [v["version_number"] for v in history["items"]] == [2, 1]
    assert history["items"][0]["is_current"] and not history["items"][1]["is_current"]
    assert history["items"][0]["change_note"] == "Đổi số"

    v1_id = p["current_version"]["id"]
    v1 = (await as_emp_a.get(f"{API}/profiles/{p['id']}/versions/{v1_id}")).json()
    assert v1["data"]["contact"]["phone"] == "0901 234 567"  # bản cũ bất biến

    cmp = (
        await as_emp_a.get(
            f"{API}/profiles/{p['id']}/versions/compare", params={"from": v1_id, "to": v2["id"]}
        )
    ).json()
    assert {(c["group"], c["field_key"]) for c in cmp["changes"]} == {("contact", "phone")}


async def test_lock_version_conflict_and_no_changes(as_admin, as_emp_a, world):
    p = await create(as_emp_a, world.company_a.id)
    body = {"lock_version": p["lock_version"], "data": {"personal": {"display_name": "Admin sửa"}}}
    res = await as_admin.put(f"{API}/profiles/{p['id']}", json=body)
    assert res.status_code == 200
    assert res.json()["current_version"]["source"] == "ADMIN_EDIT"
    # Nhân viên gửi lock_version cũ ⇒ 409.
    res = await as_emp_a.put(f"{API}/profiles/{p['id']}", json=body)
    assert res.status_code == 409
    assert res.json()["error"]["code"] == "PROFILE_VERSION_CONFLICT"
    latest = res.json()["error"]["details"]["lock_version"]
    res = await as_emp_a.put(f"{API}/profiles/{p['id']}", json={**body, "lock_version": latest})
    assert res.status_code == 422
    assert res.json()["error"]["code"] == "PROFILE_NO_CHANGES"


async def test_restore_creates_new_version(as_emp_a, world):
    p = await create(as_emp_a, world.company_a.id)
    v1_id = p["current_version"]["id"]
    res = await as_emp_a.put(
        f"{API}/profiles/{p['id']}",
        json={"lock_version": p["lock_version"], "data": {"personal": {"display_name": "Mới"}}},
    )
    p2 = res.json()
    res = await as_emp_a.post(
        f"{API}/profiles/{p['id']}/versions/{v1_id}/restore",
        json={"lock_version": p2["lock_version"]},
    )
    assert res.status_code == 200, res.text
    v3 = res.json()["current_version"]
    assert v3["version_number"] == 3 and v3["source"] == "RESTORE"
    assert v3["restored_from_number"] == 1
    assert v3["data"]["personal"]["display_name"] == "Anh A"
    res = await as_emp_a.post(
        f"{API}/profiles/{p['id']}/versions/{v3['id']}/restore",
        json={"lock_version": res.json()["lock_version"]},
    )
    assert res.json()["error"]["code"] == "VERSION_IS_CURRENT"


async def test_org_change_creates_org_sync_version(as_admin, as_emp_a, world):
    p = await create(as_emp_a, world.company_a.id)
    m = world.memberships[("emp_a", "A")]
    res = await as_admin.patch(
        f"{API}/companies/{world.company_a.id}/members/{m.id}", json={"employee_code": "A-9999"}
    )
    assert res.status_code == 200, res.text
    p2 = (await as_emp_a.get(f"{API}/profiles/{p['id']}")).json()
    assert p2["current_version"]["source"] == "ORG_SYNC"
    assert p2["current_version"]["data"]["business"]["employee_code"] == "A-9999"
    assert p2["current_version"]["data"]["contact"]["phone"] == "0901 234 567"


# ---------------------------------------------------------------- quyền


async def test_other_people_profiles_are_hidden(as_emp_a, as_emp_ab, world):
    p = await create(as_emp_ab, world.company_a.id)
    pid = p["id"]
    vid = p["current_version"]["id"]
    for method, path, body in (
        ("GET", f"/profiles/{pid}", None),
        ("PUT", f"/profiles/{pid}", {"lock_version": 1, "data": {}}),
        ("GET", f"/profiles/{pid}/versions", None),
        ("GET", f"/profiles/{pid}/versions/{vid}", None),
        ("POST", f"/profiles/{pid}/versions/{vid}/restore", {"lock_version": 1}),
        ("GET", f"/profiles/{rand_id()}", None),
    ):
        res = await as_emp_a.request(method, API + path, json=body)
        assert res.status_code == 404, (method, path, res.text)
    # Cùng công ty cũng không xem được hồ sơ người khác; API quản trị bị chặn.
    for method, path, body in (
        ("GET", "/profiles", None),
        ("PATCH", f"/profiles/{pid}/settings", {"is_public": False}),
        ("PATCH", f"/profiles/{pid}/status", {"status": "LOCKED"}),
        ("PUT", f"/companies/{world.company_a.id}/profile-fields", {"items": []}),
    ):
        res = await as_emp_a.request(
            method, API + path, json=body, headers={"X-Company-Id": str(world.company_a.id)}
        )
        assert res.status_code == 403, (method, path, res.text)


async def test_admin_controls_edit_permission_and_status(as_admin, as_emp_a, world):
    p = await create(as_emp_a, world.company_a.id)
    pid = p["id"]
    res = await as_admin.patch(f"{API}/profiles/{pid}/settings", json={"employee_can_edit": False})
    assert res.status_code == 200 and res.json()["employee_can_edit"] is False
    detail = (await as_emp_a.get(f"{API}/profiles/{pid}")).json()
    assert detail["can_edit"] is False
    body = {"lock_version": detail["lock_version"], "data": {"personal": {"display_name": "X"}}}
    res = await as_emp_a.put(f"{API}/profiles/{pid}", json=body)
    assert res.status_code == 403 and res.json()["error"]["code"] == "PROFILE_EDIT_FORBIDDEN"

    await as_admin.patch(f"{API}/profiles/{pid}/settings", json={"employee_can_edit": True})
    res = await as_admin.patch(f"{API}/profiles/{pid}/status", json={"status": "LOCKED"})
    assert res.json()["status"] == "LOCKED"
    assert (await as_emp_a.put(f"{API}/profiles/{pid}", json=body)).status_code == 403

    await as_admin.patch(f"{API}/profiles/{pid}/status", json={"status": "ARCHIVED"})
    res = await as_admin.put(f"{API}/profiles/{pid}", json=body)
    assert res.status_code == 403 and res.json()["error"]["code"] == "PROFILE_ARCHIVED"


async def test_admin_list_and_brand(as_admin, as_emp_a, as_emp_ab, world):
    a = world.company_a.id
    await create(as_emp_a, a)
    p = await create(as_emp_ab, a)
    await create(as_emp_ab, world.company_b.id)
    res = await as_admin.get(f"{API}/profiles", headers={"X-Company-Id": str(a)})
    assert res.status_code == 200
    assert res.json()["total"] == 2

    brand = await as_admin.post(
        f"{API}/companies/{a}/brands", json={"code": "BX", "name": "Brand X"}
    )
    assert brand.status_code == 201, brand.text
    res = await as_admin.patch(
        f"{API}/profiles/{p['id']}/settings", json={"brand_id": brand.json()["id"]}
    )
    v = res.json()["current_version"]
    assert v["source"] == "ORG_SYNC" and v["data"]["business"]["brand_name"] == "Brand X"
    # Thương hiệu công ty A không gán được cho hồ sơ ở công ty B.
    other = (await as_emp_ab.get(f"{API}/me/profiles")).json()
    pb = next(x for x in other if x["company_id"] == str(world.company_b.id))
    res = await as_admin.patch(
        f"{API}/profiles/{pb['id']}/settings", json={"brand_id": brand.json()["id"]}
    )
    assert res.status_code == 422 and res.json()["error"]["code"] == "INVALID_BRAND"


def test_diff_ignores_empty_and_default_visibility():
    from app.modules.profiles.service import diff_data

    old = {"contact": {"phone": "1"}, "visibility": {"phone": {"card": True, "public": True}}}
    new = {
        "contact": {"phone": "1", "zalo": None, "links": []},
        "visibility": {
            "zalo": {"card": True, "public": True},
            "phone": {"card": False, "public": True},
        },
    }
    assert diff_data(old, new) == [
        {
            "group": "visibility",
            "field_key": "phone",
            "old": {"card": True, "public": True},
            "new": {"card": False, "public": True},
        }
    ]
