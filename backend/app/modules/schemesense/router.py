"""SchemeSense API router."""

from uuid import UUID
from fastapi import APIRouter, Depends, Query

from app.api.deps import AuthenticatedUser, get_current_user
from app.database.supabase_client import get_supabase_user_client
from app.modules.schemesense.schemas import SchemeMatchRequest, SchemeSenseEnvelope
from app.modules.schemesense.service import match_schemes_with_gemini
from app.services.business_service import get_business_profile

router = APIRouter(prefix="/schemes", tags=["SchemeSense"])


@router.get("", response_model=SchemeSenseEnvelope)
def list_schemes(
    business_id: UUID = Query(...),
    current_user: AuthenticatedUser = Depends(get_current_user),
) -> SchemeSenseEnvelope:
    """List saved government scheme matches for a business."""
    get_business_profile(current_user, business_id)
    client = get_supabase_user_client(current_user.access_token)
    rows = (
        client.table("government_schemes")
        .select("*")
        .eq("business_id", str(business_id))
        .order("created_at", desc=True)
        .execute()
        .data
        or []
    )
    return SchemeSenseEnvelope(
        business_id=business_id,
        result={"schemes": rows, "total": len(rows)},
        message="Schemes retrieved successfully",
    )


@router.post("/match", response_model=SchemeSenseEnvelope)
def match_schemes(
    payload: SchemeMatchRequest,
    current_user: AuthenticatedUser = Depends(get_current_user),
) -> SchemeSenseEnvelope:
    """Match government schemes and generate document checklists."""
    business = get_business_profile(current_user, payload.business_id)
    result = match_schemes_with_gemini(
        business=business,
        query=payload.query,
        scheme_focus=payload.scheme_focus,
    )
    return SchemeSenseEnvelope(
        business_id=payload.business_id,
        result=result,
        message="Request processed successfully",
    )
