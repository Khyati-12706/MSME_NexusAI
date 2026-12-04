"""TenderPilot analysis orchestration using validated extraction and rule-based matching."""

from typing import Any

from app.integrations.llm.base import LLMProviderError
from app.core.logging import get_logger
from app.modules.tenderpilot.eligibility import assess_tender_eligibility
from app.modules.tenderpilot.extraction import (
    TenderDocumentExtractionError,
    extract_tender_text,
)
from app.modules.tenderpilot.schemas import ExtractedTender
from app.schemas.business import BusinessProfileData

logger = get_logger(__name__)


def analyze_tender_with_gemini(
    business: BusinessProfileData,
    query: str,
    tender_reference: str | None = None,
    tender_text: str | None = None,
) -> dict[str, Any]:
    """Extract facts only from supplied tender text, then assess deterministically."""
    del query  # Search intent is not evidence about the tender's actual conditions.
    tender = ExtractedTender(reference_number=tender_reference)
    model_info: dict[str, Any] = {"provider": "none", "model": None, "latency_ms": 0}
    extraction_error: str | None = None
    if tender_text and tender_text.strip():
        try:
            tender, model_info = extract_tender_text(tender_text)
            if tender_reference and not tender.reference_number:
                tender.reference_number = tender_reference
        except (LLMProviderError, TenderDocumentExtractionError) as exc:
            logger.warning("TenderPilot text extraction unavailable: %s", exc)
            extraction_error = (
                "Tender facts could not be extracted. No requirements or deadlines were assumed."
            )
    else:
        extraction_error = "Tender text was not supplied; no tender conditions were assessed."

    assessment = assess_tender_eligibility(business, tender)
    matched_criteria = [
        f"{item.requirement}: {item.condition}"
        for item in assessment.criteria
        if item.status == "met"
    ]
    gaps = [
        f"{item.requirement}: {item.condition} ({item.status})"
        for item in assessment.criteria
        if item.status != "met"
    ]
    status_label = assessment.eligibility_status
    return {
        "tender_summary": {
            "tender_id": tender.reference_number or "Not specified",
            "title": tender.tender_title or "Not specified",
            "issuing_authority": tender.issuing_organisation or "Not specified",
            "submission_deadline": (
                tender.submission_deadline.isoformat()
                if tender.submission_deadline
                else "Not specified"
            ),
        },
        "eligibility_assessment": {
            "eligible": status_label == "potentially_eligible",
            "status": status_label,
            "confidence": "not_assessed",
            "matched_criteria": matched_criteria,
            "gaps": gaps,
            **assessment.model_dump(mode="json"),
        },
        "required_documents": [item.value for item in tender.required_documents],
        "extracted_tender": tender.model_dump(mode="json"),
        "model_provider": model_info["provider"],
        "ai_source": model_info["provider"],
        "extraction_error": extraction_error,
    }
