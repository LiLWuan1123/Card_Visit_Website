"""Phân trang chuẩn: ?page=&page_size=&q= ⇒ {items, page, page_size, total}."""

from dataclasses import dataclass
from typing import Any

from fastapi import Query
from pydantic import BaseModel
from sqlalchemy import Select, func, select
from sqlalchemy.ext.asyncio import AsyncSession


class Page[T](BaseModel):
    items: list[T]
    page: int
    page_size: int
    total: int


@dataclass
class PageParams:
    page: int
    page_size: int
    q: str | None

    @property
    def offset(self) -> int:
        return (self.page - 1) * self.page_size

    @property
    def search(self) -> str | None:
        """Chuỗi ILIKE an toàn (đã escape % và _) hoặc None."""
        if not self.q or not self.q.strip():
            return None
        q = self.q.strip().replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
        return f"%{q}%"


def page_params(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    q: str | None = Query(None, max_length=100),
) -> PageParams:
    return PageParams(page=page, page_size=page_size, q=q)


async def paginate(db: AsyncSession, stmt: Select, params: PageParams) -> tuple[list[Any], int]:
    total = await db.scalar(select(func.count()).select_from(stmt.order_by(None).subquery()))
    rows = (await db.execute(stmt.limit(params.page_size).offset(params.offset))).all()
    return [r[0] if len(r) == 1 else r for r in rows], total or 0
