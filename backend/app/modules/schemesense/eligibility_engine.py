"""Deterministic SchemeSense eligibility, scoring, and missing-document engine."""

from typing import Any
from app.schemas.business import BusinessProfileData

CURATED_SCHEMES: list[dict[str, Any]] = [
    {
        "id": "22222222-2222-4222-8222-222222222201",
        "scheme_name": "CGTMSE Credit Guarantee Scheme",
        "department": "Ministry of MSME & SIDBI",
        "category": "Credit Guarantee",
        "description": "Collateral-free credit guarantee coverage for Micro and Small enterprises.",
        "allowed_sizes": ["Micro", "Small"],
        "industries": ["All"],
        "location_restriction": "All India",
        "benefits": "Credit guarantee up to ₹5 Crore without collateral.",
        "required_documents": [
            "Udyam Registration Certificate",
            "Business Project Report",
            "Bank KYC & Loan Application",
        ],
        "official_source_url": "https://www.cgtmse.in/",
        "last_verified_at": "2026-11-01",
        "status": "active",
    },
    {
        "id": "22222222-2222-4222-8222-222222222202",
        "scheme_name": "MSME Sustainable (ZED) Certification Scheme",
        "department": "Ministry of MSME",
        "category": "Quality & Certification",
        "description": "Subsidy on ZED certification and handholding for manufacturing MSMEs.",
        "allowed_sizes": ["Micro", "Small", "Medium"],
        "industries": ["Manufacturing"],
        "location_restriction": "All India",
        "benefits": "Up to 80% subsidy for Micro, 60% for Small, 50% for Medium enterprises.",
        "required_documents": [
            "Udyam Registration Certificate",
            "Manufacturing Unit Address Proof",
        ],
        "official_source_url": "https://zed.msme.gov.in/",
        "last_verified_at": "2026-11-01",
        "status": "active",
    },
]


def evaluate_scheme_eligibility(
    business: BusinessProfileData,
    scheme: dict[str, Any],
) -> dict[str, Any]:
    """Deterministically score scheme fit (0-100) and detect missing documents."""
    allowed_sizes = [s.lower() for s in (scheme.get("allowed_sizes") or [])]
    size_ok = not allowed_sizes or business.business_size.lower() in allowed_sizes
    size_score = 100.0 if size_ok else 0.0

    industries = [i.lower() for i in (scheme.get("industries") or [])]
    ind_ok = (
        "all" in industries
        or business.category.lower() in industries
        or business.industry.lower() in industries
    )
    industry_score = 100.0 if ind_ok else 40.0
    category_score = 90.0 if business.category else 40.0
    location_score = 100.0 if scheme.get("location_restriction") == "All India" else 70.0
    reg_score = 100.0 if business.udyam_number else 30.0
    other_score = 70.0

    match_score = round(
        0.25 * industry_score
        + 0.20 * category_score
        + 0.20 * size_score
        + 0.10 * location_score
        + 0.10 * reg_score
        + 0.15 * other_score,
        2,
    )

    missing_docs = [
        {
            "required_document": doc,
            "uploaded_status": "not_uploaded",
            "verification_status": "verified"
            if ("Udyam" in doc and business.udyam_number)
            else "pending",
            "next_action": "Verified via Udyam number"
            if ("Udyam" in doc and business.udyam_number)
            else f"Prepare and upload {doc}",
        }
        for doc in (scheme.get("required_documents") or [])
    ]

    if not size_ok:
        eligibility_status = "Appears ineligible based on stated conditions"
    elif not business.udyam_number:
        eligibility_status = "Potentially eligible — verification required"
    else:
        eligibility_status = "Potentially eligible"

    return {
        "scheme_id": scheme.get("id"),
        "match_score": match_score,
        "eligibility_status": eligibility_status,
        "score_breakdown": {
            "industry_relevance": {"score": industry_score, "weight": 0.25},
            "business_category": {"score": category_score, "weight": 0.20},
            "msme_classification": {"score": size_score, "weight": 0.20},
            "location": {"score": location_score, "weight": 0.10},
            "registration": {"score": reg_score, "weight": 0.10},
            "other_criteria": {"score": other_score, "weight": 0.15},
        },
        "missing_documents": missing_docs,
        "disclaimer": "Eligibility assessment is advisory only and does not guarantee scheme approval.",
    }
