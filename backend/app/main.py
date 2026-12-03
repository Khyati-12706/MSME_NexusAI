"""FastAPI application entry point for MSME Nexus AI."""

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.routes.health import router as health_router
from app.core.config import get_settings


def create_application() -> FastAPI:
    """Create and configure the FastAPI application instance."""
    settings = get_settings()

    application = FastAPI(
        title=settings.app_name,
        version=settings.app_version,
        description=(
            "Central backend platform and AI orchestration API for MSME Nexus AI."
        ),
        docs_url="/docs",
        redoc_url="/redoc",
    )

    application.add_middleware(
        CORSMiddleware,
        allow_origins=[settings.frontend_url, "http://127.0.0.1:5173"],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    application.include_router(health_router, prefix="/api")

    @application.get("/", tags=["Root"])
    def read_root() -> dict[str, str]:
        return {
            "message": f"Welcome to {settings.app_name} API",
            "docs": "/docs",
            "health": "/api/health",
        }

    return application


app = create_application()

