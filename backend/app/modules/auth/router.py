"""/auth: đăng nhập, refresh, đăng xuất, đổi mật khẩu, thông tin của tôi."""

from typing import Annotated

from fastapi import APIRouter, Cookie, Response, status
from sqlalchemy import select

from app.api.deps import DB, CurrentAuth, CurrentAuthAllowPasswordChange, Meta
from app.core.config import get_settings
from app.core.errors import RateLimitedError, UnauthorizedError
from app.core.ratelimit import hit
from app.core.security import parse_refresh_token
from app.modules.audit import service as audit
from app.modules.auth import service
from app.modules.auth.schemas import (
    ChangePasswordRequest,
    LoginRequest,
    MeCompany,
    MeResponse,
    TokenResponse,
    UpdateMeRequest,
)
from app.modules.companies.models import Company
from app.modules.memberships.models import Membership
from app.modules.rbac.models import Role
from app.modules.rbac.service import all_permission_codes, role_permission_codes
from app.modules.users.models import User

router = APIRouter(prefix="/auth", tags=["auth"])

RefreshCookie = Annotated[str | None, Cookie(alias=get_settings().refresh_cookie_name)]


def _set_refresh_cookie(response: Response, token: str) -> None:
    settings = get_settings()
    response.set_cookie(
        settings.refresh_cookie_name,
        token,
        max_age=settings.refresh_token_days * 86400,
        httponly=True,
        secure=settings.refresh_cookie_secure,
        samesite="strict",
        # Đường dẫn "/" để proxy của Next.js biết người dùng đã đăng nhập
        # (chỉ thấy cookie tồn tại, không đọc được từ JavaScript).
        path="/",
    )


def _clear_refresh_cookie(response: Response) -> None:
    settings = get_settings()
    response.delete_cookie(
        settings.refresh_cookie_name,
        path="/",
        httponly=True,
        secure=settings.refresh_cookie_secure,
        samesite="strict",
    )


def _token_response(user: User, access: str) -> TokenResponse:
    return TokenResponse(
        access_token=access,
        expires_in=get_settings().access_token_minutes * 60,
        password_change_required=user.must_change_password,
    )


@router.post("/login", response_model=TokenResponse)
async def login(body: LoginRequest, response: Response, db: DB, meta: Meta) -> TokenResponse:
    limit = get_settings().login_rate_limit_per_minute
    if meta.ip_address and not await hit(f"rl:login:{meta.ip_address}", limit):
        raise RateLimitedError()
    user, access, refresh = await service.login(db, body.email, body.password, meta)
    await db.commit()
    _set_refresh_cookie(response, refresh)
    return _token_response(user, access)


@router.post("/refresh", response_model=TokenResponse)
async def refresh(response: Response, db: DB, token: RefreshCookie = None) -> TokenResponse:
    if not token:
        raise UnauthorizedError("Phiên đăng nhập đã hết hạn", code="SESSION_EXPIRED")
    user, access, new_refresh = await service.refresh(db, token)
    await db.commit()
    _set_refresh_cookie(response, new_refresh)
    return _token_response(user, access)


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
async def logout(response: Response, db: DB, token: RefreshCookie = None) -> Response:
    """Thu hồi phiên của cookie hiện tại. Không cần access token còn hạn."""
    if token and (session_id := parse_refresh_token(token)):
        await service.revoke_session(db, session_id)
        await db.commit()
    response.status_code = status.HTTP_204_NO_CONTENT
    _clear_refresh_cookie(response)
    return response


@router.post("/logout-all", status_code=status.HTTP_204_NO_CONTENT)
async def logout_all(ctx: CurrentAuthAllowPasswordChange, response: Response, db: DB) -> Response:
    await service.revoke_all_sessions(db, ctx.user, bump_token_version=True)
    await db.commit()
    response.status_code = status.HTTP_204_NO_CONTENT
    _clear_refresh_cookie(response)
    return response


@router.post("/change-password", response_model=TokenResponse)
async def change_password(
    body: ChangePasswordRequest,
    ctx: CurrentAuthAllowPasswordChange,
    response: Response,
    db: DB,
    meta: Meta,
) -> TokenResponse:
    """Đổi mật khẩu (bắt buộc sau khi Super Admin đặt lại). Thu hồi mọi phiên cũ, cấp phiên mới."""
    access, refresh = await service.change_password(
        db, ctx.user, body.current_password, body.new_password, meta
    )
    await audit.record(
        db,
        actor_id=ctx.user_id,
        action="user.change_password",
        entity_type="user",
        entity_id=ctx.user_id,
        meta=meta,
    )
    await db.commit()
    _set_refresh_cookie(response, refresh)
    return _token_response(ctx.user, access)


async def build_me(db: DB, user: User) -> MeResponse:
    rows = (
        await db.execute(
            select(Membership, Company, Role.code)
            .join(Company, Company.id == Membership.company_id)
            .join(Role, Role.id == Membership.role_id)
            .where(
                Membership.user_id == user.id,
                Membership.employment_status != "TERMINATED",
                Company.status == "ACTIVE",
            )
            .order_by(Company.name)
        )
    ).all()
    perms = await role_permission_codes(db, list({m.role_id for m, _, _ in rows}))
    companies = [
        MeCompany(
            id=c.id,
            code=c.code,
            name=c.name,
            display_name=c.display_name,
            logo_path=c.logo_path,
            status=c.status,
            membership_id=m.id,
            role_code=role_code,
            employment_status=m.employment_status,
            permissions=perms[m.role_id],
        )
        for m, c, role_code in rows
    ]
    return MeResponse(
        id=user.id,
        email=user.email,
        full_name=user.full_name,
        phone=user.phone,
        avatar_path=user.avatar_path,
        is_super_admin=user.is_super_admin,
        preferred_locale=user.preferred_locale,
        must_change_password=user.must_change_password,
        permissions=await all_permission_codes(db) if user.is_super_admin else [],
        companies=companies,
    )


@router.get("/me", response_model=MeResponse)
async def me(ctx: CurrentAuthAllowPasswordChange, db: DB) -> MeResponse:
    return await build_me(db, ctx.user)


@router.patch("/me", response_model=MeResponse)
async def update_me(body: UpdateMeRequest, ctx: CurrentAuth, db: DB, meta: Meta) -> MeResponse:
    changes = body.model_dump(exclude_unset=True)
    for required in ("full_name", "preferred_locale"):
        if required in changes and changes[required] is None:
            changes.pop(required)
    fields = list(changes)
    old = audit.snapshot(ctx.user, fields)
    for key, value in changes.items():
        setattr(ctx.user, key, value)
    old_d, new_d = audit.diff(old, audit.snapshot(ctx.user, fields))
    if new_d:
        await audit.record(
            db,
            actor_id=ctx.user_id,
            action="user.update_self",
            entity_type="user",
            entity_id=ctx.user_id,
            old_data=old_d,
            new_data=new_d,
            meta=meta,
        )
    await db.commit()
    return await build_me(db, ctx.user)
