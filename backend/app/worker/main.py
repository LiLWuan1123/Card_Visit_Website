"""Worker ARQ (Redis): job định kỳ và job nền.

Chạy: arq app.worker.main.WorkerSettings

- purge_old_scan_ips: gỡ IP lượt quét QR quá hạn lưu (quyết định #8, mặc định 12 tháng,
  đổi trong Cài đặt hệ thống). Bản ghi lượt quét giữ lại để đếm.
- expire_qr_codes: đánh dấu EXPIRED cho QR quá expires_at. Trang công khai vẫn tự kiểm
  tra expires_at nên QR quá hạn bị chặn ngay cả khi job chưa chạy (X10).
Đợt 6 thêm: xuất PDF hàng loạt.
"""

from arq import cron
from arq.connections import RedisSettings
from sqlalchemy import text

from app.core.config import get_settings
from app.core.logging import configure_logging, get_logger
from app.db.session import SessionLocal, engine
from app.modules.system.settings import get_system_settings

log = get_logger("app.worker")


async def purge_old_scan_ips(ctx: dict | None = None) -> int:
    """Gỡ IP của lượt quét cũ hơn N tháng; giữ nguyên bản ghi để đếm lượt."""
    async with SessionLocal() as session:
        months = (await get_system_settings(session)).qr_scan_ip_retention_months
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


async def expire_qr_codes(ctx: dict | None = None) -> int:
    """QR còn hiệu lực nhưng đã quá hạn ⇒ EXPIRED."""
    async with SessionLocal() as session:
        result = await session.execute(
            text(
                "UPDATE qr_codes SET status = 'EXPIRED', updated_at = now() "
                "WHERE status IN ('INACTIVE', 'ACTIVE', 'SUSPENDED') "
                "AND expires_at IS NOT NULL AND expires_at <= now()"
            )
        )
        await session.commit()
    count = result.rowcount or 0
    log.info("expire_qr_codes", rows=count)
    return count


async def startup(ctx: dict) -> None:
    configure_logging()
    log.info("worker_startup")


async def shutdown(ctx: dict) -> None:
    await engine.dispose()
    log.info("worker_shutdown")


class WorkerSettings:
    functions = [purge_old_scan_ips, expire_qr_codes]
    cron_jobs = [
        cron(purge_old_scan_ips, hour=19, minute=30),  # 02:30 giờ VN
        cron(expire_qr_codes, minute={0, 15, 30, 45}),  # mỗi 15 phút
    ]
    on_startup = startup
    on_shutdown = shutdown
    redis_settings = RedisSettings.from_dsn(get_settings().redis_url)
