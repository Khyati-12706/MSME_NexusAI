"""TenderPilot discovery, private document upload, and analysis routes."""

from uuid import UUID, uuid4

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, UploadFile, status

from app.api.deps import AuthenticatedUser, get_current_user
from app.core.exceptions import AppException
from app.core.logging import get_logger
from app.database.supabase_client import get_supabase_user_client
from app.modules.tenderpilot.demo_data import DEMO_TENDERS
from app.integrations.llm.base import LLMProviderError
from app.modules.tenderpilot.eligibility import assess_tender_eligibility
from app.modules.tenderpilot.extraction import (
    TenderDocumentExtractionError,
    extract_tender_pdf,
    extract_tender_text,
)
from app.modules.tenderpilot.schemas import (
    EligibilityAssessment,
    ExtractionRequest,
    TenderAnalyzeRequest,
    TenderMatchRequest,
    TenderPilotEnvelope,
)
from app.modules.tenderpilot.service import analyze_tender_with_gemini
from app.services.business_service import get_business_profile

router = APIRouter(prefix="/tenders", tags=["TenderPilot"])
logger = get_logger(__name__)

DOCUMENT_BUCKET = "msme-documents"
MAX_PDF_BYTES = 15 * 1024 * 1024
MAX_GEMINI_PDF_BYTES = 14 * 1024 * 1024


def _update_extraction_metadata(
    client, business_id: UUID, document_id: UUID, values: dict
) -> None:
    """Update only the current business's TenderPilot document metadata."""
    response = (
        client.table("business_documents")
        .update(values)
        .eq("id", str(document_id))
        .eq("business_id", str(business_id))
        .eq("module_name", "tenderpilot")
        .select("id")
        .execute()
    )
    if not response.data:
        raise RuntimeError("Tender document metadata could not be updated.")


