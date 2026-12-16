"""Health, Swagger và định dạng lỗi thống nhất."""


async def test_health_reports_database_and_migration(client):
    res = await client.get("/api/v1/health")
    assert res.status_code == 200
    body = res.json()
    assert body["database"]["status"] == "ok"
    assert body["migration"] == "0004_qr_public_settings"
    assert body["redis"]["status"] in ("ok", "error")
    assert res.headers["X-Request-ID"]


async def test_openapi_available_outside_production(client):
    res = await client.get("/api/openapi.json")
    assert res.status_code == 200
    assert "/api/v1/health" in res.json()["paths"]


async def test_not_found_uses_error_envelope(client):
    res = await client.get("/api/v1/khong-ton-tai", headers={"X-Request-ID": "abc123"})
    assert res.status_code == 404
    error = res.json()["error"]
    assert error["code"] == "NOT_FOUND"
    assert error["request_id"] == "abc123"
    assert res.headers["X-Request-ID"] == "abc123"


def test_app_loads_every_model():
    """Chạy app thật (không qua factories) vẫn phải thấy đủ bảng cho khóa ngoại."""
    import subprocess
    import sys

    code = (
        "import app.main\n"
        "from app.db.base import Base\n"
        "assert 'card_template_versions' in Base.metadata.tables\n"
        "Base.metadata.sorted_tables\n"
    )
    subprocess.run([sys.executable, "-c", code], check=True)
