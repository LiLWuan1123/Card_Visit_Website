"""/users: quản lý tài khoản (chỉ Super Admin)."""

import uuid
from typing import Literal

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy import or_, select

from app.api.deps import DB, Meta, SuperAdmin
from app.core.errors import ConflictError, NotFoundError
from app.core.pagination import Page, PageParams, page_params, paginate
from app.core.security import generate_temp_password, hash_password
from app.modules.audit import service as audit
from app.modules.auth.service import revoke_all_sessions
from app.modules.users import service
from app.modules.users.models import LoginHistory, User
from app.modules.users.schemas import (
    EmailChange,
    LoginHistoryOut,
    LookupResponse,
    TempPasswordResponse,
    UserCreate,
    UserCreated,
    UserDetail,
    UserOut,
    UserStatusUpdate,
    UserUpdate,
)

router = APIRouter(prefix="/users", tags=["users"])


async def _get_user(db: DB, user_id: uuid.UUID) -> User:
    user = await db.get(User, user_id)
    if user is None:
        raise NotFoundError("Không tìm thấy tài khoản", code="USER_NOT_FOUND")
    return user


@router.get("", response_model=Page[UserOut])
async def list_users(
    admin: SuperAdmin,
    db: DB,
    params: PageParams = Depends(page_params),
    status_: Literal["ACTIVE", "LOCKED", "DISABLED"] | None = Query(None, alias="status"),
    is_super_admin: bool | None = None,
) -> Page[UserOut]:
    stmt = select(User).order_by(User.full_name, User.id)
    if search := params.search:
        stmt = stmt.where(or_(User.email.ilike(search), User.full_name.ilike(search)))
    if status_:
        stmt = stmt.where(User.status == status_)
    if is_super_admin is not None:
        stmt = stmt.where(User.is_super_admin.is_(is_super_admin))
    items, total = await paginate(db, stmt, params)
    return Page(items=items, page=params.page, page_size=params.page_size, total=total)


@router.get("/lookup", response_model=LookupResponse)
async def lookup(admin: SuperAdmin, db: DB, email: str = Query(min_length=3, max_length=255)):
    """Kiểm tra email đã có tài khoản chưa (để liên kết vào công ty)."""
    user = await db.scalar(select(User).where(User.email == email.strip()))
    return LookupResponse(exists=user is not None, user=user)


@router.post("", response_model=UserCreated, status_code=status.HTTP_201_CREATED)
async def create_user(body: UserCreate, admin: SuperAdmin, db: DB, meta: Meta) -> UserCreated:
    user, temp = await service.create_user(db, **body.model_dump())
    await audit.record(
        db,
        actor_id=admin.user_id,
        action="user.create",
        entity_type="user",
        entity_id=user.id,
        new_data=audit.snapshot(user, service.USER_AUDIT_FIELDS),
        meta=meta,
    )
    await db.commit()
    return UserCreated(user=await service.user_detail(db, user), temp_password=temp)


@router.get("/{user_id}", response_model=UserDetail)
async def get_user(user_id: uuid.UUID, admin: SuperAdmin, db: DB) -> UserDetail:
    return await service.user_detail(db, await _get_user(db, user_id))


@router.patch("/{user_id}", response_model=UserDetail)
async def update_user(
    user_id: uuid.UUID, body: UserUpdate, admin: SuperAdmin, db: DB, meta: Meta
) -> UserDetail:
    user = await _get_user(db, user_id)
    changes = body.model_dump(exclude_unset=True)
    for required in ("full_name", "preferred_locale", "is_super_admin"):
        if required in changes and changes[required] is None:
            changes.pop(required)

    if changes.get("is_super_admin") is False and user.is_super_admin:
        if user.id == admin.user_id:
            raise ConflictError(
                "Bạn không thể tự bỏ quyền Super Admin của mình", code="LAST_SUPER_ADMIN"
            )
        if await service.count_other_active_super_admins(db, user.id) == 0:
            raise ConflictError("Hệ thống phải còn ít nhất 1 Super Admin", code="LAST_SUPER_ADMIN")

    old = audit.snapshot(user, service.USER_AUDIT_FIELDS)
    for key, value in changes.items():
        setattr(user, key, value)
    old_d, new_d = audit.diff(old, audit.snapshot(user, service.USER_AUDIT_FIELDS))
    if new_d:
        await audit.record(
            db,
            actor_id=admin.user_id,
            action="user.update",
            entity_type="user",
            entity_id=user.id,
            old_data=old_d,
            new_data=new_d,
            meta=meta,
        )
    await db.commit()
    return await service.user_detail(db, user)


