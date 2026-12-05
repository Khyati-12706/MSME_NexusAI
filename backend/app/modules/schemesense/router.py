"""SchemeSense API router (Discovery, Eligibility, Missing Docs, Matching)."""

from typing import Optional
from uuid import UUID
from fastapi import APIRouter, Depends, Query, status

from app.api.deps import AuthenticatedUser, get_current_user
from app.core.exceptions import AppException
from app.database.supabase_client import get_supabase_user_client
from app.modules.schemesense.eligibility_engine import (
    CURATED_SCHEMES,
    evaluate_scheme_eligibility,
)
from app.modules.schemesense.schemas import SchemeMatchRequest, SchemeSenseEnvelope
from app.modules.schemesense.service import match_schemes_with_gemini
from app.services.business_service import get_business_profile

router = APIRouter(prefix="/schemes", tags=["SchemeSense"])


@router.get("", response_model=SchemeSenseEnvelope)
def list_schemes(
    business_id: UUID = Query(...),
    search: Optional[str] = Query(default=None),
    current_user: AuthenticatedUser = Depends(get_current_user),
) -> SchemeSenseEnvelope:
    """List curated verified schemes and saved scheme records."""
    get_business_profile(current_user, business_id)
    client = get_supabase_user_client(current_user.access_token)
    saved = (
        client.table("government_schemes")
        .select("*")
        .eq("business_id", str(business_id))
        .order("created_at", desc=True)
        .execute()
        .data
        or []
    )
    schemes = list(CURATED_SCHEMES) + saved
    if search:
        q = search.strip().lower()
        schemes = [
            s
            for s in schemes
            if q in str(s.get("scheme_name", "")).lower()
            or q in str(s.get("category", "")).lower()
            or q in str(s.get("description", "")).lower()
        ]
    return SchemeSenseEnvelope(
        business_id=business_id,
        result={"schemes": schemes, "total": len(schemes)},
        message="Schemes retrieved successfully",
    )


@router.get("/{scheme_id}/eligibility", response_model=SchemeSenseEnvelope)
def get_scheme_eligibility(
    scheme_id: str,
    business_id: UUID = Query(...),
    current_user: AuthenticatedUser = Depends(get_current_user),
) -> SchemeSenseEnvelope:
    """Run deterministic scheme eligibility and missing document check."""
    business = get_business_profile(current_user, business_id)
    scheme = next((s for s in CURATED_SCHEMES if s["id"] == scheme_id), None)
    if not scheme:
        raise AppException(
            message="Scheme not found.",
            status_code=status.HTTP_404_NOT_FOUND,
            error_code="SCHEME_NOT_FOUND",
        )
    assessment = evaluate_scheme_eligibility(business, scheme)
    return SchemeSenseEnvelope(
        business_id=business_id,
        result=assessment,
        message="Scheme eligibility assessment completed",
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
