"""TenderPilot service using Google Gemini with deterministic fallback."""

from typing import Any
from app.core.logging import get_logger
from app.integrations.llm.base import LLMMessage, LLMProviderError, LLMRequest
from app.integrations.llm.gemini_client import GeminiClient
from app.schemas.business import BusinessProfileData

logger = get_logger(__name__)


def analyze_tender_with_gemini(
    business: BusinessProfileData,
    query: str,
    tender_reference: str | None = None,
    tender_text: str | None = None,
) -> dict[str, Any]:
    """Analyze tender eligibility and extract required documents using Gemini."""
    fallback = {
        "tender_summary": {
            "tender_id": tender_reference or "TENDER-DRAFT",
            "title": query[:120],
            "issuing_authority": "Government / PSU Procurement",
            "submission_deadline": "Check official tender notice",
        },
        "eligibility_assessment": {
            "eligible": bool(business.udyam_number or business.capabilities.products),
            "confidence": "medium",
            "matched_criteria": [
                f"Industry: {business.industry}",
                f"Business Size: {business.business_size}",
                f"Location: {business.state}",
            ],
            "gaps": (
                []
                if business.udyam_number
                else ["Add Udyam Registration Number for MSME tender exemptions"]
            ),
        },
        "required_documents": [
            "Udyam Registration Certificate",
            "GST Registration & PAN",
            "Past Performance / Work Orders",
        ],
        "model_provider": "gemini",
        "ai_source": "deterministic_fallback",
    }

    client = GeminiClient()
    if not client.is_configured:
        return fallback

    try:
        res = client.generate(
            LLMRequest(
                messages=[
                    LLMMessage(
                        role="system",
                        content=(
                            "You are TenderPilot AI for Indian MSMEs. Analyze the tender request "
                            "against the business profile. Never fabricate tender IDs or deadlines "
                            "not present in the input. Return strictly JSON with keys: "
                            "tender_summary (object with tender_id, title, issuing_authority, submission_deadline), "
                            "eligibility_assessment (object with eligible, confidence, matched_criteria, gaps), "
                            "required_documents (array of strings)."
                        ),
                    ),
                    LLMMessage(
                        role="user",
                        content=(
                            f"Business: {business.business_name} | Industry: {business.industry} | "
                            f"Size: {business.business_size} | State: {business.state} | "
                            f"Udyam: {business.udyam_number or 'Not provided'} | "
                            f"Products: {', '.join(business.capabilities.products) or 'N/A'}\n"
                            f"Tender Ref: {tender_reference or 'N/A'}\n"
                            f"Query: {query}\n"
                            f"Tender Text: {(tender_text or '')[:4000]}"
                        ),
                    ),
                ],
                temperature=0.1,
                max_tokens=700,
                expect_json=True,
                required_json_keys=[
                    "tender_summary",
                    "eligibility_assessment",
                    "required_documents",
                ],
            )
        )
        assert res.structured_data is not None
        return {
            **res.structured_data,
            "model_provider": "gemini",
            "ai_source": "gemini",
        }
    except LLMProviderError as exc:
        logger.warning("Gemini TenderPilot call failed, using fallback: %s", exc)
        return fallback
