"""Cấu hình test: tạo CSDL riêng <tên>_test, chạy migration, xóa sau khi xong."""

import asyncio
import os
from collections.abc import AsyncIterator

import asyncpg
import pytest
from sqlalchemy.engine import make_url

BASE_URL = make_url(os.getenv("DATABASE_URL", "postgresql+asyncpg://dbc:dbc@localhost:5432/dbc"))
TEST_DB = f"{BASE_URL.database}_test"
TEST_URL = BASE_URL.set(database=TEST_DB)

# Phải đặt trước khi import app (Settings được cache).
os.environ["DATABASE_URL"] = TEST_URL.render_as_string(hide_password=False)
os.environ["APP_ENV"] = "test"
os.environ.setdefault("LOG_JSON", "false")


def _dsn(database: str) -> str:
    return BASE_URL.set(drivername="postgresql", database=database).render_as_string(
        hide_password=False
    )


async def _recreate_db() -> None:
    conn = await asyncpg.connect(_dsn("postgres"))
    try:
        await conn.execute(f'DROP DATABASE IF EXISTS "{TEST_DB}" WITH (FORCE)')
        await conn.execute(f'CREATE DATABASE "{TEST_DB}"')
    finally:
        await conn.close()


async def _drop_db() -> None:
    conn = await asyncpg.connect(_dsn("postgres"))
    try:
        await conn.execute(f'DROP DATABASE IF EXISTS "{TEST_DB}" WITH (FORCE)')
    finally:
        await conn.close()


@pytest.fixture(scope="session", autouse=True)
def database():
    asyncio.run(_recreate_db())
    from alembic import command
    from alembic.config import Config

    cfg = Config(os.path.join(os.path.dirname(__file__), "..", "alembic.ini"))
    command.upgrade(cfg, "head")
    yield
    asyncio.run(_drop_db())


@pytest.fixture
async def session() -> AsyncIterator:
    """Session trong transaction, rollback sau mỗi test."""
    from sqlalchemy.ext.asyncio import AsyncSession

    from app.db.session import engine

    async with engine.connect() as conn:
        trans = await conn.begin()
        s = AsyncSession(
            bind=conn, expire_on_commit=False, join_transaction_mode="create_savepoint"
        )
        try:
            yield s
        finally:
            await s.close()
            await trans.rollback()


@pytest.fixture
async def client() -> AsyncIterator:
    from httpx import ASGITransport, AsyncClient

    from app.main import app

    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as c:
        yield c
