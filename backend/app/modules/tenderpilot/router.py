"""TenderPilot API router."""

from uuid import UUID
from fastapi import APIRouter, Depends, Query

from app.api.deps import AuthenticatedUser, get_current_user
from app.database.supabase_client import get_supabase_user_client
from app.modules.tenderpilot.schemas import TenderAnalyzeRequest, TenderPilotEnvelope
from app.modules.tenderpilot.service import analyze_tender_with_gemini
from app.services.business_service import get_business_profile

router = APIRouter(prefix="/tenders", tags=["TenderPilot"])


@router.get("", response_model=TenderPilotEnvelope)
def list_tenders(
    business_id: UUID = Query(...),
    current_user: AuthenticatedUser = Depends(get_current_user),
) -> TenderPilotEnvelope:
    """List saved tender analyses for a business."""
    get_business_profile(current_user, business_id)
    client = get_supabase_user_client(current_user.access_token)
    rows = (
        client.table("tenders")
        .select("*")
        .eq("business_id", str(business_id))
        .order("created_at", desc=True)
        .execute()
        .data
        or []
    )
    return TenderPilotEnvelope(
        business_id=business_id,
        result={"tenders": rows, "total": len(rows)},
        message="Tenders retrieved successfully",
    )


@router.post("/analyze", response_model=TenderPilotEnvelope)
def analyze_tender(
    payload: TenderAnalyzeRequest,
    current_user: AuthenticatedUser = Depends(get_current_user),
) -> TenderPilotEnvelope:
    """Analyze a tender and assess eligibility for the MSME."""
    business = get_business_profile(current_user, payload.business_id)
    result = analyze_tender_with_gemini(
        business=business,
        query=payload.query,
        tender_reference=payload.tender_reference,
        tender_text=payload.tender_text,
    )
    return TenderPilotEnvelope(
        business_id=payload.business_id,
        result=result,
        message="Request processed successfully",
    )
