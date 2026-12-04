"""MSME Connect API router (Discovery, Visibility, AI Matching, Collaboration, Workspaces)."""

from typing import Any, Optional
from uuid import UUID
from fastapi import APIRouter, Depends, Query, status

from app.api.deps import AuthenticatedUser, get_current_user
from app.database.supabase_client import get_supabase_user_client
from app.modules.msme_connect.collaboration.service import (
    create_collaboration_request,
    list_collaboration_requests,
    respond_to_invitation,
    send_invitation,
)
from app.modules.msme_connect.matching.matcher import (
    match_businesses_with_ai,
    sanitize_public_business_profile,
)
from app.modules.msme_connect.schemas import (
    CollaborationCreateRequest,
    InvitationCreateRequest,
    InvitationRespondRequest,
    MsmeConnectEnvelope,
    MsmeMatchRequest,
    VisibilityUpdateRequest,
    WorkspaceTaskCreateRequest,
)
from app.modules.msme_connect.workspaces.service import (
    create_workspace_task,
    get_workspace_detail,
    list_workspaces,
)
from app.services.business_service import get_business_profile

router = APIRouter(prefix="/msme", tags=["MSME Connect"])


@router.get("/status")
def msme_connect_status() -> dict[str, object]:
    """Return MSME Connect module readiness."""
    return {
        "success": True,
        "module": "msme_connect",
        "status": "ready",
        "message": "MSME Connect (Discovery, Matching, Collaboration, Workspaces) ready.",
    }


def _load_public_candidates(
    current_user: AuthenticatedUser,
) -> list[dict[str, Any]]:
    client = get_supabase_user_client(current_user.access_token)
    biz_rows = client.table("businesses").select("*").execute().data or []
    cap_rows = client.table("business_capabilities").select("*").execute().data or []
    vis_rows = client.table("business_visibility").select("*").execute().data or []

    cap_map = {str(c["business_id"]): c for c in cap_rows}
    vis_map = {str(v["business_id"]): v for v in vis_rows}

    profiles: list[dict[str, Any]] = []
    for biz in biz_rows:
        bid = str(biz["id"])
        sanitized = sanitize_public_business_profile(
            biz, cap_map.get(bid), vis_map.get(bid)
        )
        if sanitized is not None:
            profiles.append(sanitized)
    return profiles


@router.get("/discover", response_model=MsmeConnectEnvelope)
def discover_businesses(
    business_id: UUID = Query(...),
    industry: Optional[str] = Query(default=None),
    location: Optional[str] = Query(default=None),
    capability: Optional[str] = Query(default=None),
    current_user: AuthenticatedUser = Depends(get_current_user),
) -> MsmeConnectEnvelope:
    """Search privacy-approved MSME profiles by industry, location, or capability."""
    get_business_profile(current_user, business_id)
    candidates = [
        c for c in _load_public_candidates(current_user) if c["business_id"] != str(business_id)
    ]

    if industry:
        ind = industry.strip().lower()
        candidates = [c for c in candidates if ind in c["industry"].lower()]
    if location:
        loc = location.strip().lower()
        candidates = [
            c
            for c in candidates
            if loc in c["location"].lower()
            or loc in c["state"].lower()
            or loc in c["district"].lower()
        ]
    if capability:
        cap = capability.strip().lower()
        candidates = [
            c
            for c in candidates
            if any(
                cap in item.lower()
                for item in (c["products"] + c["services"] + c["machinery"])
            )
        ]

    return MsmeConnectEnvelope(
        business_id=business_id,
        result={"businesses": candidates, "total": len(candidates)},
        message="Businesses discovered successfully",
    )


@router.get("/profile/{target_business_id}", response_model=MsmeConnectEnvelope)
def get_public_msme_profile(
    target_business_id: UUID,
    requester_business_id: UUID = Query(...),
    current_user: AuthenticatedUser = Depends(get_current_user),
) -> MsmeConnectEnvelope:
    """Retrieve a privacy-sanitized public business profile."""
    get_business_profile(current_user, requester_business_id)
    candidates = _load_public_candidates(current_user)
    match = next(
        (c for c in candidates if c["business_id"] == str(target_business_id)), None
    )
    return MsmeConnectEnvelope(
        business_id=requester_business_id,
        result={"profile": match},
        message="Public business profile retrieved" if match else "Profile is private or unavailable",
    )


@router.put("/visibility", response_model=MsmeConnectEnvelope)
def update_profile_visibility(
    payload: VisibilityUpdateRequest,
    current_user: AuthenticatedUser = Depends(get_current_user),
) -> MsmeConnectEnvelope:
    """Update business profile visibility settings."""
    get_business_profile(current_user, payload.business_id)
    client = get_supabase_user_client(current_user.access_token)
    res = (
        client.table("business_visibility")
        .upsert(
            {
                "business_id": str(payload.business_id),
                "visibility_setting": payload.visibility_setting,
                "visible_fields": payload.visible_fields,
            },
            on_conflict="business_id",
        )
        .execute()
    )
    return MsmeConnectEnvelope(
        business_id=payload.business_id,
        result={"visibility": res.data[0] if res.data else {}},
        message="Visibility settings updated successfully",
    )


