"""Notification routes."""

from typing import Optional
from uuid import UUID
from fastapi import APIRouter, Depends, Query, status

from app.api.deps import AuthenticatedUser, get_current_user
from app.schemas.notifications import (
    NotificationCreateRequest,
    NotificationListResponse,
    NotificationOut,
)
from app.services.notification_service import (
    create_notification,
    list_notifications,
    mark_notification_read,
)

router = APIRouter(prefix="/notifications", tags=["Notifications"])


@router.get("", response_model=NotificationListResponse)
def get_notifications(
    business_id: Optional[UUID] = Query(default=None),
    limit: int = Query(default=25, ge=1, le=100),
    current_user: AuthenticatedUser = Depends(get_current_user),
) -> NotificationListResponse:
    """Return notifications for the signed-in user's business."""
    return list_notifications(
        current_user=current_user,
        business_id=business_id,
        limit=limit,
    )


@router.post(
    "",
    response_model=NotificationOut,
    status_code=status.HTTP_201_CREATED,
)
def add_notification(
    payload: NotificationCreateRequest,
    current_user: AuthenticatedUser = Depends(get_current_user),
) -> NotificationOut:
    """Create a notification for an owned business."""
    return create_notification(current_user=current_user, payload=payload)


@router.patch("/{notification_id}/read", response_model=NotificationOut)
def read_notification(
    notification_id: UUID,
    current_user: AuthenticatedUser = Depends(get_current_user),
) -> NotificationOut:
    """Mark a notification as read."""
    return mark_notification_read(
        current_user=current_user,
        notification_id=notification_id,
    )

