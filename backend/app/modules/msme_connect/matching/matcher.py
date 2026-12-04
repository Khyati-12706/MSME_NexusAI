"""Deterministic capability scoring and Groq-assisted matching for MSME Connect."""

from typing import Any, Optional

from app.modules.supplyguard.groq_service import generate_structured_explanation

PUBLIC_SAFE_FIELDS = {
    "id",
    "business_name",
    "industry",
    "category",
    "business_size",
    "location",
    "state",
    "district",
    "description",
    "products",
    "services",
    "production_capacity",
    "machinery",
}


def sanitize_public_business_profile(
    business_row: dict[str, Any],
    capabilities_row: Optional[dict[str, Any]],
    visibility_row: Optional[dict[str, Any]] = None,
) -> Optional[dict[str, Any]]:
    """Return only privacy-approved public profile fields (never private contact/financials)."""
    setting = (
        visibility_row.get("visibility_setting", "registered_only")
        if visibility_row
        else "registered_only"
    )
    if setting == "private":
        return None

    caps = capabilities_row or {}
    return {
        "business_id": str(business_row["id"]),
        "business_name": business_row.get("business_name", ""),
        "industry": business_row.get("industry", ""),
        "category": business_row.get("category", ""),
        "business_size": business_row.get("business_size", ""),
        "location": business_row.get("location", ""),
        "state": business_row.get("state", ""),
        "district": business_row.get("district", ""),
        "description": business_row.get("description", ""),
        "products": list(caps.get("products") or []),
        "services": list(caps.get("services") or []),
        "production_capacity": str(caps.get("production_capacity") or ""),
        "machinery": list(caps.get("machinery") or []),
        "visibility_setting": setting,
    }


def _token_overlap_score(terms_a: list[str], terms_b: list[str]) -> float:
    set_a = {t.strip().lower() for t in terms_a if t.strip()}
    set_b = {t.strip().lower() for t in terms_b if t.strip()}
    if not set_a or not set_b:
        return 30.0
    matches = sum(1 for a in set_a if any(a in b or b in a for b in set_b))
    return min(100.0, round((matches / len(set_a)) * 100.0, 2))


def compute_business_match_score(
    requester: dict[str, Any],
    candidate: dict[str, Any],
    query: str,
    required_capabilities: Optional[list[str]] = None,
) -> dict[str, Any]:
    """Compute Match Score = 0.25*Cap + 0.20*Prod + 0.15*Ind + 0.15*Capacity + 0.15*Req + 0.10*Geo."""
    req_caps = required_capabilities or [w for w in query.split() if len(w) > 3]

    cand_caps = list(candidate.get("services") or []) + list(
        candidate.get("machinery") or []
    )
    capability_score = _token_overlap_score(req_caps, cand_caps)

    cand_products = list(candidate.get("products") or []) + list(
        candidate.get("services") or []
    )
    req_products = list(requester.get("products") or []) + req_caps
    product_score = _token_overlap_score(req_products, cand_products)

    ind_a = str(requester.get("industry", "")).lower()
    ind_b = str(candidate.get("industry", "")).lower()
    industry_score = 100.0 if ind_a and ind_a == ind_b else (65.0 if ind_a in ind_b or ind_b in ind_a else 35.0)

    capacity_score = 85.0 if candidate.get("production_capacity") else 40.0

    query_lower = query.lower()
    searchable = " ".join(
        [
            str(candidate.get("business_name", "")),
            str(candidate.get("industry", "")),
            " ".join(cand_products),
            " ".join(cand_caps),
        ]
    ).lower()
    req_hits = sum(1 for token in req_caps if token.lower() in searchable)
    requirement_score = (
        min(100.0, round((req_hits / len(req_caps)) * 100.0, 2))
        if req_caps
        else (80.0 if query_lower in searchable else 45.0)
    )

    state_a = str(requester.get("state", "")).lower()
    state_b = str(candidate.get("state", "")).lower()
    dist_a = str(requester.get("district", "")).lower()
    dist_b = str(candidate.get("district", "")).lower()
    if dist_a and dist_a == dist_b:
        geo_score = 100.0
    elif state_a and state_a == state_b:
        geo_score = 80.0
    else:
        geo_score = 40.0

    overall = round(
        0.25 * capability_score
        + 0.20 * product_score
        + 0.15 * industry_score
        + 0.15 * capacity_score
        + 0.15 * requirement_score
        + 0.10 * geo_score,
        2,
    )

    return {
        "match_score": overall,
        "factors": {
            "capability_compatibility": capability_score,
            "product_compatibility": product_score,
            "industry_compatibility": industry_score,
            "capacity_compatibility": capacity_score,
            "requirement_compatibility": requirement_score,
            "geographic_compatibility": geo_score,
        },
    }


def match_businesses_with_ai(
    requester: dict[str, Any],
    candidates: list[dict[str, Any]],
    query: str,
    match_type: str,
    limit: int = 5,
) -> tuple[list[dict[str, Any]], str]:
    """Score candidates deterministically and enrich top matches with Groq explanation."""
    scored: list[dict[str, Any]] = []
    for cand in candidates:
        if cand["business_id"] == requester["business_id"]:
            continue
        score_info = compute_business_match_score(requester, cand, query)
        scored.append(
            {
                **cand,
                "match_score": score_info["match_score"],
                "score_factors": score_info["factors"],
                "match_explanation": (
                    f"{cand['business_name']} ({cand['state']}) scored "
                    f"{score_info['match_score']}/100 for {match_type} matching."
                ),
            }
        )

    scored.sort(key=lambda item: item["match_score"], reverse=True)
    top_matches = scored[:limit]

    if not top_matches:
        return [], "deterministic_fallback"

    fallback_ai = {
        "overall_summary": f"Found {len(top_matches)} compatible MSME(s) for '{query}'.",
    }
    ai_data, source = generate_structured_explanation(
        system_prompt=(
            "You are MSME Connect AI. Summarize why the supplied MSME profiles match the "
            "request using ONLY the provided records. Never invent capabilities. "
            'Return JSON: {"overall_summary": "..."}.'
        ),
        user_prompt=(
            f"Query ({match_type}): {query}\n"
            f"Top Matches: {[(m['business_name'], m['industry'], m['state'], m['match_score']) for m in top_matches]}"
        ),
        required_keys=["overall_summary"],
        fallback_payload=fallback_ai,
    )
    if source == "groq" and top_matches:
        top_matches[0]["ai_summary"] = ai_data["overall_summary"]

    return top_matches, source
