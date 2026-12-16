"""Điểm vào FastAPI."""

import os
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

import app.db.models  # noqa: F401  (nạp đủ model để SQLAlchemy giải được mọi khóa ngoại)
from app import __version__
from app.api.v1.router import api_router
from app.core.config import get_settings
from app.core.errors import register_exception_handlers
from app.core.logging import configure_logging, get_logger
from app.core.middleware import RequestContextMiddleware
from app.db.session import engine

API_PREFIX = "/api/v1"


@asynccontextmanager
async def lifespan(app: FastAPI):
    log = get_logger("app")
    settings = get_settings()
    log.info("startup", env=settings.app_env, version=__version__)
    yield
    await engine.dispose()
    log.info("shutdown")


def create_app() -> FastAPI:
    configure_logging()
    settings = get_settings()

    app = FastAPI(
        title=settings.app_name,
        version=__version__,
        lifespan=lifespan,
        docs_url="/api/docs" if settings.docs_enabled else None,
        redoc_url=None,
        openapi_url="/api/openapi.json" if settings.docs_enabled else None,
    )

    app.add_middleware(RequestContextMiddleware)
    if settings.cors_origins:
        app.add_middleware(
            CORSMiddleware,
            allow_origins=settings.cors_origins,
            allow_credentials=True,
            allow_methods=["*"],
            allow_headers=["*"],
            expose_headers=["X-Request-ID"],
        )

    register_exception_handlers(app)
    app.include_router(api_router, prefix=API_PREFIX)

    # Production: Nginx phục vụ /media. Dev/test: FastAPI tự phục vụ (Next.js chuyển tiếp /media).
    if settings.app_env != "production":
        os.makedirs(settings.media_root, exist_ok=True)
        app.mount(
            settings.media_url_prefix,
            StaticFiles(directory=settings.media_root),
            name="media",
        )
    return app


app = create_app()
