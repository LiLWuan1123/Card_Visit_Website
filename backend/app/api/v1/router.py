"""Gom router của các module dưới prefix /api/v1.

Các module của Đợt 3–6 (auth, users, companies, ...) sẽ được include tại đây.
"""

from fastapi import APIRouter

from app.modules.system.router import router as system_router

api_router = APIRouter()
api_router.include_router(system_router)