@router.post("/match", response_model=MsmeConnectEnvelope)
def match_msmes(
    payload: MsmeMatchRequest,
    current_user: AuthenticatedUser = Depends(get_current_user),
) -> MsmeConnectEnvelope:
    """Run deterministic + Groq-assisted supplier/buyer/collaboration matching."""
    requester_biz = get_business_profile(current_user, payload.business_id)
    requester_dict = {
        "business_id": str(requester_biz.id),
        "business_name": requester_biz.business_name,
        "industry": requester_biz.industry,
        "state": requester_biz.state,
        "district": requester_biz.district,
        "products": requester_biz.capabilities.products,
        "services": requester_biz.capabilities.services,
    }
    candidates = _load_public_candidates(current_user)
    matches, ai_source = match_businesses_with_ai(
        requester=requester_dict,
        candidates=candidates,
        query=payload.query,
        match_type=payload.match_type,
        limit=payload.limit,
    )
    return MsmeConnectEnvelope(
        business_id=payload.business_id,
        result={
            "matches": matches,
            "total_matches": len(matches),
            "ai_source": ai_source,
        },
        message="MSME matching completed successfully",
    )


@router.post(
    "/collaboration",
    response_model=MsmeConnectEnvelope,
    status_code=status.HTTP_201_CREATED,
)
def add_collaboration_request(
    payload: CollaborationCreateRequest,
    current_user: AuthenticatedUser = Depends(get_current_user),
) -> MsmeConnectEnvelope:
    """Create a collaboration requirement."""
    created = create_collaboration_request(current_user, payload)
    return MsmeConnectEnvelope(
        business_id=payload.creator_business_id,
        result={"collaboration": created},
        message="Collaboration request created successfully",
    )


@router.get("/collaboration", response_model=MsmeConnectEnvelope)
def get_collaborations(
    business_id: UUID = Query(...),
    current_user: AuthenticatedUser = Depends(get_current_user),
) -> MsmeConnectEnvelope:
    """List collaboration requests for a business."""
    items = list_collaboration_requests(current_user, business_id)
    return MsmeConnectEnvelope(
        business_id=business_id,
        result={"collaborations": items, "total": len(items)},
        message="Collaboration requests retrieved successfully",
    )


@router.post(
    "/invitations",
    response_model=MsmeConnectEnvelope,
    status_code=status.HTTP_201_CREATED,
)
def create_collab_invitation(
    payload: InvitationCreateRequest,
    current_user: AuthenticatedUser = Depends(get_current_user),
) -> MsmeConnectEnvelope:
    """Send a collaboration invitation."""
    inv = send_invitation(current_user, payload)
    return MsmeConnectEnvelope(
        business_id=payload.business_id,
        result={"invitation": inv},
        message="Invitation sent successfully",
    )


@router.put("/invitations/{invitation_id}", response_model=MsmeConnectEnvelope)
def update_collab_invitation(
    invitation_id: UUID,
    payload: InvitationRespondRequest,
    current_user: AuthenticatedUser = Depends(get_current_user),
) -> MsmeConnectEnvelope:
    """Accept, reject, or withdraw a collaboration invitation."""
    inv = respond_to_invitation(current_user, invitation_id, payload)
    return MsmeConnectEnvelope(
        business_id=payload.business_id,
        result={"invitation": inv},
        message=f"Invitation {payload.invitation_status} successfully",
    )


@router.get("/workspaces", response_model=MsmeConnectEnvelope)
def get_workspaces(
    business_id: UUID = Query(...),
    current_user: AuthenticatedUser = Depends(get_current_user),
) -> MsmeConnectEnvelope:
    """List collaboration workspaces for a business."""
    items = list_workspaces(current_user, business_id)
    return MsmeConnectEnvelope(
        business_id=business_id,
        result={"workspaces": items, "total": len(items)},
        message="Workspaces retrieved successfully",
    )


@router.get("/workspaces/{workspace_id}", response_model=MsmeConnectEnvelope)
def get_workspace(
    workspace_id: UUID,
    business_id: UUID = Query(...),
    current_user: AuthenticatedUser = Depends(get_current_user),
) -> MsmeConnectEnvelope:
    """Retrieve workspace details, members, and tasks."""
    get_business_profile(current_user, business_id)
    detail = get_workspace_detail(current_user, workspace_id)
    return MsmeConnectEnvelope(
        business_id=business_id,
        result=detail,
        message="Workspace retrieved successfully",
    )


@router.post(
    "/workspaces/{workspace_id}/tasks",
    response_model=MsmeConnectEnvelope,
    status_code=status.HTTP_201_CREATED,
)
def add_workspace_task(
    workspace_id: UUID,
    payload: WorkspaceTaskCreateRequest,
    current_user: AuthenticatedUser = Depends(get_current_user),
) -> MsmeConnectEnvelope:
    """Create a task inside a collaboration workspace."""
    task = create_workspace_task(current_user, workspace_id, payload)
    return MsmeConnectEnvelope(
        business_id=payload.business_id,
        result={"task": task},
        message="Workspace task created successfully",
    )
