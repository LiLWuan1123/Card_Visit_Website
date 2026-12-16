"""session rotation grace

Lưu hash refresh token liền trước + thời điểm xoay vòng để phân biệt
"hai tab refresh cùng lúc" (vô hại) với "token cũ bị đánh cắp và dùng lại".

Revision ID: 0002_session_rotation
Revises: 0001_initial
Create Date: 2026-12-16 09:30:00+00:00
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0002_session_rotation"
down_revision: str | None = "0001_initial"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "user_sessions", sa.Column("previous_token_hash", sa.String(length=128), nullable=True)
    )
    op.add_column(
        "user_sessions", sa.Column("rotated_at", sa.DateTime(timezone=True), nullable=True)
    )


def downgrade() -> None:
    op.drop_column("user_sessions", "rotated_at")
    op.drop_column("user_sessions", "previous_token_hash")
