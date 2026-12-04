"""Collaboration requests and invitations service for MSME Connect."""

from typing import Any
from uuid import UUID
from fastapi import status
from postgrest.exceptions import APIError

from app.api.deps import AuthenticatedUser
from app.core.exceptions import AppException
from app.database.supabase_client import get_supabase_user_client
from app.modules.msme_connect.schemas import (
    CollaborationCreateRequest,
    InvitationCreateRequest,
    InvitationRespondRequest,
)
from app.services.business_service import get_business_profile


def create_collaboration_request(
    current_user: AuthenticatedUser,
    payload: CollaborationCreateRequest,
) -> dict[str, Any]:
    """Create a collaboration requirement for an owned business."""
    get_business_profile(current_user, payload.creator_business_id)
    client = get_supabase_user_client(current_user.access_token)
    try:
        res = (
            client.table("collaboration_requests")
            .insert(
                {
                    "creator_business_id": str(payload.creator_business_id),
                    "opportunity_title": payload.opportunity_title.strip(),
                    "description": payload.description.strip(),
                    "required_capabilities": [
                        c.strip() for c in payload.required_capabilities if c.strip()
                    ],
                    "status": "draft",
                }
            )
            .execute()
        )
        return res.data[0]
    except APIError as exc:
        raise AppException(
            message=f"Database error creating collaboration request: {exc.message}",
            status_code=status.HTTP_400_BAD_REQUEST,
            error_code="DATABASE_ERROR",
        ) from exc


def list_collaboration_requests(
    current_user: AuthenticatedUser,
    business_id: UUID,
) -> list[dict[str, Any]]:
    """List collaboration requests created by or inviting this business."""
    get_business_profile(current_user, business_id)
    client = get_supabase_user_client(current_user.access_token)
    try:
        res = (
            client.table("collaboration_requests")
            .select("*")
            .order("created_at", desc=True)
            .execute()
        )
        return res.data or []
    except APIError as exc:
        raise AppException(
            message=f"Database error listing collaborations: {exc.message}",
            status_code=status.HTTP_400_BAD_REQUEST,
            error_code="DATABASE_ERROR",
        ) from exc


def send_invitation(
    current_user: AuthenticatedUser,
    payload: InvitationCreateRequest,
) -> dict[str, Any]:
    """Send a collaboration invitation to another MSME."""
    get_business_profile(current_user, payload.business_id)
    client = get_supabase_user_client(current_user.access_token)
    try:
        res = (
            client.table("collaboration_invitations")
            .insert(
                {
                    "collaboration_request_id": str(payload.collaboration_request_id),
                    "invited_business_id": str(payload.invited_business_id),
                    "invitation_status": "pending",
                }
            )
            .execute()
        )
        client.table("collaboration_requests").update(
            {"status": "invitations_sent"}
        ).eq("id", str(payload.collaboration_request_id)).execute()
        return res.data[0]
    except APIError as exc:
        raise AppException(
            message=f"Database error sending invitation: {exc.message}",
            status_code=status.HTTP_400_BAD_REQUEST,
            error_code="DATABASE_ERROR",
        ) from exc


def respond_to_invitation(
    current_user: AuthenticatedUser,
    invitation_id: UUID,
    payload: InvitationRespondRequest,
) -> dict[str, Any]:
    """Accept, reject, or withdraw a collaboration invitation.

    When accepted, ensures a shared collaboration workspace is created with
    both the creator and invited business as members.
    """
    get_business_profile(current_user, payload.business_id)
    client = get_supabase_user_client(current_user.access_token)
    try:
        res = (
            client.table("collaboration_invitations")
            .update({"invitation_status": payload.invitation_status})
            .eq("id", str(invitation_id))
            .execute()
        )
        if not res.data:
            raise AppException(
                message="Invitation not found or access denied.",
                status_code=status.HTTP_404_NOT_FOUND,
                error_code="INVITATION_NOT_FOUND",
            )
        inv = res.data[0]

        if payload.invitation_status == "accepted":
            req_res = (
                client.table("collaboration_requests")
                .select("*")
                .eq("id", inv["collaboration_request_id"])
                .limit(1)
                .execute()
            )
            if req_res.data:
                collab_req = req_res.data[0]
                ws_res = (
                    client.table("collaboration_workspaces")
                    .upsert(
                        {
                            "collaboration_request_id": collab_req["id"],
                            "workspace_name": collab_req["opportunity_title"],
                            "status": "in_progress",
                        },
                        on_conflict="collaboration_request_id",
                    )
                    .execute()
                )
                if ws_res.data:
                    ws_id = ws_res.data[0]["id"]
                    client.table("workspace_members").upsert(
                        [
                            {
                                "workspace_id": ws_id,
                                "business_id": collab_req["creator_business_id"],
                                "role": "lead",
                                "status": "active",
                            },
                            {
                                "workspace_id": ws_id,
                                "business_id": inv["invited_business_id"],
                                "role": "partner",
                                "status": "active",
                            },
                        ],
                        on_conflict="workspace_id,business_id",
                    ).execute()
                client.table("collaboration_requests").update(
                    {"status": "in_progress"}
                ).eq("id", collab_req["id"]).execute()

        return inv
    except APIError as exc:
        raise AppException(
            message=f"Database error updating invitation: {exc.message}",
            status_code=status.HTTP_400_BAD_REQUEST,
            error_code="DATABASE_ERROR",
        ) from exc
