"""Cấu hình ứng dụng, đọc từ biến môi trường (.env)."""

from functools import lru_cache
from typing import Literal

from pydantic import Field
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

    # Số tháng giữ IP lượt quét QR (quyết định #8).
    qr_scan_ip_retention_months: int = 12

    @property
    def docs_enabled(self) -> bool:
        if self.enable_docs is not None:
            return self.enable_docs
        return self.app_env != "production"


@lru_cache
def get_settings() -> Settings:
    return Settings()