@router.get("", response_model=TenderPilotEnvelope)
def list_tenders(
    business_id: UUID = Query(...),
    search: str | None = Query(default=None, max_length=120),
    industry: str | None = Query(default=None, max_length=100),
    state: str | None = Query(default=None, max_length=100),
    tender_status: str | None = Query(default=None, alias="status", max_length=30),
    limit: int = Query(default=50, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    current_user: AuthenticatedUser = Depends(get_current_user),
) -> TenderPilotEnvelope:
    """List a business's saved/discovery tenders with optional filters."""
    get_business_profile(current_user, business_id)
    client = get_supabase_user_client(current_user.access_token)
    query = client.table("tenders").select("*", count="exact").eq(
        "business_id", str(business_id)
    )
    if search:
        query = query.ilike("title", f"%{search.strip()}%")
    if industry:
        query = query.ilike("industry", f"%{industry.strip()}%")
    if state:
        query = query.ilike("state", f"%{state.strip()}%")
    if tender_status:
        query = query.eq("status", tender_status.strip().lower())
    response = query.order("created_at", desc=True).range(offset, offset + limit - 1).execute()
    rows = response.data or []
    return TenderPilotEnvelope(
        business_id=business_id,
        result={"tenders": rows, "total": response.count or len(rows), "limit": limit, "offset": offset},
        message="Tenders retrieved successfully",
    )


@router.get("/{tender_id}", response_model=TenderPilotEnvelope)
def get_tender(
    tender_id: UUID,
    business_id: UUID = Query(...),
    current_user: AuthenticatedUser = Depends(get_current_user),
) -> TenderPilotEnvelope:
    """Retrieve one tender only when it belongs to the requested business."""
    get_business_profile(current_user, business_id)
    client = get_supabase_user_client(current_user.access_token)
    response = (
        client.table("tenders")
        .select("*")
        .eq("id", str(tender_id))
        .eq("business_id", str(business_id))
        .limit(1)
        .execute()
    )
    if not response.data:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Tender not found.")
    return TenderPilotEnvelope(
        business_id=business_id,
        result={"tender": response.data[0]},
        message="Tender retrieved successfully",
    )


@router.post("/import-demo", response_model=TenderPilotEnvelope, status_code=status.HTTP_201_CREATED)
def import_demo_tenders(
    business_id: UUID = Query(...),
    current_user: AuthenticatedUser = Depends(get_current_user),
) -> TenderPilotEnvelope:
    """Import synthetic, explicitly labelled records into the business workspace."""
    get_business_profile(current_user, business_id)
    client = get_supabase_user_client(current_user.access_token)
    existing_response = (
        client.table("tenders")
        .select("tender_reference")
        .eq("business_id", str(business_id))
        .execute()
    )
    existing_refs = {
        row.get("tender_reference") for row in (existing_response.data or [])
    }
    imported: list[dict] = []
    skipped = 0
    for demo_tender in DEMO_TENDERS:
        if demo_tender["tender_reference"] in existing_refs:
            skipped += 1
            continue
        response = (
            client.table("tenders")
            .insert({"business_id": str(business_id), **demo_tender})
            .execute()
        )
        if response.data:
            imported.extend(response.data)
            existing_refs.add(demo_tender["tender_reference"])
    return TenderPilotEnvelope(
        business_id=business_id,
        result={
            "imported": len(imported),
            "skipped_existing": skipped,
            "tenders": imported,
            "dataset_label": "Illustrative demo data — not live government tenders",
        },
        message="Illustrative demo tender records imported",
    )


@router.post("/upload", response_model=TenderPilotEnvelope, status_code=status.HTTP_201_CREATED)
def upload_tender_pdf(
    business_id: UUID = Form(...),
    file: UploadFile = File(...),
    tender_id: UUID | None = Form(default=None),
    current_user: AuthenticatedUser = Depends(get_current_user),
) -> TenderPilotEnvelope:
    """Store a private PDF in the shared bucket and record owner-scoped metadata."""
    get_business_profile(current_user, business_id)
    client = get_supabase_user_client(current_user.access_token)

    if tender_id:
        tender_response = (
            client.table("tenders")
            .select("id")
            .eq("id", str(tender_id))
            .eq("business_id", str(business_id))
            .limit(1)
            .execute()
        )
        if not tender_response.data:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Tender not found.")

    contents = file.file.read(MAX_PDF_BYTES + 1)
    if not contents:
        raise AppException("The uploaded PDF is empty.", status_code=400, error_code="EMPTY_FILE")
    if len(contents) > MAX_PDF_BYTES:
        raise AppException("PDF must be 15 MB or smaller.", status_code=413, error_code="FILE_TOO_LARGE")
    if b"%PDF-" not in contents[:1024]:
        raise AppException("The uploaded file is not a valid PDF.", status_code=400, error_code="INVALID_PDF")

    original_name = (file.filename or "tender.pdf").replace("\\", "/").rsplit("/", 1)[-1]
    original_name = original_name[:255] or "tender.pdf"
    document_id = uuid4()
    storage_path = f"{business_id}/tenderpilot/{document_id}.pdf"
    storage = client.storage.from_(DOCUMENT_BUCKET)
    try:
        storage.upload(
            storage_path,
            contents,
            {"content-type": "application/pdf", "upsert": False},
        )
    except Exception as exc:
        logger.exception("TenderPilot PDF upload failed")
        raise AppException(
            "Could not store the PDF in private Supabase Storage.",
            status_code=502,
            error_code="STORAGE_UPLOAD_FAILED",
        ) from exc

    document_row = {
        "id": str(document_id),
        "business_id": str(business_id),
        "module_name": "tenderpilot",
        "document_type": "tender_pdf",
        "storage_bucket": DOCUMENT_BUCKET,
        "storage_path": storage_path,
        "file_name": original_name,
        "mime_type": "application/pdf",
        "file_size_bytes": len(contents),
        "uploaded_by": str(current_user.id),
        "tender_id": str(tender_id) if tender_id else None,
    }
    try:
        saved = client.table("business_documents").insert(document_row).execute()
        if not saved.data:
            raise RuntimeError("Supabase did not return the saved document metadata.")
    except Exception as exc:
        try:
            storage.remove([storage_path])
        except Exception:
            logger.exception("Could not clean up uploaded tender PDF after metadata failure")
        logger.exception("TenderPilot document metadata insert failed")
        raise AppException(
            "The PDF was uploaded, but its metadata could not be saved.",
            status_code=500,
            error_code="DOCUMENT_METADATA_SAVE_FAILED",
        ) from exc

    return TenderPilotEnvelope(
        business_id=business_id,
        result={
            "document_id": str(document_id),
            "business_id": str(business_id),
            "tender_id": str(tender_id) if tender_id else None,
            "file_name": original_name,
            "mime_type": "application/pdf",
            "file_size_bytes": len(contents),
            "storage_bucket": DOCUMENT_BUCKET,
            "extraction_status": "not_started",
        },
        message="Tender document uploaded securely; extraction is not part of this phase.",
    )


@router.post("/extract", response_model=TenderPilotEnvelope)
def extract_tender_document(
    payload: ExtractionRequest,
    current_user: AuthenticatedUser = Depends(get_current_user),
) -> TenderPilotEnvelope:
    """Extract tender facts from an owned private PDF or supplied tender text."""
    business = get_business_profile(current_user, payload.business_id)
    client = get_supabase_user_client(current_user.access_token)
    document_id = payload.document_id
    source = "user_supplied_text"

    if document_id:
        document_response = (
            client.table("business_documents")
            .select("id,business_id,module_name,document_type,storage_bucket,storage_path")
            .eq("id", str(document_id))
            .eq("business_id", str(payload.business_id))
            .eq("module_name", "tenderpilot")
            .eq("document_type", "tender_pdf")
            .limit(1)
            .execute()
        )
        if not document_response.data:
            raise HTTPException(status_code=404, detail="Tender document not found.")
        document = document_response.data[0]
        expected_prefix = f"{payload.business_id}/tenderpilot/"
        if (
            document.get("storage_bucket") != DOCUMENT_BUCKET
            or not str(document.get("storage_path", "")).startswith(expected_prefix)
            or not str(document.get("storage_path", "")).lower().endswith(".pdf")
        ):
            raise HTTPException(status_code=404, detail="Tender document not found.")

        try:
            _update_extraction_metadata(
                client,
                payload.business_id,
                document_id,
                {"extraction_status": "processing", "extraction_error": None},
            )
            pdf_bytes = client.storage.from_(DOCUMENT_BUCKET).download(
                document["storage_path"]
            )
        except Exception as exc:
            logger.exception("Could not retrieve private TenderPilot PDF")
            try:
                _update_extraction_metadata(
                    client,
                    payload.business_id,
                    document_id,
                    {
                        "extraction_status": "failed",
                        "extraction_error": "Private document retrieval failed.",
                    },
                )
            except Exception:
                logger.exception("Could not update TenderPilot document failure state")
            raise AppException(
                "Could not retrieve the private tender PDF.",
                status_code=502,
                error_code="DOCUMENT_RETRIEVAL_FAILED",
            ) from exc

        if not isinstance(pdf_bytes, bytes):
            try:
                _update_extraction_metadata(
                    client,
                    payload.business_id,
                    document_id,
                    {
                        "extraction_status": "failed",
                        "extraction_error": "Private storage returned an unsupported payload.",
                    },
                )
            except Exception:
                logger.exception("Could not update invalid TenderPilot document state")
            raise AppException(
                "Private storage returned an unsupported PDF payload.",
                status_code=502,
                error_code="DOCUMENT_RETRIEVAL_FAILED",
            )
        if len(pdf_bytes) > MAX_GEMINI_PDF_BYTES:
            try:
                _update_extraction_metadata(
                    client,
                    payload.business_id,
                    document_id,
                    {
                        "extraction_status": "failed",
                        "extraction_error": "PDF exceeds the Gemini inline input limit.",
                    },
                )
            except Exception:
                logger.exception("Could not update oversized TenderPilot document state")
            raise AppException(
                "PDF is too large for this extraction request. Upload a PDF no larger than 14 MB.",
                status_code=413,
                error_code="PDF_TOO_LARGE_FOR_EXTRACTION",
            )
        if b"%PDF-" not in pdf_bytes[:1024]:
            try:
                _update_extraction_metadata(
                    client,
                    payload.business_id,
                    document_id,
                    {
                        "extraction_status": "failed",
                        "extraction_error": "Stored document does not have a PDF signature.",
                    },
                )
            except Exception:
                logger.exception("Could not update invalid TenderPilot PDF state")
            raise AppException(
                "Stored document does not have a valid PDF signature.",
                status_code=400,
                error_code="INVALID_PDF",
            )
        source = "gemini_pdf"
    else:
        pdf_bytes = b""

    try:
        if document_id:
            tender, model_info = extract_tender_pdf(pdf_bytes)
        else:
            assert payload.tender_text is not None
            tender, model_info = extract_tender_text(payload.tender_text)
    except (LLMProviderError, TenderDocumentExtractionError) as exc:
        if document_id:
            try:
                _update_extraction_metadata(
                    client,
                    payload.business_id,
                    document_id,
                    {
                        "extraction_status": "failed",
                        "extraction_error": "Tender extraction failed; original PDF retained.",
                    },
                )
            except Exception:
                logger.exception("Could not update TenderPilot extraction failure state")
        status_code = 503 if isinstance(exc, LLMProviderError) and exc.status_code == 503 else 502
        raise AppException(
            "Tender extraction is unavailable or returned invalid structured data. The original document is retained.",
            status_code=status_code,
            error_code="TENDER_EXTRACTION_FAILED",
        ) from exc

    assessment = assess_tender_eligibility(business, tender)
    if document_id:
        try:
            _update_extraction_metadata(
                client,
                payload.business_id,
                document_id,
                {
                    "extraction_status": "completed",
                    "extracted_data": tender.model_dump(mode="json"),
                    "extraction_error": None,
                },
            )
        except Exception as exc:
            logger.exception("Could not persist TenderPilot extraction result")
            raise AppException(
                "Extraction succeeded but could not be saved; retry after checking the database migration.",
                status_code=500,
                error_code="EXTRACTION_PERSISTENCE_FAILED",
            ) from exc

    return TenderPilotEnvelope(
        business_id=payload.business_id,
        result={
            "document_id": str(document_id) if document_id else None,
            "source": source,
            "extracted_tender": tender.model_dump(mode="json"),
            "eligibility_assessment": assessment.model_dump(mode="json"),
            "model": model_info,
        },
        message="Tender facts extracted and assessed. Verify every condition against the cited source pages.",
    )


@router.post("/match", response_model=TenderPilotEnvelope)
def match_tender(
    payload: TenderMatchRequest,
    current_user: AuthenticatedUser = Depends(get_current_user),
) -> TenderPilotEnvelope:
    """Apply deterministic match and eligibility rules to structured tender facts."""
    business = get_business_profile(current_user, payload.business_id)
    assessment: EligibilityAssessment = assess_tender_eligibility(
        business, payload.tender
    )
    return TenderPilotEnvelope(
        business_id=payload.business_id,
        result={
            "eligibility_assessment": assessment.model_dump(mode="json"),
            "extracted_tender": payload.tender.model_dump(mode="json"),
        },
        message="Rule-based tender assessment completed; unknown requirements remain unverified.",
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
