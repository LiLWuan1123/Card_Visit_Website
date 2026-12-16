"""Dependency dùng chung cho router.

Đợt 3 sẽ bổ sung: get_current_user, get_company_context (header X-Company-Id),
require_permission("..."), chặn 423 khi must_change_password.
"""

from app.db.session import get_db

__all__ = ["get_db"]
