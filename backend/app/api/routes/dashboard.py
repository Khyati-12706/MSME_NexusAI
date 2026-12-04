"""Dashboard overview routes."""

from fastapi import APIRouter, Depends

from app.api.deps import AuthenticatedUser, get_current_user
from app.schemas.dashboard import DashboardOverviewResponse
from app.services.dashboard_service import get_dashboard_overview

router = APIRouter(prefix="/dashboard", tags=["Dashboard"])


@router.get("/overview", response_model=DashboardOverviewResponse)
def read_dashboard_overview(
    current_user: AuthenticatedUser = Depends(get_current_user),
) -> DashboardOverviewResponse:
    """Return aggregated profile completion, notifications, and module status."""
    return get_dashboard_overview(current_user)

