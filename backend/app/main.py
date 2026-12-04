"""FastAPI application entry point for MSME Nexus AI."""

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.routes.auth import router as auth_router
from app.api.routes.business import router as business_router
from app.api.routes.dashboard import router as dashboard_router
from app.api.routes.health import router as health_router
from app.api.routes.notifications import router as notifications_router
from app.api.routes.orchestrator import router as orchestrator_router
from app.modules.msme_connect.router import router as msme_connect_router
from app.modules.schemesense.router import router as schemesense_router
from app.modules.supplyguard.router import router as supplyguard_router
from app.modules.tenderpilot.router import router as tenderpilot_router
from app.core.config import get_settings
from app.core.exceptions import register_exception_handlers
from app.core.logging import configure_logging


def create_application() -> FastAPI:
    """Create and configure the FastAPI application instance."""
    settings = get_settings()
    configure_logging(settings.log_level)

    application = FastAPI(
        title=settings.app_name,
        version=settings.app_version,
        description=(
            "Central backend platform and AI orchestration API for MSME Nexus AI."
        ),
        docs_url="/docs",
        redoc_url="/redoc",
    )

    register_exception_handlers(application)

    application.add_middleware(
        CORSMiddleware,
        allow_origins=[settings.frontend_url, "http://127.0.0.1:5173"],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    application.include_router(health_router, prefix="/api")
    application.include_router(auth_router, prefix="/api")
    application.include_router(business_router, prefix="/api")
    application.include_router(dashboard_router, prefix="/api")
    application.include_router(notifications_router, prefix="/api")
    application.include_router(orchestrator_router, prefix="/api")
    application.include_router(supplyguard_router, prefix="/api")
    application.include_router(msme_connect_router, prefix="/api")
    application.include_router(tenderpilot_router, prefix="/api")
    application.include_router(schemesense_router, prefix="/api")

    @application.get("/", tags=["Root"])
    def read_root() -> dict[str, str]:
        return {
            "message": f"Welcome to {settings.app_name} API",
            "docs": "/docs",
            "health": "/api/health",
            "db_health": "/api/health/db",
        }

    return application


app = create_application()
