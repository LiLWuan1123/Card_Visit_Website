"""Giới hạn tần suất đơn giản bằng Redis (cửa sổ cố định). Redis lỗi ⇒ cho qua (fail-open)."""

from redis.asyncio import Redis

from app.core.config import get_settings
from app.core.logging import get_logger

log = get_logger(__name__)
_redis: Redis | None = None


def _client() -> Redis:
    global _redis
    if _redis is None:
        _redis = Redis.from_url(
            get_settings().redis_url, socket_connect_timeout=0.5, socket_timeout=0.5
        )
    return _redis


async def hit(key: str, limit: int, window_seconds: int = 60) -> bool:
    """Ghi nhận 1 lượt; trả False nếu đã vượt giới hạn."""
    if limit <= 0:
        return True
    try:
        redis = _client()
        count = await redis.incr(key)
        if count == 1:
            await redis.expire(key, window_seconds)
        return count <= limit
    except Exception as exc:  # noqa: BLE001 - Redis không bắt buộc cho đăng nhập
        log.warning("rate_limit_unavailable", error=str(exc))
        return True
