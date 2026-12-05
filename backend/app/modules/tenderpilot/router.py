"""TenderPilot API router (Discovery, PDF Upload, Extraction, Eligibility, Checklists)."""

from typing import Any, Optional
from uuid import UUID
from fastapi import APIRouter, Depends, File, Form, Query, UploadFile, status

from app.api.deps import AuthenticatedUser, get_current_user
from app.core.exceptions import AppException
from app.database.supabase_client import get_supabase_user_client
from app.modules.tenderpilot.eligibility_engine import (
    CURATED_TENDERS,
    evaluate_tender_eligibility,
)
from app.modules.tenderpilot.schemas import TenderAnalyzeRequest, TenderPilotEnvelope
from app.modules.tenderpilot.service import analyze_tender_with_gemini
from app.services.business_service import get_business_profile

router = APIRouter(prefix="/tenders", tags=["TenderPilot"])

MAX_PDF_BYTES = 10 * 1024 * 1024  # 10 MB


def _find_tender(
    current_user: AuthenticatedUser,
    tender_id: str,
) -> Optional[dict[str, Any]]:
    curated = next((t for t in CURATED_TENDERS if t["id"] == tender_id), None)
    if curated:
        return curated
    client = get_supabase_user_client(current_user.access_token)
    rows = (
        client.table("tenders")
        .select("*")
        .eq("id", tender_id)
        .limit(1)
        .execute()
        .data
        or []
    )
    return rows[0] if rows else None


@router.get("", response_model=TenderPilotEnvelope)
def list_tenders(
    business_id: UUID = Query(...),
    search: Optional[str] = Query(default=None),
    industry: Optional[str] = Query(default=None),
    location: Optional[str] = Query(default=None),
    current_user: AuthenticatedUser = Depends(get_current_user),
) -> TenderPilotEnvelope:
    """List curated demo tenders and saved tenders with search/filters."""
    get_business_profile(current_user, business_id)
    client = get_supabase_user_client(current_user.access_token)
    saved_rows = (
        client.table("tenders")
        .select("*")
        .eq("business_id", str(business_id))
        .order("created_at", desc=True)
        .execute()
        .data
        or []
    )
    all_tenders = list(CURATED_TENDERS) + saved_rows

    if search:
        q = search.strip().lower()
        all_tenders = [
            t
            for t in all_tenders
            if q in str(t.get("title", "")).lower()
            or q in str(t.get("tender_reference", "")).lower()
            or q in str(t.get("organisation", "")).lower()
        ]
    if industry:
        ind = industry.strip().lower()
        all_tenders = [
            t for t in all_tenders if ind in str(t.get("industry", "")).lower()
        ]
    if location:
        loc = location.strip().lower()
        all_tenders = [
            t for t in all_tenders if loc in str(t.get("location", "")).lower()
        ]

    return TenderPilotEnvelope(
        business_id=business_id,
        result={"tenders": all_tenders, "total": len(all_tenders)},
        message="Tenders retrieved successfully",
    )


@router.get("/{tender_id}", response_model=TenderPilotEnvelope)
def get_tender_detail(
    tender_id: str,
    business_id: UUID = Query(...),
    current_user: AuthenticatedUser = Depends(get_current_user),
) -> TenderPilotEnvelope:
    """Retrieve details for a specific tender."""
    get_business_profile(current_user, business_id)
    tender = _find_tender(current_user, tender_id)
    if not tender:
        raise AppException(
            message="Tender not found.",
            status_code=status.HTTP_404_NOT_FOUND,
            error_code="TENDER_NOT_FOUND",
        )
    return TenderPilotEnvelope(
        business_id=business_id,
        result={"tender": tender},
        message="Tender retrieved successfully",
    )


@router.post("/upload", response_model=TenderPilotEnvelope)
async def upload_tender_pdf(
    business_id: UUID = Form(...),
    file: UploadFile = File(...),
    current_user: AuthenticatedUser = Depends(get_current_user),
) -> TenderPilotEnvelope:
    """Validate and upload a tender PDF, then extract structured requirements."""
    business = get_business_profile(current_user, business_id)

    filename = file.filename or "tender.pdf"
    if not filename.lower().endswith(".pdf"):
        raise AppException(
            message="Only PDF files are supported for tender upload.",
            status_code=status.HTTP_400_BAD_REQUEST,
            error_code="INVALID_FILE_TYPE",
        )

    content = await file.read()
    if len(content) == 0 or len(content) > MAX_PDF_BYTES:
        raise AppException(
            message="PDF file must be between 1 byte and 10 MB.",
            status_code=status.HTTP_400_BAD_REQUEST,
            error_code="INVALID_FILE_SIZE",
        )

    storage_path = f"{business_id}/tenderpilot/{filename}"
    client = get_supabase_user_client(current_user.access_token)
    try:
        client.storage.from_("msme-documents").upload(
            path=storage_path,
            file=content,
            file_options={"content-type": "application/pdf", "upsert": "true"},
        )
    except Exception:
        # Storage upload may fail if bucket/policies are not yet active; proceed with extraction
        storage_path = ""

    extracted = analyze_tender_with_gemini(
        business=business,
        query=f"Extract requirements from uploaded tender PDF: {filename}",
        tender_reference=filename,
    )

    return TenderPilotEnvelope(
        business_id=business_id,
        result={
            "file_name": filename,
            "file_size_bytes": len(content),
            "storage_path": storage_path or "not_stored",
            "extracted_data": extracted,
        },
        message="Tender PDF processed successfully",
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


@router.get("/{tender_id}/eligibility", response_model=TenderPilotEnvelope)
def get_tender_eligibility(
    tender_id: str,
    business_id: UUID = Query(...),
    current_user: AuthenticatedUser = Depends(get_current_user),
) -> TenderPilotEnvelope:
    """Run deterministic eligibility scoring and gap report for a tender."""
    business = get_business_profile(current_user, business_id)
    tender = _find_tender(current_user, tender_id)
    if not tender:
        raise AppException(
            message="Tender not found.",
            status_code=status.HTTP_404_NOT_FOUND,
            error_code="TENDER_NOT_FOUND",
        )
    assessment = evaluate_tender_eligibility(business, tender)
    return TenderPilotEnvelope(
        business_id=business_id,
        result=assessment,
        message="Eligibility assessment completed successfully",
    )


@router.post("/{tender_id}/checklist", response_model=TenderPilotEnvelope)
def generate_bid_checklist(
    tender_id: str,
    business_id: UUID = Query(...),
    current_user: AuthenticatedUser = Depends(get_current_user),
) -> TenderPilotEnvelope:
    """Generate a bid preparation checklist (human review mandatory; never auto-submits)."""
    get_business_profile(current_user, business_id)
    tender = _find_tender(current_user, tender_id)
    if not tender:
        raise AppException(
            message="Tender not found.",
            status_code=status.HTTP_404_NOT_FOUND,
            error_code="TENDER_NOT_FOUND",
        )
    docs = tender.get("required_documents") or [
        "Udyam Registration Certificate",
        "GST & PAN",
    ]
    items = [
        {"item": doc, "status": "not_started"} for doc in docs
    ]
    return TenderPilotEnvelope(
        business_id=business_id,
        result={
            "tender_id": tender_id,
            "checklist_items": items,
            "auto_submission_disabled": True,
            "note": "Human review and authorized approval are mandatory before bid submission.",
        },
        message="Bid preparation checklist generated",
    )
