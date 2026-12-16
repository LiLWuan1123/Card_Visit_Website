"""Worker ARQ (Redis): job định kỳ và job nền.

Chạy: arq app.worker.main.WorkerSettings

Đợt 2 có sẵn job dọn IP lượt quét QR quá hạn lưu (quyết định #8).
Đợt 5–6 thêm: đánh dấu QR hết hạn, xuất PDF hàng loạt.
"""

from arq import cron
from arq.connections import RedisSettings
from sqlalchemy import text

from app.core.config import get_settings
from app.core.logging import configure_logging, get_logger
from app.db.session import SessionLocal, engine

log = get_logger("app.worker")


async def purge_old_scan_ips(ctx: dict) -> int:
    """Gỡ IP của lượt quét cũ hơn N tháng; giữ nguyên bản ghi để đếm lượt."""
    months = get_settings().qr_scan_ip_retention_months
    async with SessionLocal() as session:
        result = await session.execute(
            text(
                "UPDATE qr_scans SET ip_address = NULL "
                "WHERE ip_address IS NOT NULL "
                "AND scanned_at < now() - make_interval(months => :months)"
            ),
            {"months": months},
        )
        await session.commit()
    count = result.rowcount or 0
    log.info("purge_old_scan_ips", rows=count, retention_months=months)
    return count


async def startup(ctx: dict) -> None:
    configure_logging()
    log.info("worker_startup")


async def shutdown(ctx: dict) -> None:
    await engine.dispose()
    log.info("worker_shutdown")


class WorkerSettings:
    functions = [purge_old_scan_ips]
    cron_jobs = [cron(purge_old_scan_ips, hour=19, minute=30)]  # 02:30 giờ VN
    on_startup = startup
    on_shutdown = shutdown
    redis_settings = RedisSettings.from_dsn(get_settings().redis_url)
