"""TenderPilot discovery, private document upload, and analysis routes."""

from uuid import UUID, uuid4

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, UploadFile, status

from pydantic import ValidationError

from app.api.deps import AuthenticatedUser, get_current_user
from app.core.exceptions import AppException
from app.core.logging import get_logger
from app.database.supabase_client import get_supabase_user_client
from app.integrations.llm.base import LLMProviderError
from app.modules.tenderpilot.bid_assistance import (
    build_administrative_outline,
    build_deadline_entry,
    build_preparation_checklist,
    build_technical_outline,
    detect_required_and_missing_documents,
)
from app.modules.tenderpilot.demo_data import DEMO_TENDERS
from app.modules.tenderpilot.eligibility import assess_tender_eligibility
from app.modules.tenderpilot.extraction import (
    TenderDocumentExtractionError,
    extract_tender_pdf,
    extract_tender_pdf_fallback,
    extract_tender_text,
    extract_tender_text_fallback,
)
from app.modules.tenderpilot.schemas import (
    BidWorkspaceUpdateRequest,
    EligibilityAssessment,
    ExtractedTender,
    ExtractionRequest,
    SaveExtractedTenderRequest,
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


def _get_owned_tender(client, business_id: UUID, tender_id: UUID) -> dict:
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
    return response.data[0]


def _get_business_documents(client, business_id: UUID) -> list[dict]:
    response = (
        client.table("business_documents")
        .select("*")
        .eq("business_id", str(business_id))
        .order("created_at", desc=True)
        .execute()
    )
    return response.data or []


def _extract_linked_tender_data(
    docs: list[dict],
    tender_id: UUID,
    document_id: UUID | None = None,
) -> tuple[ExtractedTender | None, str | None]:
    target_doc_id = str(document_id) if document_id else None
    target_tender_id = str(tender_id)
    for row in docs:
        if target_doc_id and str(row.get("id")) == target_doc_id and row.get("extracted_data"):
            try:
                return ExtractedTender.model_validate(row["extracted_data"]), str(row["id"])
            except ValidationError:
                pass
    for row in docs:
        if str(row.get("tender_id") or "") == target_tender_id and row.get("extracted_data"):
            try:
                return ExtractedTender.model_validate(row["extracted_data"]), str(row["id"])
            except ValidationError:
                pass
    return None, target_doc_id


def _get_workspace_row(client, business_id: UUID, tender_id: UUID) -> dict | None:
    response = (
        client.table("tender_bid_workspaces")
        .select("*")
        .eq("business_id", str(business_id))
        .eq("tender_id", str(tender_id))
        .limit(1)
        .execute()
    )
    return response.data[0] if response.data else None


def _build_or_refresh_workspace(
    client,
    business,
    tender_row: dict,
    document_id: UUID | None = None,
    force_refresh: bool = False,
) -> dict:
    business_id = business.id
    tender_id = UUID(str(tender_row["id"]))
    existing = _get_workspace_row(client, business_id, tender_id)
    docs = _get_business_documents(client, business_id)
    resolved_doc_id = (
        document_id
        or (UUID(str(existing["document_id"])) if existing and existing.get("document_id") else None)
    )
    extracted_tender, matched_doc_id = _extract_linked_tender_data(
        docs, tender_id, resolved_doc_id
    )

    existing_prep = existing.get("preparation_checklist") if existing else None
    existing_req_docs = existing.get("required_documents_checklist") if existing else None
    prep_items = build_preparation_checklist(tender_row, extracted_tender, existing_prep)
    req_doc_items, missing_docs = detect_required_and_missing_documents(
        business=business,
        uploaded_documents=docs,
        tender_row=tender_row,
        extracted_tender=extracted_tender,
        existing_checklist=existing_req_docs,
    )

    if existing and existing.get("technical_outline") and not force_refresh:
        technical_outline = existing["technical_outline"]
    else:
        technical_outline = build_technical_outline(
            business,
            tender_row,
            extracted_tender,
            existing.get("technical_outline") if existing else None,
        ).model_dump(mode="json")

    if existing and existing.get("administrative_outline") and not force_refresh:
        administrative_outline = existing["administrative_outline"]
    else:
        administrative_outline = build_administrative_outline(
            business,
            tender_row,
            extracted_tender,
            req_doc_items,
            existing.get("administrative_outline") if existing else None,
        ).model_dump(mode="json")

    payload = {
        "business_id": str(business_id),
        "tender_id": str(tender_id),
        "document_id": matched_doc_id,
        "is_saved": bool(existing.get("is_saved", True)) if existing else True,
        "bid_status": (existing.get("bid_status") if existing else None) or "preparing",
        "preparation_checklist": [item.model_dump(mode="json") for item in prep_items],
        "required_documents_checklist": [item.model_dump(mode="json") for item in req_doc_items],
        "missing_documents": [item.model_dump(mode="json") for item in missing_docs],
        "technical_outline": technical_outline,
        "administrative_outline": administrative_outline,
        "notes": str(existing.get("notes") or "") if existing else "",
    }
    if existing:
        saved = (
            client.table("tender_bid_workspaces")
            .update(payload)
            .eq("id", str(existing["id"]))
            .eq("business_id", str(business_id))
            .execute()
        )
        workspace = (saved.data or [existing])[0]
    else:
        saved = client.table("tender_bid_workspaces").insert(payload).execute()
        workspace = (saved.data or [payload])[0]

    return {
        "workspace": workspace,
        "tender": tender_row,
        "deadline": build_deadline_entry(tender_row, workspace),
        "missing_document_count": len(missing_docs),
        "no_auto_submit_notice": (
            "Bid outlines and checklists are user-reviewed preparation drafts only. "
            "MSME Nexus AI never auto-submits tenders."
        ),
    }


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


@router.get("/saved", response_model=TenderPilotEnvelope)
def list_saved_tenders(
    business_id: UUID = Query(...),
    current_user: AuthenticatedUser = Depends(get_current_user),
) -> TenderPilotEnvelope:
    """List saved tenders with bid preparation progress and missing document counts."""
    get_business_profile(current_user, business_id)
    client = get_supabase_user_client(current_user.access_token)
    ws_response = (
        client.table("tender_bid_workspaces")
        .select("*")
        .eq("business_id", str(business_id))
        .eq("is_saved", True)
        .order("updated_at", desc=True)
        .execute()
    )
    workspaces = ws_response.data or []
    tenders_response = (
        client.table("tenders")
        .select("*")
        .eq("business_id", str(business_id))
        .execute()
    )
    tenders_by_id = {str(row["id"]): row for row in (tenders_response.data or [])}

    saved_items = []
    for ws in workspaces:
        tender_row = tenders_by_id.get(str(ws.get("tender_id")))
        if not tender_row:
            continue
        prep = ws.get("preparation_checklist") or []
        completed_prep = sum(1 for item in prep if item.get("status") == "Completed")
        missing = ws.get("missing_documents") or []
        saved_items.append(
            {
                "tender": tender_row,
                "workspace_id": ws.get("id"),
                "bid_status": ws.get("bid_status", "preparing"),
                "is_saved": True,
                "preparation_total": len(prep),
                "preparation_completed": completed_prep,
                "missing_document_count": len(missing),
                "deadline": build_deadline_entry(tender_row, ws),
                "updated_at": ws.get("updated_at"),
            }
        )

    return TenderPilotEnvelope(
        business_id=business_id,
        result={"saved_tenders": saved_items, "total": len(saved_items)},
        message="Saved tenders retrieved successfully",
    )


@router.get("/deadlines", response_model=TenderPilotEnvelope)
def list_tender_deadlines(
    business_id: UUID = Query(...),
    saved_only: bool = Query(default=False),
    current_user: AuthenticatedUser = Depends(get_current_user),
) -> TenderPilotEnvelope:
    """Track submission deadlines using only actual stored tender dates."""
    get_business_profile(current_user, business_id)
    client = get_supabase_user_client(current_user.access_token)
    tenders_response = (
        client.table("tenders")
        .select("*")
        .eq("business_id", str(business_id))
        .execute()
    )
    ws_response = (
        client.table("tender_bid_workspaces")
        .select("*")
        .eq("business_id", str(business_id))
        .execute()
    )
    ws_by_tender = {str(ws["tender_id"]): ws for ws in (ws_response.data or [])}

    entries = []
    for tender_row in tenders_response.data or []:
        ws = ws_by_tender.get(str(tender_row["id"]))
        if saved_only and not (ws and ws.get("is_saved")):
            continue
        entries.append(build_deadline_entry(tender_row, ws))

    entries.sort(
        key=lambda item: (
            item["submission_deadline_date"] is None,
            item["submission_deadline_date"] or "9999-12-31",
        )
    )
    return TenderPilotEnvelope(
        business_id=business_id,
        result={
            "deadlines": entries,
            "scheduled_count": sum(1 for item in entries if item["submission_deadline_date"] is not None),
            "unscheduled_count": sum(1 for item in entries if item["submission_deadline_date"] is None),
        },
        message="Deadline tracker computed from stored tender dates only.",
    )


@router.post("/save-extracted", response_model=TenderPilotEnvelope, status_code=status.HTTP_201_CREATED)
def save_extracted_tender_to_workspace(
    payload: SaveExtractedTenderRequest,
    current_user: AuthenticatedUser = Depends(get_current_user),
) -> TenderPilotEnvelope:
    """Save an extracted tender into tenders + initialize its Phase 4 bid workspace."""
    business = get_business_profile(current_user, payload.business_id)
    client = get_supabase_user_client(current_user.access_token)
    extracted = payload.extracted_tender

    linked_tender_id: UUID | None = None
    if payload.document_id:
        doc_resp = (
            client.table("business_documents")
            .select("id,tender_id")
            .eq("id", str(payload.document_id))
            .eq("business_id", str(payload.business_id))
            .eq("module_name", "tenderpilot")
            .limit(1)
            .execute()
        )
        if not doc_resp.data:
            raise HTTPException(status_code=404, detail="Tender document not found.")
        if doc_resp.data[0].get("tender_id"):
            linked_tender_id = UUID(str(doc_resp.data[0]["tender_id"]))

    if linked_tender_id:
        tender_row = _get_owned_tender(client, payload.business_id, linked_tender_id)
    else:
        deadline_iso = (
            extracted.submission_deadline.isoformat()
            if extracted.submission_deadline
            else None
        )
        tender_insert = {
            "business_id": str(payload.business_id),
            "tender_reference": extracted.reference_number or "",
            "title": extracted.tender_title or "Uploaded Tender Notice",
            "issuing_authority": extracted.issuing_organisation or "",
            "department": extracted.department or "",
            "location": extracted.location or "",
            "industry": extracted.industry or "",
            "submission_deadline": deadline_iso or "",
            "submission_deadline_date": deadline_iso,
            "required_documents": [item.value for item in extracted.required_documents],
            "source_type": "user_upload",
            "status": "open" if deadline_iso else "unknown",
            "description": extracted.scope_of_work.value if extracted.scope_of_work else "",
            "is_simulated": False,
        }
        created = client.table("tenders").insert(tender_insert).execute()
        if not created.data:
            raise AppException(
                "Could not save extracted tender record.",
                status_code=500,
                error_code="TENDER_SAVE_FAILED",
            )
        tender_row = created.data[0]
        linked_tender_id = UUID(str(tender_row["id"]))
        if payload.document_id:
            _update_extraction_metadata(
                client,
                payload.business_id,
                payload.document_id,
                {
                    "tender_id": str(linked_tender_id),
                    "extracted_data": extracted.model_dump(mode="json"),
                },
            )

    workspace_bundle = _build_or_refresh_workspace(
        client=client,
        business=business,
        tender_row=tender_row,
        document_id=payload.document_id,
        force_refresh=False,
    )
    if payload.is_saved != workspace_bundle["workspace"].get("is_saved"):
        ws_id = workspace_bundle["workspace"]["id"]
        client.table("tender_bid_workspaces").update({"is_saved": payload.is_saved}).eq(
            "id", str(ws_id)
        ).eq("business_id", str(payload.business_id)).execute()
        workspace_bundle["workspace"]["is_saved"] = payload.is_saved
        workspace_bundle["deadline"]["is_saved"] = payload.is_saved

    return TenderPilotEnvelope(
        business_id=payload.business_id,
        result=workspace_bundle,
        message="Extracted tender saved to bid workspace.",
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
    tender_row = _get_owned_tender(client, business_id, tender_id)
    return TenderPilotEnvelope(
        business_id=business_id,
        result={"tender": tender_row},
        message="Tender retrieved successfully",
    )


@router.get("/{tender_id}/bid-workspace", response_model=TenderPilotEnvelope)
def get_bid_workspace(
    tender_id: UUID,
    business_id: UUID = Query(...),
    document_id: UUID | None = Query(default=None),
    current_user: AuthenticatedUser = Depends(get_current_user),
) -> TenderPilotEnvelope:
    """Get or initialize the Phase 4 bid preparation workspace for a tender."""
    business = get_business_profile(current_user, business_id)
    client = get_supabase_user_client(current_user.access_token)
    tender_row = _get_owned_tender(client, business_id, tender_id)
    bundle = _build_or_refresh_workspace(
        client=client,
        business=business,
        tender_row=tender_row,
        document_id=document_id,
        force_refresh=False,
    )
    return TenderPilotEnvelope(
        business_id=business_id,
        result=bundle,
        message="Bid workspace ready. Review all outlines and checklists manually.",
    )


@router.put("/{tender_id}/bid-workspace", response_model=TenderPilotEnvelope)
def update_bid_workspace(
    tender_id: UUID,
    payload: BidWorkspaceUpdateRequest,
    current_user: AuthenticatedUser = Depends(get_current_user),
) -> TenderPilotEnvelope:
    """Persist saved state, checklist item statuses, and edited bid outlines."""
    business = get_business_profile(current_user, payload.business_id)
    client = get_supabase_user_client(current_user.access_token)
    tender_row = _get_owned_tender(client, payload.business_id, tender_id)
    existing = _get_workspace_row(client, payload.business_id, tender_id)
    if not existing:
        existing = _build_or_refresh_workspace(
            client=client,
            business=business,
            tender_row=tender_row,
            document_id=payload.document_id,
        )["workspace"]

    update_fields: dict = {}
    if payload.document_id is not None:
        update_fields["document_id"] = str(payload.document_id)
    if payload.is_saved is not None:
        update_fields["is_saved"] = payload.is_saved
    if payload.bid_status is not None:
        update_fields["bid_status"] = payload.bid_status
    if payload.preparation_checklist is not None:
        update_fields["preparation_checklist"] = [
            item.model_dump(mode="json") for item in payload.preparation_checklist
        ]
    if payload.required_documents_checklist is not None:
        update_fields["required_documents_checklist"] = [
            item.model_dump(mode="json") for item in payload.required_documents_checklist
        ]
    if payload.technical_outline is not None:
        update_fields["technical_outline"] = payload.technical_outline.model_dump(mode="json")
    if payload.administrative_outline is not None:
        update_fields["administrative_outline"] = payload.administrative_outline.model_dump(
            mode="json"
        )
    if payload.notes is not None:
        update_fields["notes"] = payload.notes

    if update_fields:
        saved = (
            client.table("tender_bid_workspaces")
            .update(update_fields)
            .eq("id", str(existing["id"]))
            .eq("business_id", str(payload.business_id))
            .execute()
        )
        workspace = (saved.data or [{**existing, **update_fields}])[0]
    else:
        workspace = existing

    return TenderPilotEnvelope(
        business_id=payload.business_id,
        result={
            "workspace": workspace,
            "tender": tender_row,
            "deadline": build_deadline_entry(tender_row, workspace),
            "missing_document_count": len(workspace.get("missing_documents") or []),
            "no_auto_submit_notice": (
                "Bid outlines and checklists are user-reviewed preparation drafts only. "
                "MSME Nexus AI never auto-submits tenders."
            ),
        },
        message="Bid workspace saved successfully",
    )


@router.post("/{tender_id}/bid-workspace/refresh", response_model=TenderPilotEnvelope)
def refresh_bid_workspace(
    tender_id: UUID,
    business_id: UUID = Query(...),
    document_id: UUID | None = Query(default=None),
    current_user: AuthenticatedUser = Depends(get_current_user),
) -> TenderPilotEnvelope:
    """Re-run missing document detection and draft outlines while keeping checklist statuses."""
    business = get_business_profile(current_user, business_id)
    client = get_supabase_user_client(current_user.access_token)
    tender_row = _get_owned_tender(client, business_id, tender_id)
    bundle = _build_or_refresh_workspace(
        client=client,
        business=business,
        tender_row=tender_row,
        document_id=document_id,
        force_refresh=True,
    )
    return TenderPilotEnvelope(
        business_id=business_id,
        result=bundle,
        message="Missing document check and draft outlines refreshed against current business records.",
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
    except LLMProviderError as exc:
        logger.warning("LLM provider unavailable during extraction (%s); falling back locally.", exc)
        if document_id:
            tender, model_info = extract_tender_pdf_fallback(pdf_bytes, reason=str(exc))
        else:
            assert payload.tender_text is not None
            tender, model_info = extract_tender_text_fallback(payload.tender_text, reason=str(exc))
    except TenderDocumentExtractionError as exc:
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
        raise AppException(
            "Tender extraction returned invalid structured data. The original document is retained.",
            status_code=502,
            error_code="TENDER_EXTRACTION_FAILED",
        ) from exc

    extraction_status = str(model_info.get("extraction_status") or "completed")
    if extraction_status == "fallback":
        source = "local_pdf_fallback" if document_id else "local_text_fallback"

    assessment = assess_tender_eligibility(business, tender)
    if document_id:
        persisted_error = model_info.get("fallback_reason") if extraction_status == "fallback" else None
        try:
            _update_extraction_metadata(
                client,
                payload.business_id,
                document_id,
                {
                    "extraction_status": extraction_status,
                    "extracted_data": tender.model_dump(mode="json"),
                    "extraction_error": persisted_error,
                },
            )
        except Exception as exc:
            if extraction_status == "fallback":
                logger.warning(
                    "Could not persist extraction_status='fallback' (apply migration 008); retrying with 'completed': %s",
                    exc,
                )
                try:
                    _update_extraction_metadata(
                        client,
                        payload.business_id,
                        document_id,
                        {
                            "extraction_status": "completed",
                            "extracted_data": tender.model_dump(mode="json"),
                            "extraction_error": persisted_error,
                        },
                    )
                except Exception as retry_exc:
                    logger.exception("Could not persist TenderPilot extraction result")
                    raise AppException(
                        "Extraction succeeded but could not be saved; retry after checking the database migration.",
                        status_code=500,
                        error_code="EXTRACTION_PERSISTENCE_FAILED",
                    ) from retry_exc
            else:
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
            "extraction_status": extraction_status,
            "extracted_tender": tender.model_dump(mode="json"),
            "eligibility_assessment": assessment.model_dump(mode="json"),
            "model": model_info,
        },
        message=(
            "Gemini extraction was temporarily unavailable; local deterministic fallback was used. "
            "Verify every extracted condition against the original tender PDF."
            if extraction_status == "fallback"
            else "Tender facts extracted and assessed. Verify every condition against the cited source pages."
        ),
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