@router.patch("/{user_id}/status", response_model=UserDetail)
async def update_status(
    user_id: uuid.UUID, body: UserStatusUpdate, admin: SuperAdmin, db: DB, meta: Meta
) -> UserDetail:
    """Khóa / mở / vô hiệu hóa. Khóa hoặc vô hiệu hóa ⇒ thu hồi mọi phiên ngay."""
    user = await _get_user(db, user_id)
    old_status = user.status
    if body.status != "ACTIVE" and user.is_super_admin:
        if user.id == admin.user_id:
            raise ConflictError("Bạn không thể tự khóa tài khoản của mình", code="LAST_SUPER_ADMIN")
        if await service.count_other_active_super_admins(db, user.id) == 0:
            raise ConflictError("Hệ thống phải còn ít nhất 1 Super Admin", code="LAST_SUPER_ADMIN")

    user.status = body.status
    if body.status == "ACTIVE":
        user.failed_login_count = 0
        user.locked_until = None
    else:
        await revoke_all_sessions(db, user, bump_token_version=True)
    await audit.record(
        db,
        actor_id=admin.user_id,
        action="user.status",
        entity_type="user",
        entity_id=user.id,
        old_data={"status": old_status},
        new_data={"status": body.status, "reason": body.reason},
        meta=meta,
    )
    await db.commit()
    return await service.user_detail(db, user)


@router.post("/{user_id}/reset-password", response_model=TempPasswordResponse)
async def reset_password(
    user_id: uuid.UUID, admin: SuperAdmin, db: DB, meta: Meta
) -> TempPasswordResponse:
    """Đặt mật khẩu tạm (trả về 1 lần), bắt đổi mật khẩu ở lần đăng nhập sau, thu hồi mọi phiên."""
    user = await _get_user(db, user_id)
    temp = generate_temp_password()
    user.password_hash = hash_password(temp)
    user.must_change_password = True
    user.failed_login_count = 0
    user.locked_until = None
    await revoke_all_sessions(db, user, bump_token_version=True)
    await audit.record(
        db,
        actor_id=admin.user_id,
        action="user.reset_password",
        entity_type="user",
        entity_id=user.id,
        meta=meta,
    )
    await db.commit()
    return TempPasswordResponse(temp_password=temp)


@router.patch("/{user_id}/email", response_model=UserDetail)
async def change_email(
    user_id: uuid.UUID, body: EmailChange, admin: SuperAdmin, db: DB, meta: Meta
) -> UserDetail:
    """Đổi email đăng nhập (chỉ Super Admin) ⇒ thu hồi mọi phiên của tài khoản đó."""
    user = await _get_user(db, user_id)
    new_email = str(body.email)
    if new_email == user.email:
        return await service.user_detail(db, user)
    await service.ensure_email_free(db, new_email, exclude=user.id)
    old_email = user.email
    user.email = new_email
    await revoke_all_sessions(db, user, bump_token_version=True)
    await audit.record(
        db,
        actor_id=admin.user_id,
        action="user.change_email",
        entity_type="user",
        entity_id=user.id,
        old_data={"email": old_email},
        new_data={"email": new_email},
        meta=meta,
    )
    await db.commit()
    return await service.user_detail(db, user)


@router.get("/{user_id}/login-history", response_model=Page[LoginHistoryOut])
async def login_history(
    user_id: uuid.UUID, admin: SuperAdmin, db: DB, params: PageParams = Depends(page_params)
) -> Page[LoginHistoryOut]:
    await _get_user(db, user_id)
    stmt = (
        select(LoginHistory)
        .where(LoginHistory.user_id == user_id)
        .order_by(LoginHistory.created_at.desc(), LoginHistory.id.desc())
    )
    items, total = await paginate(db, stmt, params)
    return Page(items=items, page=params.page, page_size=params.page_size, total=total)
