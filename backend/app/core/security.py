"""Mật khẩu (Argon2id), access token (JWT) và refresh token.

- Access token: JWT HS256, sống `access_token_minutes` phút, chứa `sub` (user id),
  `sid` (phiên), `ver` (users.token_version). Mỗi request kiểm tra lại user + phiên trong DB,
  nên khóa tài khoản / reset mật khẩu / đăng xuất có hiệu lực ngay.
- Refresh token: chuỗi `<session_id>.<bí mật ngẫu nhiên>`, DB chỉ lưu SHA-256 của chuỗi.
  Mỗi lần refresh sinh bí mật mới (xoay vòng). Gửi lại token cũ của một phiên còn sống
  ⇒ coi là bị lộ, thu hồi phiên đó.
"""

import hashlib
import secrets
import string
import uuid
from datetime import UTC, datetime, timedelta

import jwt
from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError

from app.core.config import get_settings

_hasher = PasswordHasher()
_ALGORITHM = "HS256"


def hash_password(password: str) -> str:
    return _hasher.hash(password)


def verify_password(password_hash: str, password: str) -> bool:
    try:
        return _hasher.verify(password_hash, password)
    except (VerificationError, InvalidHashError):
        return False


# Hash giả để thời gian xử lý email không tồn tại giống email có thật.
_DUMMY_HASH = _hasher.hash(secrets.token_urlsafe(16))


def verify_dummy_password(password: str) -> None:
    verify_password(_DUMMY_HASH, password)


def password_problems(password: str) -> list[str]:
    """Chính sách mật khẩu: ≥ 8 ký tự, có chữ và số. Trả danh sách mã lỗi (rỗng = hợp lệ)."""
    problems = []
    if len(password) < 8:
        problems.append("PASSWORD_TOO_SHORT")
    if len(password) > 128:
        problems.append("PASSWORD_TOO_LONG")
    if not any(c.isalpha() for c in password) or not any(c.isdigit() for c in password):
        problems.append("PASSWORD_NEEDS_LETTER_AND_DIGIT")
    return problems


_TEMP_ALPHABET = "".join(c for c in string.ascii_letters + string.digits if c not in "0OoIl1")


def generate_temp_password(length: int = 12) -> str:
    """Mật khẩu tạm dễ đọc (bỏ ký tự dễ nhầm), luôn có chữ và số."""
    while True:
        pwd = "".join(secrets.choice(_TEMP_ALPHABET) for _ in range(length))
        if not password_problems(pwd):
            return pwd


def create_access_token(user_id: uuid.UUID, session_id: uuid.UUID, token_version: int) -> str:
    settings = get_settings()
    now = datetime.now(UTC)
    payload = {
        "sub": str(user_id),
        "sid": str(session_id),
        "ver": token_version,
        "type": "access",
        "iat": now,
        "exp": now + timedelta(minutes=settings.access_token_minutes),
    }
    return jwt.encode(payload, settings.secret_key, algorithm=_ALGORITHM)


def decode_access_token(token: str) -> dict | None:
    try:
        payload = jwt.decode(
            token,
            get_settings().secret_key,
            algorithms=[_ALGORITHM],
            options={"require": ["sub", "sid", "ver", "exp"]},
        )
    except jwt.PyJWTError:
        return None
    if payload.get("type") != "access":
        return None
    return payload


def hash_token(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def new_refresh_token(session_id: uuid.UUID) -> tuple[str, str]:
    """Trả (token gửi cho client, hash lưu DB)."""
    token = f"{session_id}.{secrets.token_urlsafe(32)}"
    return token, hash_token(token)


def parse_refresh_token(token: str) -> uuid.UUID | None:
    sid, _, secret = token.partition(".")
    if not secret:
        return None
    try:
        return uuid.UUID(sid)
    except ValueError:
        return None
