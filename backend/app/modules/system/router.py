"""Endpoint hệ thống: kiểm tra sức khỏe API + DB + Redis."""

import time
from typing import Literal

from fastapi import APIRouter, Depends, Response, status
from pydantic import BaseModel
from redis.asyncio import Redis
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app import __version__
from app.core.config import get_settings
from app.core.logging import get_logger
from app.db.session import get_db

router = APIRouter(tags=["system"])
log = get_logger(__name__)


class ComponentHealth(BaseModel):
    status: Literal["ok", "error"]
    latency_ms: float | None = None
    detail: str | None = None


class HealthResponse(BaseModel):
    status: Literal["ok", "degraded"]
    version: str
    environment: str
    database: ComponentHealth
    redis: ComponentHealth
    migration: str | None = None


async def _check_db(db: AsyncSession) -> tuple[ComponentHealth, str | None]:
    start = time.perf_counter()
    try:
        await db.execute(text("SELECT 1"))
        revision = None
        try:
            revision = (
                await db.execute(text("SELECT version_num FROM alembic_version"))
            ).scalar_one_or_none()
        except Exception:  # bảng chưa có ⇒ chưa chạy migration
            await db.rollback()
        latency = round((time.perf_counter() - start) * 1000, 1)
        return ComponentHealth(status="ok", latency_ms=latency), revision
    except Exception as exc:
        log.warning("health_db_error", error=str(exc))
        return ComponentHealth(status="error", detail="database unreachable"), None


async def _check_redis() -> ComponentHealth:
    start = time.perf_counter()
    client = Redis.from_url(get_settings().redis_url, socket_connect_timeout=2)
    try:
        await client.ping()
        latency = round((time.perf_counter() - start) * 1000, 1)
        return ComponentHealth(status="ok", latency_ms=latency)
    except Exception as exc:
        log.warning("health_redis_error", error=str(exc))
        return ComponentHealth(status="error", detail="redis unreachable")
    finally:
        await client.aclose()


@router.get(
    "/health",
    response_model=HealthResponse,
    summary="Kiểm tra API, cơ sở dữ liệu và Redis",
    responses={503: {"model": HealthResponse}},
)
async def health(response: Response, db: AsyncSession = Depends(get_db)) -> HealthResponse:
    settings = get_settings()
    database, revision = await _check_db(db)
    redis = await _check_redis()
    overall = "ok" if database.status == "ok" and redis.status == "ok" else "degraded"
    if database.status != "ok":
        response.status_code = status.HTTP_503_SERVICE_UNAVAILABLE
    return HealthResponse(
        status=overall,
        version=__version__,
        environment=settings.app_env,
        database=database,
        redis=redis,
        migration=revision,
    )
