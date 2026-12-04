"""SchemeSense Phase 5 & 6 discovery, PDF extraction, eligibility, and recommendation routes."""

from uuid import UUID, uuid4
from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, UploadFile, status

from app.api.deps import AuthenticatedUser, get_current_user
from app.core.exceptions import AppException
from app.core.logging import get_logger
from app.database.supabase_client import get_supabase_user_client
from app.integrations.llm.base import LLMProviderError
from app.modules.schemesense.curated_data import CURATED_SCHEMES
from app.modules.schemesense.eligibility import assess_scheme_eligibility
from app.modules.schemesense.application_assistance import (
    build_application_checklist,
    build_application_documents,
    build_deadline_entry,
    calculate_application_progress,
)
from app.modules.schemesense.extraction import (
    SchemeDocumentExtractionError,
    extract_scheme_pdf,
    extract_scheme_pdf_fallback,
    extract_scheme_text,
    extract_scheme_text_fallback,
)
from app.modules.schemesense.schemas import (
    SaveExtractedSchemeRequest,
    SchemeEligibilityAssessment,
    SchemeExtractionRequest,
    SchemeMatchRequest,
    SchemeApplicationWorkspaceUpdateRequest,
    SchemeApplicationChecklistItem,
    SchemeApplicationDocumentItem,
    SchemeSenseEnvelope,
)
from app.modules.schemesense.service import match_schemes_with_gemini
from app.services.business_service import get_business_profile

router = APIRouter(prefix="/schemes", tags=["SchemeSense"])
logger = get_logger(__name__)

DOCUMENT_BUCKET = "msme-documents"
MAX_PDF_BYTES = 15 * 1024 * 1024
MAX_GEMINI_PDF_BYTES = 14 * 1024 * 1024


def _get_owned_scheme(client, business_id: UUID, scheme_id: UUID) -> dict:
    response = (
        client.table("government_schemes")
        .select("*")
        .eq("id", str(scheme_id))
        .eq("business_id", str(business_id))
        .limit(1)
        .execute()
    )
    if not response.data:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Scheme not found.",
        )
    return response.data[0]


def _get_application_workspace(
    client, business_id: UUID, scheme_id: UUID
) -> dict | None:
    response = (
        client.table("scheme_application_workspaces")
        .select("*")
        .eq("business_id", str(business_id))
        .eq("scheme_id", str(scheme_id))
        .limit(1)
        .execute()
    )
    return (response.data or [None])[0]




def _get_business_documents(client, business_id: UUID) -> list[dict]:
    response = (
        client.table("business_documents")
        .select("*")
        .eq("business_id", str(business_id))
        .order("created_at", desc=True)
        .execute()
    )
    return response.data or []


def _update_scheme_document_metadata(
    client, business_id: UUID, document_id: UUID, values: dict
) -> None:
    response = (
        client.table("business_documents")
        .update(values)
        .eq("id", str(document_id))
        .eq("business_id", str(business_id))
        .eq("module_name", "schemesense")
        .select("id")
        .execute()
    )
    if not response.data:
        raise RuntimeError("Scheme document metadata could not be updated.")


def _persist_scheme_match(
    client,
    business_id: UUID,
    scheme_id: UUID,
    assessment: SchemeEligibilityAssessment,
) -> dict:
    existing_resp = (
        client.table("scheme_matches")
        .select("*")
        .eq("business_id", str(business_id))
        .eq("scheme_id", str(scheme_id))
        .limit(1)
        .execute()
    )
    payload = {
        "scheme_id": str(scheme_id),
        "business_id": str(business_id),
        "match_score": assessment.match_score,
        "score_coverage": assessment.score_coverage,
        "eligibility_status": assessment.eligibility_status,
        "factors": [f.model_dump(mode="json") for f in assessment.factors],
        "criteria": [c.model_dump(mode="json") for c in assessment.criteria],
        "missing_information": assessment.missing_information,
        "missing_documents": [d.model_dump(mode="json") for d in assessment.missing_documents],
        "recommendation_reasons": assessment.recommendation_reasons,
        "match_explanation": assessment.match_explanation,
    }
    if existing_resp.data:
        existing_id = existing_resp.data[0]["id"]
        saved = (
            client.table("scheme_matches")
            .update(payload)
            .eq("id", str(existing_id))
            .eq("business_id", str(business_id))
            .execute()
        )
        return (saved.data or [existing_resp.data[0]])[0]
    saved = client.table("scheme_matches").insert(payload).execute()
    return (saved.data or [payload])[0]


