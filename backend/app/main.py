from contextlib import asynccontextmanager

from fastapi import FastAPI, Response, status
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

from app.core.config import get_settings, validate_production_settings
from app.core.database import check_database_connection
from app.core.errors import register_exception_handlers
from app.core.logging import configure_logging
from app.modules.admin.router import router as admin_router
from app.modules.announcements_moderation.admin_moderation import admin_moderation_router
from app.modules.announcements_moderation.router import router as announcements_router
from app.modules.authentication.router import router as auth_router
from app.modules.bookmarks_personalization.recommendations_router import (
    router as recommendations_router,
)
from app.modules.bookmarks_personalization.router import router as bookmarks_router
from app.modules.ingestion_sync.import_router import import_router
from app.modules.mail_connections.router import router as mail_connections_router
from app.modules.media import models as _media_models  # noqa: F401
from app.modules.media.router import router as media_router
from app.modules.users_institutions.router import router as profile_router


class HealthResponse(BaseModel):
    status: str
    app: str
    environment: str


class ReadinessResponse(BaseModel):
    status: str
    database: str


@asynccontextmanager
async def lifespan(_: FastAPI):
    settings = get_settings()
    validate_production_settings(settings)
    configure_logging(settings.log_level)
    yield


def create_app() -> FastAPI:
    settings = get_settings()

    app = FastAPI(
        title=settings.app_name,
        version="0.1.0",
        description="MOTION — Student Information Intelligence Platform API",
        lifespan=lifespan,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=[settings.frontend_origin],
        allow_credentials=True,
        allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
        allow_headers=["Authorization", "Content-Type", "X-CSRF-Token"],
    )

    register_exception_handlers(app)

    app.include_router(auth_router, prefix=settings.api_v1_prefix)
    app.include_router(admin_router, prefix=settings.api_v1_prefix)
    app.include_router(admin_moderation_router, prefix=settings.api_v1_prefix)
    app.include_router(import_router, prefix=settings.api_v1_prefix)
    app.include_router(mail_connections_router, prefix=settings.api_v1_prefix)
    app.include_router(media_router, prefix=settings.api_v1_prefix)
    app.include_router(announcements_router, prefix=settings.api_v1_prefix)
    app.include_router(profile_router, prefix=settings.api_v1_prefix)
    app.include_router(bookmarks_router, prefix=settings.api_v1_prefix)
    app.include_router(recommendations_router, prefix=settings.api_v1_prefix)

    @app.get(
        f"{settings.api_v1_prefix}/health",
        response_model=HealthResponse,
        tags=["health"],
    )
    def health() -> HealthResponse:
        return HealthResponse(
            status="ok",
            app=settings.app_name,
            environment=settings.app_env,
        )

    @app.get(
        f"{settings.api_v1_prefix}/health/ready",
        response_model=ReadinessResponse,
        tags=["health"],
    )
    def readiness(response: Response) -> ReadinessResponse:
        db_ok = check_database_connection()
        if not db_ok:
            response.status_code = status.HTTP_503_SERVICE_UNAVAILABLE
            return ReadinessResponse(status="degraded", database="unavailable")
        return ReadinessResponse(status="ready", database="connected")

    return app


app = create_app()
