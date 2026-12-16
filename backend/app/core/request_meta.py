"""Thông tin request dùng cho audit log, lịch sử đăng nhập, phiên."""

import ipaddress
from dataclasses import dataclass

from fastapi import Request

from app.core.config import get_settings


def client_ip(request: Request) -> str | None:
    candidates: list[str] = []
    if get_settings().trust_proxy_headers:
        if real_ip := request.headers.get("x-real-ip"):
            candidates.append(real_ip)
        if forwarded := request.headers.get("x-forwarded-for"):
            candidates.append(forwarded.split(",")[0])
    if request.client:
        candidates.append(request.client.host)
    for value in candidates:
        try:
            return str(ipaddress.ip_address(value.strip()))
        except ValueError:
            continue
    return None


@dataclass(frozen=True)
class RequestMeta:
    ip_address: str | None
    user_agent: str | None
    request_id: str | None


def get_request_meta(request: Request) -> RequestMeta:
    ua = request.headers.get("user-agent")
    return RequestMeta(
        ip_address=client_ip(request),
        user_agent=ua[:500] if ua else None,
        request_id=getattr(request.state, "request_id", None),
    )