@router.get("", response_model=SchemeSenseEnvelope)
def list_schemes(
    business_id: UUID = Query(...),
    search: str | None = Query(default=None, max_length=120),
    category: str | None = Query(default=None, max_length=100),
    industry: str | None = Query(default=None, max_length=100),
    state: str | None = Query(default=None, max_length=100),
    business_size: str | None = Query(default=None, max_length=50),
    scheme_status: str | None = Query(default=None, alias="status", max_length=30),
    limit: int = Query(default=50, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    current_user: AuthenticatedUser = Depends(get_current_user),
) -> SchemeSenseEnvelope:
    """List government schemes in the business's workspace with optional filters."""
    get_business_profile(current_user, business_id)
    client = get_supabase_user_client(current_user.access_token)
    query = client.table("government_schemes").select("*").eq("business_id", str(business_id))
    if search:
        query = query.ilike("scheme_name", f"%{search.strip()}%")
    if category:
        query = query.ilike("category", f"%{category.strip()}%")
    if industry:
        query = query.ilike("industry", f"%{industry.strip()}%")
    if state:
        query = query.ilike("location_requirements", f"%{state.strip()}%")
    if scheme_status:
        query = query.eq("status", scheme_status.strip().lower())

    rows = query.order("created_at", desc=True).execute().data or []

    if business_size:
        target_size = business_size.strip().casefold()
        rows = [
            row
            for row in rows
            if not row.get("business_size_requirements")
            or any(
                target_size == str(size).casefold()
                for size in (row.get("business_size_requirements") or [])
            )
        ]

    overview = {
        "total_available": len(rows),
        "current_count": sum(1 for row in rows if row.get("status") == "current"),
        "upcoming_count": sum(1 for row in rows if row.get("status") == "upcoming"),
        "closed_count": sum(1 for row in rows if row.get("status") == "closed"),
        "unverified_count": sum(
            1 for row in rows if (row.get("status") or "unverified") == "unverified"
        ),
    }
    paged = rows[offset : offset + limit]
    return SchemeSenseEnvelope(
        business_id=business_id,
        result={
            "schemes": paged,
            "total": len(rows),
            "limit": limit,
            "offset": offset,
            "overview": overview,
        },
        message="Schemes retrieved successfully",
    )


@router.post("/import-curated", response_model=SchemeSenseEnvelope, status_code=status.HTTP_201_CREATED)
def import_curated_schemes(
    business_id: UUID = Query(...),
    current_user: AuthenticatedUser = Depends(get_current_user),
) -> SchemeSenseEnvelope:
    """Import curated Indian MSME scheme records idempotently into the workspace."""
    get_business_profile(current_user, business_id)
    client = get_supabase_user_client(current_user.access_token)
    existing_rows = (
        client.table("government_schemes")
        .select("scheme_code,scheme_name")
        .eq("business_id", str(business_id))
        .execute()
        .data
        or []
    )
    existing_codes = {
        str(row.get("scheme_code") or "").strip()
        for row in existing_rows
        if row.get("scheme_code")
    }
    existing_names = {
        str(row.get("scheme_name") or "").strip().casefold()
        for row in existing_rows
        if row.get("scheme_name")
    }

    imported: list[dict] = []
    skipped = 0
    for scheme in CURATED_SCHEMES:
        code = str(scheme.get("scheme_code") or "").strip()
        name_key = str(scheme.get("scheme_name") or "").strip().casefold()
        if (code and code in existing_codes) or (name_key and name_key in existing_names):
            skipped += 1
            continue
        response = (
            client.table("government_schemes")
            .insert({"business_id": str(business_id), **scheme})
            .execute()
        )
        if response.data:
            imported.extend(response.data)
            if code:
                existing_codes.add(code)
            if name_key:
                existing_names.add(name_key)

    return SchemeSenseEnvelope(
        business_id=business_id,
        result={
            "imported": len(imported),
            "skipped_existing": skipped,
            "schemes": imported,
            "dataset_label": (
                "Curated Indian MSME scheme reference — verify live guidelines on official portals before applying"
            ),
        },
        message="Curated MSME scheme dataset imported into workspace",
    )


@router.post("/upload", response_model=SchemeSenseEnvelope, status_code=status.HTTP_201_CREATED)
def upload_scheme_pdf(
    business_id: UUID = Form(...),
    file: UploadFile = File(...),
    scheme_id: UUID | None = Form(default=None),
    current_user: AuthenticatedUser = Depends(get_current_user),
) -> SchemeSenseEnvelope:
    """Store an official scheme PDF privately under business storage and record metadata."""
    get_business_profile(current_user, business_id)
    client = get_supabase_user_client(current_user.access_token)

    if scheme_id:
        _get_owned_scheme(client, business_id, scheme_id)

    contents = file.file.read(MAX_PDF_BYTES + 1)
    if not contents:
        raise AppException("The uploaded PDF is empty.", status_code=400, error_code="EMPTY_FILE")
    if len(contents) > MAX_PDF_BYTES:
        raise AppException("PDF must be 15 MB or smaller.", status_code=413, error_code="FILE_TOO_LARGE")
    if b"%PDF-" not in contents[:1024]:
        raise AppException("The uploaded file is not a valid PDF.", status_code=400, error_code="INVALID_PDF")

    original_name = (file.filename or "scheme.pdf").replace("\\", "/").rsplit("/", 1)[-1]
    original_name = original_name[:255] or "scheme.pdf"
    document_id = uuid4()
    storage_path = f"{business_id}/schemesense/{document_id}.pdf"
    storage = client.storage.from_(DOCUMENT_BUCKET)
    try:
        storage.upload(
            storage_path,
            contents,
            {"content-type": "application/pdf", "upsert": False},
        )
    except Exception as exc:
        logger.exception("SchemeSense PDF upload failed")
        raise AppException(
            "Could not store the scheme PDF in private Supabase Storage.",
            status_code=502,
            error_code="STORAGE_UPLOAD_FAILED",
        ) from exc

    doc_row = {
        "id": str(document_id),
        "business_id": str(business_id),
        "module_name": "schemesense",
        "document_type": "scheme_pdf",
        "storage_bucket": DOCUMENT_BUCKET,
        "storage_path": storage_path,
        "file_name": original_name,
        "mime_type": "application/pdf",
        "file_size_bytes": len(contents),
        "uploaded_by": str(current_user.id),
        "scheme_id": str(scheme_id) if scheme_id else None,
    }
    try:
        saved = client.table("business_documents").insert(doc_row).execute()
        if not saved.data:
            raise RuntimeError("Supabase did not return saved document metadata.")
    except Exception as exc:
        try:
            storage.remove([storage_path])
        except Exception:
            logger.exception("Could not clean up uploaded scheme PDF after metadata failure")
        logger.exception("SchemeSense document metadata insert failed")
        raise AppException(
            "The PDF was uploaded, but its metadata could not be saved.",
            status_code=500,
            error_code="DOCUMENT_METADATA_SAVE_FAILED",
        ) from exc

    return SchemeSenseEnvelope(
        business_id=business_id,
        result={
            "document_id": str(document_id),
            "business_id": str(business_id),
            "scheme_id": str(scheme_id) if scheme_id else None,
            "file_name": original_name,
            "mime_type": "application/pdf",
            "file_size_bytes": len(contents),
            "storage_bucket": DOCUMENT_BUCKET,
            "extraction_status": "not_started",
        },
        message="Scheme document uploaded securely and ready for extraction.",
    )


@router.post("/extract", response_model=SchemeSenseEnvelope)
def extract_scheme_document(
    payload: SchemeExtractionRequest,
    current_user: AuthenticatedUser = Depends(get_current_user),
) -> SchemeSenseEnvelope:
    """Extract scheme facts from an owned PDF or supplied scheme text, then assess fit."""
    business = get_business_profile(current_user, payload.business_id)
    client = get_supabase_user_client(current_user.access_token)
    document_id = payload.document_id
    source = "user_supplied_text"
    pdf_bytes = b""

    if document_id:
        doc_resp = (
            client.table("business_documents")
            .select("id,business_id,module_name,document_type,storage_bucket,storage_path")
            .eq("id", str(document_id))
            .eq("business_id", str(payload.business_id))
            .eq("module_name", "schemesense")
            .eq("document_type", "scheme_pdf")
            .limit(1)
            .execute()
        )
        if not doc_resp.data:
            raise HTTPException(status_code=404, detail="Scheme document not found.")
        doc = doc_resp.data[0]
        expected_prefix = f"{payload.business_id}/schemesense/"
        if (
            doc.get("storage_bucket") != DOCUMENT_BUCKET
            or not str(doc.get("storage_path", "")).startswith(expected_prefix)
            or not str(doc.get("storage_path", "")).lower().endswith(".pdf")
        ):
            raise HTTPException(status_code=404, detail="Scheme document not found.")

        try:
            _update_scheme_document_metadata(
                client,
                payload.business_id,
                document_id,
                {"extraction_status": "processing", "extraction_error": None},
            )
            pdf_bytes = client.storage.from_(DOCUMENT_BUCKET).download(doc["storage_path"])
        except Exception as exc:
            logger.exception("Could not retrieve private SchemeSense PDF")
            try:
                _update_scheme_document_metadata(
                    client,
                    payload.business_id,
                    document_id,
                    {"extraction_status": "failed", "extraction_error": "Private document retrieval failed."},
                )
            except Exception:
                logger.exception("Could not update SchemeSense document failure state")
            raise AppException(
                "Could not retrieve the private scheme PDF.",
                status_code=502,
                error_code="DOCUMENT_RETRIEVAL_FAILED",
            ) from exc

        if not isinstance(pdf_bytes, bytes) or b"%PDF-" not in pdf_bytes[:1024]:
            raise AppException(
                "Stored document is not a valid PDF.",
                status_code=400,
                error_code="INVALID_PDF",
            )
        if len(pdf_bytes) > MAX_GEMINI_PDF_BYTES:
            raise AppException(
                "PDF exceeds the 14 MB extraction limit.",
                status_code=413,
                error_code="PDF_TOO_LARGE_FOR_EXTRACTION",
            )
        source = "gemini_pdf"

    try:
        if document_id:
            extracted, model_info = extract_scheme_pdf(pdf_bytes)
        else:
            assert payload.scheme_text is not None
            extracted, model_info = extract_scheme_text(payload.scheme_text)
    except LLMProviderError as exc:
        logger.warning("Gemini unavailable during scheme extraction (%s); falling back locally.", exc)
        if document_id:
            extracted, model_info = extract_scheme_pdf_fallback(pdf_bytes, reason=str(exc))
        else:
            assert payload.scheme_text is not None
            extracted, model_info = extract_scheme_text_fallback(payload.scheme_text, reason=str(exc))
    except SchemeDocumentExtractionError as exc:
        if document_id:
            try:
                _update_scheme_document_metadata(
                    client,
                    payload.business_id,
                    document_id,
                    {"extraction_status": "failed", "extraction_error": "Scheme extraction failed; PDF retained."},
                )
            except Exception:
                logger.exception("Could not update SchemeSense extraction failure state")
        raise AppException(
            "Scheme extraction returned invalid structured data. The original document is retained.",
            status_code=502,
            error_code="SCHEME_EXTRACTION_FAILED",
        ) from exc

    extraction_status = str(model_info.get("extraction_status") or "completed")
    if extraction_status == "fallback":
        source = "local_pdf_fallback" if document_id else "local_text_fallback"

    uploaded_docs = _get_business_documents(client, payload.business_id)
    assessment = assess_scheme_eligibility(business, extracted, uploaded_docs)

    if document_id:
        persisted_error = model_info.get("fallback_reason") if extraction_status == "fallback" else None
        try:
            _update_scheme_document_metadata(
                client,
                payload.business_id,
                document_id,
                {
                    "extraction_status": extraction_status,
                    "extracted_data": extracted.model_dump(mode="json"),
                    "extraction_error": persisted_error,
                },
            )
        except Exception as exc:
            logger.warning("Could not persist SchemeSense extraction metadata: %s", exc)

    return SchemeSenseEnvelope(
        business_id=payload.business_id,
        result={
            "document_id": str(document_id) if document_id else None,
            "source": source,
            "extraction_status": extraction_status,
            "extracted_scheme": extracted.model_dump(mode="json"),
            "eligibility_assessment": assessment.model_dump(mode="json"),
            "model": model_info,
        },
        message=(
            "Gemini extraction was temporarily unavailable; local deterministic fallback was used."
            if extraction_status == "fallback"
            else "Scheme document extracted and assessed against your business profile."
        ),
    )


@router.post("/save-extracted", response_model=SchemeSenseEnvelope, status_code=status.HTTP_201_CREATED)
def save_extracted_scheme(
    payload: SaveExtractedSchemeRequest,
    current_user: AuthenticatedUser = Depends(get_current_user),
) -> SchemeSenseEnvelope:
    """Persist an extracted scheme into government_schemes and score its match."""
    business = get_business_profile(current_user, payload.business_id)
    client = get_supabase_user_client(current_user.access_token)
    ext = payload.extracted_scheme
    docs = _get_business_documents(client, payload.business_id)
    assessment = assess_scheme_eligibility(business, ext, docs)

    deadline_iso = ext.application_deadline.isoformat() if ext.application_deadline else None
    insert_row = {
        "business_id": str(payload.business_id),
        "scheme_code": ext.scheme_code or "",
        "scheme_name": ext.scheme_name or "Extracted Government Scheme",
        "authority": ext.authority or ext.government_department or "",
        "department": ext.government_department or "",
        "category": ext.category or "Extracted Scheme",
        "description": ext.description or "",
        "target_beneficiaries": ext.beneficiary_categories,
        "industry": ", ".join(ext.industry_restrictions) if ext.industry_restrictions else "",
        "business_size_requirements": ext.business_size_requirements,
        "location_requirements": ext.location_requirements or "Verify from official notice",
        "financial_conditions": ext.financial_requirements.value if ext.financial_requirements else "",
        "required_registrations": [item.value for item in ext.registration_requirements],
        "eligibility_conditions": [
            cond.model_dump(mode="json") for cond in ext.eligibility_conditions
        ],
        "eligibility_status": assessment.eligibility_status,
        "benefits_summary": "; ".join(item.value for item in ext.benefits[:3]),
        "document_checklist": [item.value for item in ext.required_documents],
        "application_procedure": " ".join(ext.application_process),
        "application_deadline": deadline_iso or "Verify on official notice",
        "application_deadline_date": deadline_iso,
        "official_source_url": ext.official_source_url,
        "last_verified_at": None,
        "status": "unverified",
        "source_type": "user_upload",
        "is_simulated": False,
    }
    created = client.table("government_schemes").insert(insert_row).execute()
    if not created.data:
        raise AppException("Could not save extracted scheme.", status_code=500, error_code="SCHEME_SAVE_FAILED")
    scheme_row = created.data[0]
    scheme_id = UUID(str(scheme_row["id"]))

    if payload.document_id:
        try:
            _update_scheme_document_metadata(
                client,
                payload.business_id,
                payload.document_id,
                {"scheme_id": str(scheme_id)},
            )
        except Exception:
            logger.warning("Could not link scheme_id on business_documents row %s", payload.document_id)

    match_row = _persist_scheme_match(client, payload.business_id, scheme_id, assessment)
    return SchemeSenseEnvelope(
        business_id=payload.business_id,
        result={
            "scheme": scheme_row,
            "eligibility_assessment": assessment.model_dump(mode="json"),
            "match_record": match_row,
        },
        message="Extracted scheme saved to workspace and evaluated.",
    )


@router.get("/recommendations", response_model=SchemeSenseEnvelope)
def get_scheme_recommendations(
    business_id: UUID = Query(...),
    current_user: AuthenticatedUser = Depends(get_current_user),
) -> SchemeSenseEnvelope:
    """Evaluate all schemes in workspace deterministically and return ranked recommendations."""
    business = get_business_profile(current_user, business_id)
    client = get_supabase_user_client(current_user.access_token)
    schemes = (
        client.table("government_schemes")
        .select("*")
        .eq("business_id", str(business_id))
        .order("created_at", desc=True)
        .execute()
        .data
        or []
    )
    docs = _get_business_documents(client, business_id)

    recommendations: list[dict] = []
    for scheme in schemes:
        assessment = assess_scheme_eligibility(business, scheme, docs)
        scheme_id = UUID(str(scheme["id"]))
        _persist_scheme_match(client, business_id, scheme_id, assessment)
        recommendations.append(
            {
                "scheme": scheme,
                "eligibility_assessment": assessment.model_dump(mode="json"),
            }
        )

    recommendations.sort(
        key=lambda item: (
            item["eligibility_assessment"]["mandatory_passed"],
            item["eligibility_assessment"]["match_score"],
        ),
        reverse=True,
    )

    return SchemeSenseEnvelope(
        business_id=business_id,
        result={
            "recommendations": recommendations,
            "total": len(recommendations),
            "potentially_eligible_count": sum(
                1
                for item in recommendations
                if item["eligibility_assessment"]["eligibility_status"]
                in {"potentially_eligible", "potentially_eligible_verification_required"}
            ),
            "disclaimer": (
                "Recommendations are ranked deterministically by profile overlap and mandatory rules. "
                "SchemeSense never guarantees scheme approval or subsidy availability."
            ),
        },
        message="Scheme recommendations generated deterministically.",
    )


@router.get("/matches", response_model=SchemeSenseEnvelope)
def list_scheme_matches(
    business_id: UUID = Query(...),
    current_user: AuthenticatedUser = Depends(get_current_user),
) -> SchemeSenseEnvelope:
    """List persisted scheme match records for the business."""
    get_business_profile(current_user, business_id)
    client = get_supabase_user_client(current_user.access_token)
    matches = (
        client.table("scheme_matches")
        .select("*")
        .eq("business_id", str(business_id))
        .order("match_score", desc=True)
        .execute()
        .data
        or []
    )
    return SchemeSenseEnvelope(
        business_id=business_id,
        result={"matches": matches, "total": len(matches)},
        message="Scheme matches retrieved successfully",
    )


@router.get("/applications", response_model=SchemeSenseEnvelope)
def list_scheme_applications(
    business_id: UUID = Query(...),
    current_user: AuthenticatedUser = Depends(get_current_user),
) -> SchemeSenseEnvelope:
    """List saved SchemeSense application workspaces and progress."""
    get_business_profile(current_user, business_id)
    client = get_supabase_user_client(current_user.access_token)
    workspaces = (
        client.table("scheme_application_workspaces")
        .select("*")
        .eq("business_id", str(business_id))
        .order("updated_at", desc=True)
        .execute()
        .data
        or []
    )
    scheme_ids = {str(row["scheme_id"]) for row in workspaces if row.get("scheme_id")}
    schemes: dict[str, dict] = {}
    if scheme_ids:
        response = (
            client.table("government_schemes")
            .select("*")
            .eq("business_id", str(business_id))
            .execute()
        )
        schemes = {
            str(row["id"]): row
            for row in (response.data or [])
            if str(row["id"]) in scheme_ids
        }
    entries = [
        {
            "workspace": row,
            "scheme": schemes.get(str(row["scheme_id"]), {}),
        }
        for row in workspaces
    ]
    return SchemeSenseEnvelope(
        business_id=business_id,
        result={
            "applications": entries,
            "total": len(entries),
            "submitted_count": sum(
                1 for row in workspaces if row.get("application_status") == "submitted_offline"
            ),
        },
        message="Scheme application workspaces retrieved successfully",
    )


@router.get("/deadlines", response_model=SchemeSenseEnvelope)
def get_scheme_deadlines(
    business_id: UUID = Query(...),
    current_user: AuthenticatedUser = Depends(get_current_user),
) -> SchemeSenseEnvelope:
    """Track stored scheme deadlines and application progress without inventing dates."""
    get_business_profile(current_user, business_id)
    client = get_supabase_user_client(current_user.access_token)
    schemes = (
        client.table("government_schemes")
        .select("*")
        .eq("business_id", str(business_id))
        .execute()
        .data
        or []
    )
    workspaces = (
        client.table("scheme_application_workspaces")
        .select("*")
        .eq("business_id", str(business_id))
        .execute()
        .data
        or []
    )
    workspace_by_scheme = {
        str(row["scheme_id"]): row for row in workspaces if row.get("scheme_id")
    }
    deadlines = [
        build_deadline_entry(scheme, workspace_by_scheme.get(str(scheme["id"])))
        for scheme in schemes
    ]
    deadlines.sort(
        key=lambda item: (
            item["application_deadline_date"] is None,
            item["application_deadline_date"] or "9999-12-31",
        )
    )
    return SchemeSenseEnvelope(
        business_id=business_id,
        result={
            "deadlines": deadlines,
            "total": len(deadlines),
            "scheduled_count": sum(
                1 for item in deadlines if item["application_deadline_date"] is not None
            ),
            "unscheduled_count": sum(
                1 for item in deadlines if item["application_deadline_date"] is None
            ),
        },
        message="Scheme application deadlines retrieved successfully",
    )


@router.post("/deadlines/refresh-notifications", response_model=SchemeSenseEnvelope)
def refresh_scheme_deadline_notifications(
    business_id: UUID = Query(...),
    current_user: AuthenticatedUser = Depends(get_current_user),
) -> SchemeSenseEnvelope:
    """Create de-duplicated deadline notifications for 30-day, 7-day, or overdue schemes."""
    get_business_profile(current_user, business_id)
    client = get_supabase_user_client(current_user.access_token)
    schemes = (
        client.table("government_schemes")
        .select("*")
        .eq("business_id", str(business_id))
        .execute()
        .data
        or []
    )
    workspaces = (
        client.table("scheme_application_workspaces")
        .select("*")
        .eq("business_id", str(business_id))
        .execute()
        .data
        or []
    )
    workspace_by_scheme = {
        str(row["scheme_id"]): row for row in workspaces if row.get("scheme_id")
    }
    existing_notifications = (
        client.table("notifications")
        .select("title")
        .eq("business_id", str(business_id))
        .execute()
        .data
        or []
    )
    existing_titles = {
        str(row.get("title") or "") for row in existing_notifications
    }
    created: list[dict] = []
    for scheme in schemes:
        entry = build_deadline_entry(
            scheme,
            workspace_by_scheme.get(str(scheme["id"])),
        )
        status_name = entry["deadline_status"]
        if status_name not in {"critical", "upcoming", "overdue"}:
            continue
        if status_name == "overdue":
            title = f"Scheme deadline passed: {entry['scheme_name']}"
            notification_type = "alert"
            message = "The stored application deadline has passed. Verify the official portal for extensions or reopen status."
        elif status_name == "critical":
            title = f"Scheme deadline in {entry['days_remaining']} days: {entry['scheme_name']}"
            notification_type = "alert"
            message = "The scheme application deadline is within 7 days. Complete review and submit only through the official portal."
        else:
            title = f"Scheme deadline approaching: {entry['scheme_name']}"
            notification_type = "warning"
            message = f"The stored scheme deadline is {entry['application_deadline_date']}. Verify the official portal before preparing."
        if title in existing_titles:
            continue
        inserted = (
            client.table("notifications")
            .insert(
                {
                    "business_id": str(business_id),
                    "title": title[:180],
                    "message": message[:1000],
                    "notification_type": notification_type,
                    "source_module": "schemesense",
                }
            )
            .execute()
        )
        if inserted.data:
            created.extend(inserted.data)
            existing_titles.add(title)
    return SchemeSenseEnvelope(
        business_id=business_id,
        result={"notifications_created": len(created), "notifications": created},
        message="Scheme deadline notifications refreshed",
    )


@router.post("/{scheme_id}/application-workspace", response_model=SchemeSenseEnvelope)
def create_scheme_application_workspace(
    scheme_id: UUID,
    business_id: UUID = Query(...),
    current_user: AuthenticatedUser = Depends(get_current_user),
) -> SchemeSenseEnvelope:
    """Create or refresh an application workspace and preserve user progress."""
    business = get_business_profile(current_user, business_id)
    client = get_supabase_user_client(current_user.access_token)
    scheme_row = _get_owned_scheme(client, business_id, scheme_id)
    docs = _get_business_documents(client, business_id)
    assessment = assess_scheme_eligibility(business, scheme_row, docs)
    existing = _get_application_workspace(client, business_id, scheme_id)

    checklist = build_application_checklist(
        scheme_row,
        assessment.model_dump(mode="json"),
        existing.get("application_checklist") if existing else None,
    )
    documents = build_application_documents(
        assessment.model_dump(mode="json"),
        existing.get("required_documents_checklist") if existing else None,
    )
    progress = calculate_application_progress(checklist, documents)
    payload = {
        "business_id": str(business_id),
        "scheme_id": str(scheme_id),
        "is_saved": bool(existing.get("is_saved", True)) if existing else True,
        "application_status": (
            existing.get("application_status", "watching") if existing else "watching"
        ),
        "application_checklist": [item.model_dump(mode="json") for item in checklist],
        "required_documents_checklist": [item.model_dump(mode="json") for item in documents],
        "progress_percent": progress,
        "target_submission_date": (
            existing.get("target_submission_date") if existing else None
        ),
        "notes": existing.get("notes", "") if existing else "",
    }
    if existing:
        saved = (
            client.table("scheme_application_workspaces")
            .update(payload)
            .eq("id", str(existing["id"]))
            .eq("business_id", str(business_id))
            .execute()
        )
        workspace = (saved.data or [existing])[0]
    else:
        saved = (
            client.table("scheme_application_workspaces")
            .insert(payload)
            .execute()
        )
        if not saved.data:
            raise AppException(
                "Could not create the scheme application workspace.",
                status_code=500,
                error_code="APPLICATION_WORKSPACE_SAVE_FAILED",
            )
        workspace = saved.data[0]
    return SchemeSenseEnvelope(
        business_id=business_id,
        result={
            "scheme": scheme_row,
            "workspace": workspace,
            "eligibility_assessment": assessment.model_dump(mode="json"),
        },
        message="Scheme application workspace created or refreshed",
    )


@router.put("/{scheme_id}/application-workspace", response_model=SchemeSenseEnvelope)
def update_scheme_application_workspace(
    scheme_id: UUID,
    payload: SchemeApplicationWorkspaceUpdateRequest,
    current_user: AuthenticatedUser = Depends(get_current_user),
) -> SchemeSenseEnvelope:
    """Persist application checklist progress; submission remains manual."""
    if payload.business_id:
        get_business_profile(current_user, payload.business_id)
    client = get_supabase_user_client(current_user.access_token)
    scheme_row = _get_owned_scheme(client, payload.business_id, scheme_id)
    existing = _get_application_workspace(client, payload.business_id, scheme_id)
    if not existing:
        raise HTTPException(status_code=404, detail="Scheme application workspace not found.")

    updates: dict = {}
    if payload.is_saved is not None:
        updates["is_saved"] = payload.is_saved
    if payload.application_status is not None:
        updates["application_status"] = payload.application_status
    if payload.application_checklist is not None:
        updates["application_checklist"] = [
            item.model_dump(mode="json") for item in payload.application_checklist
        ]
    if payload.required_documents_checklist is not None:
        updates["required_documents_checklist"] = [
            item.model_dump(mode="json") for item in payload.required_documents_checklist
        ]
    if payload.target_submission_date is not None:
        updates["target_submission_date"] = payload.target_submission_date.isoformat()
    if payload.notes is not None:
        updates["notes"] = payload.notes

    checklist = payload.application_checklist
    documents = payload.required_documents_checklist
    if checklist is not None or documents is not None:
        checklist_value = checklist or [
            SchemeApplicationChecklistItem(**item)
            for item in existing.get("application_checklist", [])
        ]
        documents_value = documents or [
            SchemeApplicationDocumentItem(**item)
            for item in existing.get("required_documents_checklist", [])
        ]
        updates["progress_percent"] = calculate_application_progress(
            checklist_value,
            documents_value,
        )

    saved = (
        client.table("scheme_application_workspaces")
        .update(updates)
        .eq("id", str(existing["id"]))
        .eq("business_id", str(payload.business_id))
        .execute()
    )
    workspace = (saved.data or [existing])[0]
    return SchemeSenseEnvelope(
        business_id=payload.business_id,
        result={"scheme": scheme_row, "workspace": workspace},
        message="Scheme application progress saved",
    )


@router.get("/{scheme_id}", response_model=SchemeSenseEnvelope)
def get_scheme(
    scheme_id: UUID,
    business_id: UUID = Query(...),
    current_user: AuthenticatedUser = Depends(get_current_user),
) -> SchemeSenseEnvelope:
    """Retrieve full details for a single scheme owned by the requested business."""
    get_business_profile(current_user, business_id)
    client = get_supabase_user_client(current_user.access_token)
    scheme_row = _get_owned_scheme(client, business_id, scheme_id)
    return SchemeSenseEnvelope(
        business_id=business_id,
        result={"scheme": scheme_row},
        message="Scheme details retrieved successfully",
    )


@router.get("/{scheme_id}/eligibility", response_model=SchemeSenseEnvelope)
def get_scheme_eligibility(
    scheme_id: UUID,
    business_id: UUID = Query(...),
    current_user: AuthenticatedUser = Depends(get_current_user),
) -> SchemeSenseEnvelope:
    """Assess deterministic eligibility, 0-100 score, and missing docs for a scheme."""
    business = get_business_profile(current_user, business_id)
    client = get_supabase_user_client(current_user.access_token)
    scheme_row = _get_owned_scheme(client, business_id, scheme_id)
    docs = _get_business_documents(client, business_id)
    assessment = assess_scheme_eligibility(business, scheme_row, docs)
    match_row = _persist_scheme_match(client, business_id, scheme_id, assessment)
    return SchemeSenseEnvelope(
        business_id=business_id,
        result={
            "scheme": scheme_row,
            "eligibility_assessment": assessment.model_dump(mode="json"),
            "match_record": match_row,
        },
        message="Deterministic scheme eligibility assessment completed.",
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
