"""Notification schemas."""

from datetime import datetime
from typing import Literal, Optional
from uuid import UUID
from pydantic import BaseModel, Field


NotificationType = Literal["info", "success", "warning", "alert"]


class NotificationCreateRequest(BaseModel):
    """Payload to create a notification for a business."""

    business_id: UUID
    title: str = Field(..., min_length=2, max_length=180)
    message: str = Field(..., min_length=2, max_length=1000)
    notification_type: NotificationType = "info"
    source_module: str = Field(default="platform", max_length=50)


class NotificationOut(BaseModel):
    """Notification record returned from Supabase."""

    id: UUID
    business_id: UUID
    title: str
    message: str
    notification_type: str
    source_module: str = "platform"
    is_read: bool
    created_at: datetime


class NotificationListResponse(BaseModel):
    """List of notifications for the authenticated user's business."""

    success: bool = True
    business_id: Optional[UUID] = None
    unread_count: int = 0
    notifications: list[NotificationOut] = Field(default_factory=list)
    message: str = "Notifications retrieved successfully"

