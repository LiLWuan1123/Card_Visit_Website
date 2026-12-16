"""Ghi nhật ký hoạt động trong cùng transaction với nghiệp vụ."""

import uuid
from datetime import date, datetime
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.request_meta import RequestMeta
from app.modules.audit.models import AuditLog

# Không bao giờ ghi các trường này vào log.
_SECRET_KEYS = {"password", "password_hash", "temp_password", "refresh_token_hash"}


def _clean(value: Any) -> Any:
    if isinstance(value, dict):
        return {k: _clean(v) for k, v in value.items() if k not in _SECRET_KEYS}
    if isinstance(value, list | tuple):
        return [_clean(v) for v in value]
    if isinstance(value, uuid.UUID):
        return str(value)
    if isinstance(value, datetime | date):
        return value.isoformat()
    return value


def snapshot(obj: Any, fields: list[str] | tuple[str, ...]) -> dict:
    return {f: _clean(getattr(obj, f)) for f in fields}


def diff(old: dict, new: dict) -> tuple[dict, dict]:
    """Chỉ giữ các khóa thay đổi."""
    keys = [k for k in new if old.get(k) != new.get(k)]
    return {k: old.get(k) for k in keys}, {k: new.get(k) for k in keys}


async def record(
    db: AsyncSession,
    *,
    actor_id: uuid.UUID | None,
    action: str,
    entity_type: str,
    entity_id: uuid.UUID | None = None,
    company_id: uuid.UUID | None = None,
    old_data: dict | None = None,
    new_data: dict | None = None,
    meta: RequestMeta | None = None,
) -> None:
    db.add(
        AuditLog(
            actor_id=actor_id,
            company_id=company_id,
            action=action,
            entity_type=entity_type,
            entity_id=entity_id,
            old_data=_clean(old_data) if old_data is not None else None,
            new_data=_clean(new_data) if new_data is not None else None,
            ip_address=meta.ip_address if meta else None,
            user_agent=meta.user_agent if meta else None,
            request_id=meta.request_id if meta else None,
        )
    )
