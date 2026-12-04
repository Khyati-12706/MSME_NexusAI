"""Pydantic schemas for MSME Connect (Phases 4-6)."""

from datetime import datetime
from typing import Any, Literal, Optional
from uuid import UUID
from pydantic import BaseModel, Field

VisibilitySetting = Literal["public", "registered_only", "private"]
MatchType = Literal["supplier", "buyer", "collaboration"]
InvitationAction = Literal["accepted", "rejected", "withdrawn"]


class MsmeConnectEnvelope(BaseModel):
    """Standard shared module response envelope."""

    success: bool = True
    module: Literal["msme_connect"] = "msme_connect"
    business_id: UUID
    result: dict[str, Any] = Field(default_factory=dict)
    message: str = "Request processed successfully"


class VisibilityUpdateRequest(BaseModel):
    """Update profile visibility settings."""

    business_id: UUID
    visibility_setting: VisibilitySetting
    visible_fields: list[str] = Field(default_factory=list)


class MsmeMatchRequest(BaseModel):
    """Request payload for POST /api/msme/match."""

    business_id: UUID
    match_type: MatchType = "collaboration"
    query: str = Field(..., min_length=3, max_length=2000)
    filters: dict[str, Any] = Field(default_factory=dict)
    limit: int = Field(default=5, ge=1, le=20)


class CollaborationCreateRequest(BaseModel):
    """Create a collaboration requirement."""

    creator_business_id: UUID
    opportunity_title: str = Field(..., min_length=3, max_length=200)
    description: str = Field(default="", max_length=2000)
    required_capabilities: list[str] = Field(default_factory=list)


class InvitationCreateRequest(BaseModel):
    """Send a collaboration invitation to another MSME."""

    business_id: UUID
    collaboration_request_id: UUID
    invited_business_id: UUID


class InvitationRespondRequest(BaseModel):
    """Accept, reject, or withdraw a collaboration invitation."""

    business_id: UUID
    invitation_status: InvitationAction


class WorkspaceTaskCreateRequest(BaseModel):
    """Create a task inside a shared collaboration workspace."""

    business_id: UUID
    assigned_business_id: UUID
    task_title: str = Field(..., min_length=2, max_length=200)
    description: str = Field(default="", max_length=1000)
    deadline: Optional[datetime] = None
