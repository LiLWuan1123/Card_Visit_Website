"""Nghiệp vụ đăng nhập, phiên, đổi mật khẩu."""

import uuid
from datetime import UTC, datetime, timedelta

from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.errors import AppError, BusinessRuleError, UnauthorizedError
from app.core.request_meta import RequestMeta
from app.core.security import (
    create_access_token,
    hash_password,
    hash_token,
    new_refresh_token,
    parse_refresh_token,
    password_problems,
    verify_dummy_password,
    verify_password,
)
from app.db.ids import uuid7
from app.modules.users.models import LoginHistory, User, UserSession

# Trong khoảng này, gửi lại refresh token liền trước ⇒ 409 REFRESH_RACE thay vì thu hồi phiên.
ROTATION_GRACE_SECONDS = 15


class LoginRejected(AppError):
    status_code = 401
    code = "INVALID_CREDENTIALS"
    message = "Email hoặc mật khẩu không đúng"


def _now() -> datetime:
    return datetime.now(UTC)


async def create_session(db: AsyncSession, user: User, meta: RequestMeta) -> tuple[str, str]:
    """Tạo phiên mới. Trả (access_token, refresh_token)."""
    settings = get_settings()
    session_id = uuid7()
    refresh, refresh_hash = new_refresh_token(session_id)
    db.add(
        UserSession(
            id=session_id,
            user_id=user.id,
            refresh_token_hash=refresh_hash,
            expires_at=_now() + timedelta(days=settings.refresh_token_days),
            ip_address=meta.ip_address,
            user_agent=meta.user_agent,
        )
    )
    await db.flush()
    return create_access_token(user.id, session_id, user.token_version), refresh


async def revoke_all_sessions(db: AsyncSession, user: User, *, bump_token_version: bool) -> None:
    """Thu hồi mọi phiên; tăng token_version để access token cũ hết hiệu lực ngay."""
    await db.execute(
        update(UserSession)
        .where(UserSession.user_id == user.id, UserSession.revoked_at.is_(None))
        .values(revoked_at=_now())
    )
    if bump_token_version:
        user.token_version += 1


def _history(user: User | None, email: str, ok: bool, reason: str | None, meta: RequestMeta):
    return LoginHistory(
        user_id=user.id if user else None,
        email_attempted=email,
        success=ok,
        failure_reason=reason,
        ip_address=meta.ip_address,
        user_agent=meta.user_agent,
    )


async def login(
    db: AsyncSession, email: str, password: str, meta: RequestMeta
) -> tuple[User, str, str]:
    """Kiểm tra email + mật khẩu. Lỗi vẫn commit lịch sử đăng nhập rồi mới ném."""
    settings = get_settings()
    user = await db.scalar(select(User).where(User.email == email))
    now = _now()

    error: AppError | None = None
    reason: str | None = None
    if user is None:
        verify_dummy_password(password)
        error, reason = LoginRejected(), "UNKNOWN_EMAIL"
    elif user.status == "DISABLED":
        error, reason = (
            AppError("Tài khoản đã bị vô hiệu hóa", code="ACCOUNT_DISABLED", status_code=403),
            "DISABLED",
        )
    elif user.status == "LOCKED":
        error, reason = (
            AppError(
                "Tài khoản đang bị khóa, vui lòng liên hệ Super Admin",
                code="ACCOUNT_LOCKED",
                status_code=403,
            ),
            "LOCKED",
        )
    elif user.locked_until and user.locked_until > now:
        error, reason = (
            AppError(
                "Bạn đã nhập sai mật khẩu quá nhiều lần, vui lòng thử lại sau",
                code="ACCOUNT_TEMPORARILY_LOCKED",
                status_code=403,
                details={"locked_until": user.locked_until.isoformat()},
            ),
            "TEMP_LOCKED",
        )
    elif not verify_password(user.password_hash, password):
        user.failed_login_count += 1
        if user.failed_login_count >= settings.login_max_failures:
            user.locked_until = now + timedelta(minutes=settings.login_lock_minutes)
            user.failed_login_count = 0
        error, reason = LoginRejected(), "BAD_PASSWORD"

    if error is not None:
        db.add(_history(user, email, False, reason, meta))
        await db.commit()
        raise error

    assert user is not None
    user.failed_login_count = 0
    user.locked_until = None
    user.last_login_at = now
    db.add(_history(user, email, True, None, meta))
    access, refresh = await create_session(db, user, meta)
    return user, access, refresh


