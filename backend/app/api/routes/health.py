"""Health check endpoints."""

from datetime import datetime, timezone
from fastapi import APIRouter
from pydantic import BaseModel

from app.core.config import get_settings
from app.database.supabase_client import check_supabase_connection

router = APIRouter(tags=["Health"])


class HealthResponse(BaseModel):
    """Standard health check payload."""

    status: str
    service: str
    version: str
    environment: str
    supabase_configured: bool
    timestamp: str


class DatabaseHealthResponse(BaseModel):
    """Supabase connectivity check payload."""

    status: str
    configured: bool
    reachable: bool
    detail: str
    timestamp: str


@router.get("/health", response_model=HealthResponse)
def health_check() -> HealthResponse:
    """Return backend service status and basic metadata."""
    settings = get_settings()
    return HealthResponse(
        status="ok",
        service=settings.app_name,
        version=settings.app_version,
        environment=settings.app_env,
        supabase_configured=settings.is_supabase_configured,
        timestamp=datetime.now(timezone.utc).isoformat(),
    )


@router.get("/health/db", response_model=DatabaseHealthResponse)
def database_health_check() -> DatabaseHealthResponse:
    """Return live Supabase connectivity status without fabricating success."""
    result = check_supabase_connection()
    return DatabaseHealthResponse(
        status=result["status"],
        configured=result["configured"],
        reachable=result["reachable"],
        detail=result["detail"],
        timestamp=datetime.now(timezone.utc).isoformat(),
    )
