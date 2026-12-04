"""Dashboard overview aggregation service."""

from app.api.deps import AuthenticatedUser
from app.schemas.dashboard import (
    DashboardMetricCard,
    DashboardOverviewResponse,
    QuickActionItem,
)
from app.services.business_service import get_primary_business_for_user
from app.services.notification_service import list_notifications


def get_dashboard_overview(current_user: AuthenticatedUser) -> DashboardOverviewResponse:
    """Aggregate live business profile & notifications with clear module integration status."""
    business = get_primary_business_for_user(current_user)

    if business is not None:
        notification_data = list_notifications(
            current_user=current_user,
            business_id=business.id,
            limit=5,
        )
        recent_notifications = notification_data.notifications
        unread_count = notification_data.unread_count
        completion = business.completion_percentage
        missing_fields = business.missing_fields
        quick_actions = [
            QuickActionItem(
                label="Update Business Profile",
                description="Review capabilities, machinery, and Udyam details.",
                route="/dashboard/business",
            ),
            QuickActionItem(
                label="Ask AI Assistant",
                description="Test central AI orchestration and query routing.",
                route="/dashboard/assistant",
            ),
            QuickActionItem(
                label="View Notifications",
                description="Check platform updates and alert history.",
                route="/dashboard/notifications",
            ),
            QuickActionItem(
                label="Check System Settings",
                description="Inspect Supabase and LLM provider readiness.",
                route="/dashboard/settings",
            ),
        ]
    else:
        recent_notifications = []
        unread_count = 0
        completion = 0
        missing_fields = ["Complete business registration to unlock module matching"]
        quick_actions = [
            QuickActionItem(
                label="Register Your Business",
                description="Complete MSME onboarding to initialize your shared profile.",
                route="/business/register",
            ),
            QuickActionItem(
                label="Check System Settings",
                description="Inspect platform connectivity status.",
                route="/dashboard/settings",
            ),
        ]

    # Module metrics are explicitly labeled as awaiting module integration (not live)
    metrics = [
        DashboardMetricCard(
            key="total_opportunities",
            label="Total Opportunities",
            value=0,
            module="Central Platform",
            status="awaiting_module",
            is_demo=True,
            note="Aggregates live matches once module APIs are connected.",
        ),
        DashboardMetricCard(
            key="active_tenders",
            label="Active Tenders",
            value=0,
            module="TenderPilot",
            status="awaiting_module",
            is_demo=True,
            note="Pending TenderPilot integration (POST /api/tenders/analyze).",
        ),
        DashboardMetricCard(
            key="supplier_alerts",
            label="Supplier Alerts",
            value=0,
            module="SupplyGuard",
            status="awaiting_module",
            is_demo=True,
            note="Pending SupplyGuard integration (POST /api/supplyguard/analyze).",
        ),
        DashboardMetricCard(
            key="collaboration_requests",
            label="Collaboration Requests",
            value=0,
            module="MSME Connect",
            status="awaiting_module",
            is_demo=True,
            note="Pending MSME Connect integration (POST /api/msme/match).",
        ),
        DashboardMetricCard(
            key="relevant_schemes",
            label="Relevant Schemes",
            value=0,
            module="SchemeSense",
            status="awaiting_module",
            is_demo=True,
            note="Pending SchemeSense integration (POST /api/schemes/match).",
        ),
    ]

    return DashboardOverviewResponse(
        has_business=business is not None,
        profile_completion=completion,
        missing_fields=missing_fields,
        business=business,
        metrics=metrics,
        recent_notifications=recent_notifications,
        unread_notifications_count=unread_count,
        quick_actions=quick_actions,
        message=(
            "Dashboard overview loaded."
            if business is not None
            else "No business profile found. Complete business registration."
        ),
    )

