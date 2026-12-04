"""Shared collaboration workspaces and task management for MSME Connect."""

from typing import Any
from uuid import UUID
from fastapi import status
from postgrest.exceptions import APIError

from app.api.deps import AuthenticatedUser
from app.core.exceptions import AppException
from app.database.supabase_client import get_supabase_user_client
from app.modules.msme_connect.schemas import WorkspaceTaskCreateRequest
from app.services.business_service import get_business_profile


def list_workspaces(
    current_user: AuthenticatedUser,
    business_id: UUID,
) -> list[dict[str, Any]]:
    """List collaboration workspaces accessible to the business."""
    get_business_profile(current_user, business_id)
    client = get_supabase_user_client(current_user.access_token)
    try:
        res = (
            client.table("collaboration_workspaces")
            .select("*")
            .order("created_at", desc=True)
            .execute()
        )
        return res.data or []
    except APIError as exc:
        raise AppException(
            message=f"Database error listing workspaces: {exc.message}",
            status_code=status.HTTP_400_BAD_REQUEST,
            error_code="DATABASE_ERROR",
        ) from exc


def get_workspace_detail(
    current_user: AuthenticatedUser,
    workspace_id: UUID,
) -> dict[str, Any]:
    """Return workspace metadata, members, and tasks."""
    client = get_supabase_user_client(current_user.access_token)
    try:
        ws_res = (
            client.table("collaboration_workspaces")
            .select("*")
            .eq("id", str(workspace_id))
            .limit(1)
            .execute()
        )
        if not ws_res.data:
            raise AppException(
                message="Workspace not found or access denied.",
                status_code=status.HTTP_404_NOT_FOUND,
                error_code="WORKSPACE_NOT_FOUND",
            )
        members = (
            client.table("workspace_members")
            .select("*")
            .eq("workspace_id", str(workspace_id))
            .execute()
            .data
            or []
        )
        tasks = (
            client.table("workspace_tasks")
            .select("*")
            .eq("workspace_id", str(workspace_id))
            .execute()
            .data
            or []
        )
        return {
            "workspace": ws_res.data[0],
            "members": members,
            "tasks": tasks,
        }
    except APIError as exc:
        raise AppException(
            message=f"Database error retrieving workspace: {exc.message}",
            status_code=status.HTTP_400_BAD_REQUEST,
            error_code="DATABASE_ERROR",
        ) from exc


def create_workspace_task(
    current_user: AuthenticatedUser,
    workspace_id: UUID,
    payload: WorkspaceTaskCreateRequest,
) -> dict[str, Any]:
    """Create a task inside a collaboration workspace."""
    get_business_profile(current_user, payload.business_id)
    client = get_supabase_user_client(current_user.access_token)
    try:
        res = (
            client.table("workspace_tasks")
            .insert(
                {
                    "workspace_id": str(workspace_id),
                    "assigned_business_id": str(payload.assigned_business_id),
                    "task_title": payload.task_title.strip(),
                    "description": payload.description.strip(),
                    "status": "pending",
                    "deadline": payload.deadline.isoformat()
                    if payload.deadline
                    else None,
                }
            )
            .execute()
        )
        return res.data[0]
    except APIError as exc:
        raise AppException(
            message=f"Database error creating workspace task: {exc.message}",
            status_code=status.HTTP_400_BAD_REQUEST,
            error_code="DATABASE_ERROR",
        ) from exc
