"""Dashboard overview schemas."""

from typing import Optional
from pydantic import BaseModel, Field

from app.schemas.business import BusinessProfileData
from app.schemas.notifications import NotificationOut


class DashboardMetricCard(BaseModel):
    """Summary metric card with explicit live vs demo/pending indicator."""

    key: str
    label: str
    value: int
    module: str
    status: str
    is_demo: bool
    note: str


class QuickActionItem(BaseModel):
    """Dashboard quick action shortcut."""

    label: str
    description: str
    route: str


class DashboardOverviewResponse(BaseModel):
    """Aggregated overview payload for the MSME Nexus AI dashboard."""

    success: bool = True
    has_business: bool
    profile_completion: int = 0
    missing_fields: list[str] = Field(default_factory=list)
    business: Optional[BusinessProfileData] = None
    metrics: list[DashboardMetricCard] = Field(default_factory=list)
    recent_notifications: list[NotificationOut] = Field(default_factory=list)
    unread_notifications_count: int = 0
    quick_actions: list[QuickActionItem] = Field(default_factory=list)
    message: str = "Dashboard overview loaded"

