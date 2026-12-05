"""Deterministic TenderPilot eligibility, scoring, and gap report engine."""

from typing import Any
from app.schemas.business import BusinessProfileData

CURATED_TENDERS: list[dict[str, Any]] = [
    {
        "id": "11111111-1111-4111-8111-111111111101",
        "tender_reference": "GEM/2026/DEMO/001",
        "title": "Supply of Precision CNC Turned Shafts & Hydraulic Flanges",
        "organisation": "Bharat Heavy Electricals Ltd (Demo)",
        "department": "Ministry of Heavy Industries",
        "industry": "Auto Components",
        "product_category": "Precision Machining",
        "location": "Pune, Maharashtra",
        "estimated_value": "₹45,00,000",
        "publication_date": "2026-11-20",
        "submission_deadline": "2026-12-28",
        "source_url": "https://gem.gov.in/",
        "status": "open",
        "is_simulated": True,
        "required_turnover": "₹50 Lakh",
        "required_experience_years": 2,
        "required_certifications": ["ISO 9001"],
        "required_products": ["CNC Turned Shafts", "Hydraulic Flanges"],
        "required_documents": [
            "Udyam Registration Certificate",
            "ISO 9001 Certificate",
            "GST & PAN",
            "Past 2 Years Purchase Orders",
        ],
    },
    {
        "id": "11111111-1111-4111-8111-111111111102",
        "tender_reference": "EPROC/2026/DEMO/002",
        "title": "Procurement of Combed Cotton Yarn (40s Count) for Handloom Units",
        "organisation": "State Handloom & Textiles Corp (Demo)",
        "department": "Ministry of Textiles",
        "industry": "Textiles",
        "product_category": "Cotton Yarn",
        "location": "Tiruppur, Tamil Nadu",
        "estimated_value": "₹28,00,000",
        "publication_date": "2026-11-25",
        "submission_deadline": "2026-12-30",
        "source_url": "https://eprocure.gov.in/",
        "status": "open",
        "is_simulated": True,
        "required_turnover": "Not specified",
        "required_experience_years": 1,
        "required_certifications": ["Udyam Registration"],
        "required_products": ["Cotton Yarn"],
        "required_documents": [
            "Udyam Registration Certificate",
            "GST Registration",
            "Quality Test Report",
        ],
    },
]


def evaluate_tender_eligibility(
    business: BusinessProfileData,
    tender: dict[str, Any],
) -> dict[str, Any]:
    """Deterministically score tender fit (0-100) and classify eligibility."""
    biz_industry = business.industry.lower()
    tender_industry = str(tender.get("industry", "")).lower()
    industry_score = (
        100.0
        if biz_industry and (biz_industry in tender_industry or tender_industry in biz_industry)
        else 30.0
    )

    biz_products = [p.lower() for p in business.capabilities.products]
    req_products = [str(p).lower() for p in (tender.get("required_products") or [])]
    if req_products and biz_products:
        hits = sum(
            1 for rp in req_products if any(rp in bp or bp in rp for bp in biz_products)
        )
        product_score = round((hits / len(req_products)) * 100.0, 2)
    else:
        product_score = 0.0

    tech_score = 80.0 if business.capabilities.machinery else 20.0
    capacity_score = 85.0 if business.capabilities.production_capacity else 25.0
    experience_score = 50.0  # Unknown unless explicitly provided
    cert_score = 70.0 if business.udyam_number else 20.0
    loc_score = (
        100.0
        if business.state.lower() in str(tender.get("location", "")).lower()
        else 50.0
    )

    match_score = round(
        0.20 * industry_score
        + 0.20 * product_score
        + 0.20 * tech_score
        + 0.15 * capacity_score
        + 0.10 * experience_score
        + 0.10 * cert_score
        + 0.05 * loc_score,
        2,
    )

    gap_report: list[dict[str, str]] = [
        {
            "requirement": "Product Compatibility",
            "tender_condition": ", ".join(tender.get("required_products") or ["Not specified"]),
            "business_profile": ", ".join(business.capabilities.products) or "Not provided",
            "status": "Match" if product_score >= 50 else ("Unknown" if not biz_products else "Gap"),
            "recommended_action": "No action" if product_score >= 50 else "Update products in My Business",
        },
        {
            "requirement": "Turnover",
            "tender_condition": str(tender.get("required_turnover") or "Not specified"),
            "business_profile": "Not provided",
            "status": "Unknown",
            "recommended_action": "Verify financial turnover against tender notice",
        },
        {
            "requirement": "Udyam / Certifications",
            "tender_condition": ", ".join(tender.get("required_certifications") or ["Not specified"]),
            "business_profile": business.udyam_number or "Not provided",
            "status": "Match" if business.udyam_number else "Unknown",
            "recommended_action": "No action" if business.udyam_number else "Add Udyam number & verify certificates",
        },
    ]

    if product_score == 0 and biz_products:
        eligibility_status = "Appears ineligible based on stated conditions"
    elif not biz_products or not business.udyam_number:
        eligibility_status = "Potentially eligible — verification required"
    elif match_score >= 70:
        eligibility_status = "Potentially eligible"
    else:
        eligibility_status = "Eligibility gap identified"

    return {
        "tender_id": tender.get("id"),
        "match_score": match_score,
        "eligibility_status": eligibility_status,
        "score_breakdown": {
            "industry_relevance": {"score": industry_score, "weight": 0.20},
            "product_compatibility": {"score": product_score, "weight": 0.20},
            "technical_capability": {"score": tech_score, "weight": 0.20},
            "production_capacity": {"score": capacity_score, "weight": 0.15},
            "experience": {"score": experience_score, "weight": 0.10},
            "certifications": {"score": cert_score, "weight": 0.10},
            "location_compatibility": {"score": loc_score, "weight": 0.05},
        },
        "gap_report": gap_report,
    }