async def refresh(db: AsyncSession, token: str) -> tuple[User, str, str]:
    """Xoay vòng refresh token. Token cũ bị dùng lại ⇒ thu hồi phiên."""
    settings = get_settings()
    invalid = UnauthorizedError("Phiên đăng nhập đã hết hạn", code="SESSION_EXPIRED")
    session_id = parse_refresh_token(token)
    if session_id is None:
        raise invalid
    session = await db.get(UserSession, session_id, with_for_update=True)
    if session is None or session.revoked_at is not None or session.expires_at <= _now():
        raise invalid
    presented = hash_token(token)
    if session.refresh_token_hash != presented:
        if (
            session.previous_token_hash == presented
            and session.rotated_at is not None
            and _now() - session.rotated_at <= timedelta(seconds=ROTATION_GRACE_SECONDS)
        ):
            # Một tab khác vừa xoay vòng; trình duyệt đã có cookie mới, client thử lại.
            raise AppError(
                "Phiên vừa được làm mới ở tab khác, vui lòng thử lại",
                code="REFRESH_RACE",
                status_code=409,
            )
        session.revoked_at = _now()
        await db.commit()
        raise UnauthorizedError(
            "Phát hiện phiên đăng nhập bị dùng lại, vui lòng đăng nhập lại",
            code="REFRESH_TOKEN_REUSED",
        )
    user = await db.get(User, session.user_id)
    if user is None or user.status != "ACTIVE":
        session.revoked_at = _now()
        await db.commit()
        raise invalid

    new_token, new_hash = new_refresh_token(session.id)
    session.previous_token_hash = session.refresh_token_hash
    session.rotated_at = _now()
    session.refresh_token_hash = new_hash
    session.expires_at = _now() + timedelta(days=settings.refresh_token_days)
    return user, create_access_token(user.id, session.id, user.token_version), new_token


async def revoke_session(db: AsyncSession, session_id: uuid.UUID) -> None:
    await db.execute(
        update(UserSession)
        .where(UserSession.id == session_id, UserSession.revoked_at.is_(None))
        .values(revoked_at=_now())
    )


def validate_new_password(new_password: str, *, old_password: str | None = None) -> None:
    problems = password_problems(new_password)
    if problems:
        raise BusinessRuleError(
            "Mật khẩu mới chưa đạt yêu cầu", code=problems[0], details={"problems": problems}
        )
    if old_password is not None and new_password == old_password:
        raise BusinessRuleError("Mật khẩu mới phải khác mật khẩu hiện tại", code="PASSWORD_REUSED")


async def change_password(
    db: AsyncSession, user: User, current: str | None, new: str, meta: RequestMeta
) -> tuple[str, str]:
    if user.must_change_password and not current:
        # Đang dùng mật khẩu tạm: phiên hiện tại đã xác thực bằng nó, không hỏi lại.
        validate_new_password(new)
        if verify_password(user.password_hash, new):
            raise BusinessRuleError(
                "Mật khẩu mới phải khác mật khẩu hiện tại", code="PASSWORD_REUSED"
            )
    else:
        if not current or not verify_password(user.password_hash, current):
            raise BusinessRuleError(
                "Mật khẩu hiện tại không đúng", code="CURRENT_PASSWORD_INVALID"
            )
        validate_new_password(new, old_password=current)
    user.password_hash = hash_password(new)
    user.must_change_password = False
    await revoke_all_sessions(db, user, bump_token_version=True)
    return await create_session(db, user, meta)
