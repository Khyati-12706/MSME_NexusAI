"""SchemeSense service using Google Gemini with deterministic fallback."""

from typing import Any
from app.core.logging import get_logger
from app.integrations.llm.base import LLMMessage, LLMProviderError, LLMRequest
from app.integrations.llm.gemini_client import GeminiClient
from app.schemas.business import BusinessProfileData

logger = get_logger(__name__)


def match_schemes_with_gemini(
    business: BusinessProfileData,
    query: str,
    scheme_focus: list[str] | None = None,
) -> dict[str, Any]:
    """Match Indian MSME government schemes and generate document checklists."""
    fallback = {
        "matched_schemes": [
            {
                "scheme_name": "CGTMSE Credit Guarantee Scheme",
                "authority": "Ministry of MSME & SIDBI",
                "eligibility_status": (
                    "likely_eligible"
                    if business.business_size in ("Micro", "Small")
                    else "verify_criteria"
                ),
                "benefits_summary": "Collateral-free credit guarantee coverage for Micro and Small enterprises.",
                "application_deadline": "Ongoing",
                "document_checklist": [
                    "Udyam Registration Certificate",
                    "Business Project Report",
                    "Bank KYC & Sanction Request",
                ],
            },
            {
                "scheme_name": "MSME Champions / ZED Certification Scheme",
                "authority": "Ministry of MSME",
                "eligibility_status": "likely_eligible",
                "benefits_summary": "Financial support for quality, zero-defect manufacturing certification.",
                "application_deadline": "Ongoing",
                "document_checklist": [
                    "Udyam Registration Certificate",
                    "Manufacturing Unit Details",
                ],
            },
        ],
        "total_matched": 2,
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
                            "You are SchemeSense AI for Indian MSMEs. Recommend relevant "
                            "Indian central/state government schemes based on the business profile. "
                            "Return strictly JSON with keys: matched_schemes (array of objects with "
                            "scheme_name, authority, eligibility_status, benefits_summary, "
                            "application_deadline, document_checklist), total_matched (int)."
                        ),
                    ),
                    LLMMessage(
                        role="user",
                        content=(
                            f"Business: {business.business_name} | Size: {business.business_size} | "
                            f"Category: {business.category} | Industry: {business.industry} | "
                            f"State: {business.state} | Focus: {', '.join(scheme_focus or []) or 'General'}\n"
                            f"Query: {query}"
                        ),
                    ),
                ],
                temperature=0.1,
                max_tokens=800,
                expect_json=True,
                required_json_keys=["matched_schemes", "total_matched"],
            )
        )
        assert res.structured_data is not None
        return {
            **res.structured_data,
            "model_provider": "gemini",
            "ai_source": "gemini",
        }
    except LLMProviderError as exc:
        logger.warning("Gemini SchemeSense call failed, using fallback: %s", exc)
        return fallback
