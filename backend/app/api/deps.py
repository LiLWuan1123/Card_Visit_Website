"""Dependency dùng chung: xác thực, chặn 423 khi phải đổi mật khẩu, Super Admin,
công ty đang làm việc (header X-Company-Id) và kiểm tra quyền.
"""

import uuid
from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Annotated

from fastapi import Depends, Header
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import (
    AppError,
    NotFoundError,
    PasswordChangeRequiredError,
    PermissionDeniedError,
    UnauthorizedError,
)
from app.core.request_meta import RequestMeta, get_request_meta
from app.core.security import decode_access_token
from app.db.session import get_db
from app.modules.companies.models import Company
from app.modules.memberships.models import Membership
from app.modules.rbac.service import all_permission_codes, role_permission_codes
from app.modules.users.models import User, UserSession

__all__ = [
    "AuthContext",
    "CompanyContext",
    "CurrentAuth",
    "CurrentAuthAllowPasswordChange",
    "DB",
    "Meta",
    "SuperAdmin",
    "get_company_context",
    "get_db",
    "require_permission",
]

DB = Annotated[AsyncSession, Depends(get_db)]
Meta = Annotated[RequestMeta, Depends(get_request_meta)]

_bearer = HTTPBearer(auto_error=False, description="Access token từ /auth/login")


@dataclass
class AuthContext:
    user: User
    session_id: uuid.UUID

    @property
    def user_id(self) -> uuid.UUID:
        return self.user.id

    @property
    def is_super_admin(self) -> bool:
        return self.user.is_super_admin


async def get_auth_allow_password_change(
    db: DB,
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(_bearer)],
) -> AuthContext:
    """Xác thực access token; KHÔNG chặn khi user phải đổi mật khẩu."""
    if credentials is None or credentials.scheme.lower() != "bearer":
        raise UnauthorizedError()
    payload = decode_access_token(credentials.credentials)
    if payload is None:
        raise UnauthorizedError(
            "Phiên đăng nhập không hợp lệ hoặc đã hết hạn", code="TOKEN_INVALID"
        )
    try:
        user_id = uuid.UUID(payload["sub"])
        session_id = uuid.UUID(payload["sid"])
    except (ValueError, TypeError):
        raise UnauthorizedError(code="TOKEN_INVALID") from None

    user = await db.get(User, user_id)
    if user is None or user.status != "ACTIVE" or user.token_version != payload["ver"]:
        raise UnauthorizedError("Phiên đăng nhập đã bị thu hồi", code="SESSION_REVOKED")
    session = await db.get(UserSession, session_id)
    if (
        session is None
        or session.user_id != user.id
        or session.revoked_at is not None
        or session.expires_at <= datetime.now(UTC)
    ):
        raise UnauthorizedError("Phiên đăng nhập đã bị thu hồi", code="SESSION_REVOKED")
    return AuthContext(user=user, session_id=session_id)


CurrentAuthAllowPasswordChange = Annotated[AuthContext, Depends(get_auth_allow_password_change)]


async def get_current_auth(ctx: CurrentAuthAllowPasswordChange) -> AuthContext:
    if ctx.user.must_change_password:
        raise PasswordChangeRequiredError()
    return ctx


CurrentAuth = Annotated[AuthContext, Depends(get_current_auth)]


async def require_super_admin(ctx: CurrentAuth) -> AuthContext:
    if not ctx.user.is_super_admin:
        raise PermissionDeniedError()
    return ctx


SuperAdmin = Annotated[AuthContext, Depends(require_super_admin)]


@dataclass
class CompanyContext:
    company: Company
    membership: Membership | None
    is_super_admin: bool
    permissions: frozenset[str] = field(default_factory=frozenset)

    def has(self, code: str) -> bool:
        return code in self.permissions


async def get_company_context(
    ctx: CurrentAuth,
    db: DB,
    x_company_id: Annotated[str | None, Header(alias="X-Company-Id")] = None,
) -> CompanyContext:
    """Công ty đang làm việc.

    - Thiếu header ⇒ 422 COMPANY_CONTEXT_REQUIRED.
    - Super Admin: chọn bất kỳ công ty nào (không có ⇒ 404).
    - Nhân viên: phải có membership chưa nghỉ việc ở công ty đang hoạt động, ngược lại
      403 COMPANY_ACCESS_DENIED (không tiết lộ công ty có tồn tại hay không).
    """
    if not x_company_id:
        raise AppError(
            "Chưa chọn công ty đang làm việc", code="COMPANY_CONTEXT_REQUIRED", status_code=422
        )
    try:
        company_id = uuid.UUID(x_company_id)
    except ValueError:
        raise AppError(
            "X-Company-Id không hợp lệ", code="COMPANY_CONTEXT_INVALID", status_code=422
        ) from None

    membership = await db.scalar(
        select(Membership).where(
            Membership.company_id == company_id, Membership.user_id == ctx.user_id
        )
    )
    if ctx.is_super_admin:
        company = await db.get(Company, company_id)
        if company is None:
            raise NotFoundError("Không tìm thấy công ty", code="COMPANY_NOT_FOUND")
        codes = await all_permission_codes(db)
        return CompanyContext(company, membership, True, frozenset(codes))

    denied = PermissionDeniedError("Bạn không làm việc ở công ty này", code="COMPANY_ACCESS_DENIED")
    if membership is None or membership.employment_status == "TERMINATED":
        raise denied
    company = await db.get(Company, company_id)
    if company is None or company.status != "ACTIVE":
        raise denied
    codes = (await role_permission_codes(db, [membership.role_id]))[membership.role_id]
    return CompanyContext(company, membership, False, frozenset(codes))


CurrentCompany = Annotated[CompanyContext, Depends(get_company_context)]


def require_permission(code: str):
    """Dependency: công ty đang làm việc + phải có quyền `code` ở công ty đó."""

    async def checker(company_ctx: CurrentCompany) -> CompanyContext:
        if not company_ctx.has(code):
            raise PermissionDeniedError()
        return company_ctx

    return checker
