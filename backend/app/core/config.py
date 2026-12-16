"""Cấu hình ứng dụng, đọc từ biến môi trường (.env)."""

from functools import lru_cache
from typing import Literal

from pydantic import Field, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    app_name: str = "Digital Business Card API"
    app_env: Literal["development", "test", "production"] = "development"
    log_level: str = "INFO"
    log_json: bool = True

    # Bí mật ký JWT (dùng từ Đợt 3). Bắt buộc đổi ở production.
    secret_key: str = Field(default="change-me", min_length=8)

    database_url: str = "postgresql+asyncpg://dbc:dbc@db:5432/dbc"
    db_echo: bool = False
    redis_url: str = "redis://redis:6379/0"

    # Danh sách origin cho CORS (chỉ cần ở dev vì production dùng chung domain).
    cors_origins: list[str] = ["http://localhost:3000"]

    # Bật Swagger ở /api/docs (mặc định tắt ở production).
    enable_docs: bool | None = None

    # Số tháng giữ IP lượt quét QR (quyết định #8). Giá trị mặc định; Super Admin
    # đổi được trong Cài đặt hệ thống (bảng system_settings).
    qr_scan_ip_retention_months: int = 12

    # Địa chỉ gốc in trong mã QR: <public_base_url>/card/<token>. Một domain chung
    # (quyết định #12). Cài đặt hệ thống có thể ghi đè.
    public_base_url: str = "http://localhost"

    # ---- Đăng nhập (Đợt 3) ----
    access_token_minutes: int = 15
    refresh_token_days: int = 14
    refresh_cookie_name: str = "dbc_refresh"
    # None = tự bật Secure khi APP_ENV=production.
    cookie_secure: bool | None = None
    # Sai mật khẩu quá N lần liên tiếp ⇒ khóa tạm M phút.
    login_max_failures: int = 10
    login_lock_minutes: int = 15
    # Số lần gọi /auth/login tối đa mỗi phút cho một IP (0 = tắt).
    login_rate_limit_per_minute: int = 20
    # Tin header X-Real-IP / X-Forwarded-For do Nginx đặt.
    trust_proxy_headers: bool = True

    # ---- Upload ảnh ----
    media_root: str = "/app/media"
    media_url_prefix: str = "/media"
    max_upload_mb: int = 5

    # ---- Xuất PDF (Đợt 6) ----
    # File PDF chứa dữ liệu cá nhân ⇒ lưu ngoài thư mục /media công khai, tải qua API.
    private_root: str = "/app/private"
    # Đường dẫn Chromium riêng (để trống = Chromium do `playwright install` cài).
    pdf_chromium_path: str | None = None
    # True: xuất hàng loạt chạy ngay trong request (test/dev không có worker).
    export_inline: bool = False
    # Số hồ sơ mỗi lần gọi Chromium khi xuất hàng loạt.
    export_chunk_size: int = 50
    # Giới hạn số hồ sơ trong một lần xuất.
    export_max_profiles: int = 1000

    @model_validator(mode="after")
    def _check_production_secret(self):
        if self.app_env == "production" and (
            len(self.secret_key) < 32 or self.secret_key.startswith("change-me")
        ):
            raise ValueError("SECRET_KEY phải là chuỗi ngẫu nhiên ≥ 32 ký tự ở production")
        return self

    @property
    def refresh_cookie_secure(self) -> bool:
        if self.cookie_secure is not None:
            return self.cookie_secure
        return self.app_env == "production"

    @property
    def docs_enabled(self) -> bool:
        if self.enable_docs is not None:
            return self.enable_docs
        return self.app_env != "production"


@lru_cache
def get_settings() -> Settings:
    return Settings()
