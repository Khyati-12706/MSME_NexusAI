"""Notification management service backed by Supabase."""

from typing import Optional
from uuid import UUID
from fastapi import status
from postgrest.exceptions import APIError

from app.api.deps import AuthenticatedUser
from app.core.exceptions import AppException
from app.database.supabase_client import get_supabase_user_client
from app.schemas.notifications import (
    NotificationCreateRequest,
    NotificationListResponse,
    NotificationOut,
)
from app.services.business_service import get_business_profile, get_primary_business_for_user


def list_notifications(
    current_user: AuthenticatedUser,
    business_id: Optional[UUID] = None,
    limit: int = 25,
) -> NotificationListResponse:
    """List notifications for a specific business or the user's primary business."""
    target_business_id = business_id
    if target_business_id is None:
        primary_business = get_primary_business_for_user(current_user)
        if primary_business is None:
            return NotificationListResponse(
                business_id=None,
                unread_count=0,
                notifications=[],
                message="No business registered yet.",
            )
        target_business_id = primary_business.id

    client = get_supabase_user_client(current_user.access_token)
    try:
        res = (
            client.table("notifications")
            .select("*")
            .eq("business_id", str(target_business_id))
            .order("created_at", desc=True)
            .limit(limit)
            .execute()
        )
        rows = res.data or []
        items = [NotificationOut(**row) for row in rows]
        unread_count = sum(1 for item in items if not item.is_read)
        return NotificationListResponse(
            business_id=target_business_id,
            unread_count=unread_count,
            notifications=items,
            message="Notifications retrieved successfully.",
        )
    except APIError as exc:
        raise AppException(
            message=f"Database error while listing notifications: {exc.message}",
            status_code=status.HTTP_400_BAD_REQUEST,
            error_code="DATABASE_ERROR",
        ) from exc


def create_notification(
    current_user: AuthenticatedUser,
    payload: NotificationCreateRequest,
) -> NotificationOut:
    """Create a notification for an owned business."""
    # Verify business ownership via RLS
    get_business_profile(current_user, payload.business_id)

    client = get_supabase_user_client(current_user.access_token)
    try:
        res = (
            client.table("notifications")
            .insert(
                {
                    "business_id": str(payload.business_id),
                    "title": payload.title.strip(),
                    "message": payload.message.strip(),
                    "notification_type": payload.notification_type,
                    "source_module": payload.source_module.strip() or "platform",
                }
            )
            .execute()
        )
        if not res.data:
            raise AppException(
                message="Unable to create notification.",
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                error_code="NOTIFICATION_CREATE_FAILED",
            )
        return NotificationOut(**res.data[0])
    except APIError as exc:
        raise AppException(
            message=f"Database error while creating notification: {exc.message}",
            status_code=status.HTTP_400_BAD_REQUEST,
            error_code="DATABASE_ERROR",
        ) from exc


def mark_notification_read(
    current_user: AuthenticatedUser,
    notification_id: UUID,
) -> NotificationOut:
    """Mark a single notification as read."""
    client = get_supabase_user_client(current_user.access_token)
    try:
        res = (
            client.table("notifications")
            .update({"is_read": True})
            .eq("id", str(notification_id))
            .execute()
        )
        if not res.data:
            raise AppException(
                message="Notification not found or access denied.",
                status_code=status.HTTP_404_NOT_FOUND,
                error_code="NOTIFICATION_NOT_FOUND",
            )
        return NotificationOut(**res.data[0])
    except APIError as exc:
        raise AppException(
            message=f"Database error while updating notification: {exc.message}",
            status_code=status.HTTP_400_BAD_REQUEST,
            error_code="DATABASE_ERROR",
        ) from exc

