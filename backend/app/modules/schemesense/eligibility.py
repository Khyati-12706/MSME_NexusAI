"""Deterministic SchemeSense eligibility matching, scoring, and missing doc detection."""

import re
from typing import Any, Literal

from app.modules.schemesense.schemas import (
    ExtractedScheme,
    SchemeCriterionResult,
    SchemeEligibilityAssessment,
    SchemeMatchFactor,
    SchemeMissingDocumentItem,
)
from app.modules.tenderpilot.bid_assistance import _match_document_availability
from app.schemas.business import BusinessProfileData

SCHEME_WEIGHTS: dict[str, int] = {
    "industry": 25,
    "business_category": 20,
    "msme_classification": 20,
    "location": 10,
    "registration": 10,
    "other_criteria": 15,
}
_BROAD_TOKENS = {"all", "any", "india", "eligible", "msme", "sectors", "general"}


def _norm(value: str) -> str:
    return " ".join(re.findall(r"[a-z0-9]+", value.casefold()))


def _is_broad_coverage(values: list[str]) -> bool:
    joined = " ".join(_norm(v) for v in values if v)
    return "all india" in joined or "all eligible msme" in joined


def _text_overlap(expected: list[str], available: list[str]) -> bool | None:
    exp = [_norm(v) for v in expected if v and v.strip()]
    avail = [_norm(v) for v in available if v and v.strip()]
    if not exp or not avail:
        return None
    if _is_broad_coverage(exp):
        return True
    exp_tokens = {tok for item in exp for tok in item.split() if len(tok) > 2 and tok not in _BROAD_TOKENS}
    avail_tokens = {tok for item in avail for tok in item.split() if len(tok) > 2 and tok not in _BROAD_TOKENS}
    if any(e == a or e in a or a in e for e in exp for a in avail):
        return True
    if exp_tokens and exp_tokens.intersection(avail_tokens):
        return True
    return False


def _scheme_to_normalized_dict(scheme: dict[str, Any] | ExtractedScheme) -> dict[str, Any]:
    if isinstance(scheme, ExtractedScheme):
        return {
            "scheme_name": scheme.scheme_name or "Extracted Scheme",
            "industry": ", ".join(scheme.industry_restrictions) if scheme.industry_restrictions else "",
            "business_size_requirements": scheme.business_size_requirements,
            "location_requirements": scheme.location_requirements or "",
            "required_registrations": [item.value for item in scheme.registration_requirements],
            "financial_conditions": scheme.financial_requirements.value if scheme.financial_requirements else "",
            "document_checklist": [
                {"name": doc.value, "source_page": doc.source_page}
                for doc in scheme.required_documents
            ],
            "eligibility_conditions": [
                {
                    "criterion_type": cond.criterion_type,
                    "label": cond.label,
                    "condition": cond.condition,
                    "mandatory": cond.mandatory,
                    "expected_values": cond.expected_values,
                    "source_page": cond.source_page,
                    "source_quote": cond.source_quote,
                }
                for cond in scheme.eligibility_conditions
            ],
            "target_beneficiaries": scheme.beneficiary_categories,
        }
    return {
        "scheme_name": scheme.get("scheme_name") or "Scheme",
        "industry": scheme.get("industry") or "",
        "business_size_requirements": list(scheme.get("business_size_requirements") or []),
        "location_requirements": scheme.get("location_requirements") or "",
        "required_registrations": list(scheme.get("required_registrations") or []),
        "financial_conditions": scheme.get("financial_conditions") or "",
        "document_checklist": [
            {"name": str(doc), "source_page": None}
            for doc in (scheme.get("document_checklist") or [])
            if str(doc).strip()
        ],
        "eligibility_conditions": list(scheme.get("eligibility_conditions") or []),
        "target_beneficiaries": list(scheme.get("target_beneficiaries") or []),
    }


def detect_scheme_missing_documents(
    business: BusinessProfileData,
    uploaded_documents: list[dict[str, Any]],
    scheme: dict[str, Any] | ExtractedScheme,
) -> list[SchemeMissingDocumentItem]:
    """Check only the documents required by this scheme against profile & vault."""
    normalized = _scheme_to_normalized_dict(scheme)
    results: list[SchemeMissingDocumentItem] = []
    seen: set[str] = set()

    for doc_entry in normalized["document_checklist"]:
        doc_name = str(doc_entry["name"]).strip()
        key = doc_name.casefold()
        if not doc_name or key in seen:
            continue
        seen.add(key)
        availability, matched_source = _match_document_availability(
            doc_name, business, uploaded_documents
        )
        info_available = availability == "available_in_profile"
        uploaded_in_vault = availability == "uploaded_in_vault"

        if uploaded_in_vault:
            action = "Uploaded file detected in vault; verify current validity and signature before applying."
        elif info_available:
            action = "Profile reference available; attach the official certificate copy before applying."
        else:
            action = "Not found in profile or vault; prepare and upload/verify this scheme document."

        results.append(
            SchemeMissingDocumentItem(
                document_name=doc_name,
                info_available=info_available,
                uploaded_in_vault=uploaded_in_vault,
                matched_source=matched_source,
                what_business_must_provide=action,
                manual_verification_required=True,
                source_page=doc_entry.get("source_page"),
            )
        )
    return results


def _evaluate_condition(
    cond: dict[str, Any],
    business: BusinessProfileData,
    norm_scheme: dict[str, Any],
) -> SchemeCriterionResult:
    label = str(cond.get("label") or "Eligibility condition")
    condition_text = str(cond.get("condition") or label)
    mandatory = cond.get("mandatory")
    source_page = cond.get("source_page")
    source_quote = cond.get("source_quote")
    ctype = str(cond.get("criterion_type") or "").casefold()
    combined = f"{label} {condition_text}".casefold()

    # Check MSME classification / enterprise size
    size_reqs = norm_scheme["business_size_requirements"]
    if ctype == "business_size" or "enterprise size" in combined or "micro" in combined or "small" in combined:
        expected_sizes = list(cond.get("expected_values") or [])
        if not expected_sizes:
            expected_sizes = re.findall(r"\b(Micro|Small|Medium)\b", condition_text, re.I)
        if not expected_sizes:
            expected_sizes = size_reqs
        if expected_sizes and business.business_size:
            if any(business.business_size.casefold() == s.casefold() for s in expected_sizes):
                return SchemeCriterionResult(
                    requirement=label,
                    condition=condition_text,
                    mandatory=mandatory,
                    status="met",
                    source_page=source_page,
                    source_quote=source_quote,
                    business_value=business.business_size,
                    explanation="Business MSME classification matches the stated enterprise size requirement.",
                )
            return SchemeCriterionResult(
                requirement=label,
                condition=condition_text,
                mandatory=mandatory,
                status="not_met",
                source_page=source_page,
                source_quote=source_quote,
                business_value=business.business_size,
                explanation=f"Scheme specifies {', '.join(expected_sizes)}, while profile lists {business.business_size}.",
                recommended_next_step="Verify official scheme guidelines for enterprise size caps.",
            )

    # Check Udyam registration
    if "udyam" in combined:
        if business.udyam_number and business.udyam_number.strip():
            return SchemeCriterionResult(
                requirement=label,
                condition=condition_text,
                mandatory=mandatory,
                status="met",
                source_page=source_page,
                source_quote=source_quote,
                business_value=business.udyam_number,
                explanation="Udyam Registration Number is recorded in your business profile.",
            )
        return SchemeCriterionResult(
            requirement=label,
            condition=condition_text,
            mandatory=mandatory,
            status="unknown",
            source_page=source_page,
            source_quote=source_quote,
            business_value=None,
            explanation="Udyam Registration Number is not recorded in your business profile.",
            recommended_next_step="Add your Udyam Registration Number or register at udyamregistration.gov.in.",
        )

    # Check industry / manufacturing sector
    if ctype == "industry" or "sector" in combined or "manufacturing" in combined:
        expected_ind = list(cond.get("expected_values") or []) or [condition_text]
        avail_ind = [business.industry, business.category]
        matched = _text_overlap(expected_ind, avail_ind)
        if matched is True:
            return SchemeCriterionResult(
                requirement=label,
                condition=condition_text,
                mandatory=mandatory,
                status="met",
                source_page=source_page,
                source_quote=source_quote,
                business_value=f"{business.industry} / {business.category}",
                explanation="Business industry/category aligns with stated sector condition.",
            )
        if matched is False:
            return SchemeCriterionResult(
                requirement=label,
                condition=condition_text,
                mandatory=mandatory,
                status="not_met",
                source_page=source_page,
                source_quote=source_quote,
                business_value=f"{business.industry} / {business.category}",
                explanation="Business industry/category does not match the stated sector restriction.",
                recommended_next_step="Verify NIC code applicability in official scheme rules.",
            )

    # Default: unknown (needs verification, never assumed passed)
    return SchemeCriterionResult(
        requirement=label,
        condition=condition_text,
        mandatory=mandatory,
        status="unknown",
        source_page=source_page,
        source_quote=source_quote,
        business_value=None,
        explanation="Cannot be verified automatically from the shared business profile alone.",
        recommended_next_step="Verify this condition against company records and official portal guidelines.",
    )


def _build_factor(name: str, expected: list[str], available: list[str], unknown_msg: str) -> SchemeMatchFactor:
    matched = _text_overlap(expected, available)
    weight = SCHEME_WEIGHTS[name]
    if matched is True:
        return SchemeMatchFactor(
            name=name,  # type: ignore[arg-type]
            weight=weight,
            status="match",
            points=weight,
            explanation="Business profile matches the scheme's stated criteria.",
        )
    if matched is False:
        return SchemeMatchFactor(
            name=name,  # type: ignore[arg-type]
            weight=weight,
            status="no_match",
            points=0,
            explanation="No direct match found against the stated criteria; verify official norms.",
        )
    return SchemeMatchFactor(
        name=name,  # type: ignore[arg-type]
        weight=weight,
        status="unknown",
        points=0,
        explanation=unknown_msg,
    )


def assess_scheme_eligibility(
    business: BusinessProfileData,
    scheme: dict[str, Any] | ExtractedScheme,
    uploaded_documents: list[dict[str, Any]] | None = None,
) -> SchemeEligibilityAssessment:
    """Compute transparent 0-100 scheme recommendation score separately from mandatory rules."""
    norm = _scheme_to_normalized_dict(scheme)
    docs = uploaded_documents or []

    criteria_results = [
        _evaluate_condition(cond, business, norm)
        for cond in norm["eligibility_conditions"]
    ]
    # Also enforce size requirement even if not duplicated inside eligibility_conditions
    if norm["business_size_requirements"] and not any(
        "enterprise size" in c.requirement.casefold() or "msme classification" in c.requirement.casefold()
        for c in criteria_results
    ):
        criteria_results.append(
            _evaluate_condition(
                {
                    "criterion_type": "business_size",
                    "label": "MSME classification",
                    "condition": f"Eligible sizes: {', '.join(norm['business_size_requirements'])}",
                    "mandatory": True,
                    "expected_values": norm["business_size_requirements"],
                },
                business,
                norm,
            )
        )

    industry_factor = _build_factor(
        "industry",
        [norm["industry"]] if norm["industry"] else [],
        [business.industry, business.category],
        "Scheme industry scope not specified.",
    )
    category_expected = [
        norm["industry"],
        *norm["target_beneficiaries"],
    ]
    category_factor = _build_factor(
        "business_category",
        [item for item in category_expected if item],
        [business.category, *business.capabilities.products, *business.capabilities.services],
        "Insufficient category details to verify automatically.",
    )
    size_factor = _build_factor(
        "msme_classification",
        norm["business_size_requirements"],
        [business.business_size] if business.business_size else [],
        "Enterprise size criteria not specified.",
    )
    loc_expected = [norm["location_requirements"]] if norm["location_requirements"] else []
    location_factor = _build_factor(
        "location",
        loc_expected,
        [business.state, business.district, business.location],
        "Location applicability not specified.",
    )

    reg_reqs = norm["required_registrations"]
    avail_regs = [
        *(["Udyam Registration"] if business.udyam_number else []),
        *(["Certificate of Incorporation"] if "private" in business.registration_type.casefold() or "llp" in business.registration_type.casefold() else []),
        business.registration_type,
    ]
    registration_factor = _build_factor(
        "registration",
        reg_reqs,
        avail_regs,
        "No registration prerequisites specified; verify Udyam/entity proof.",
    )

    # Other criteria (15%): ratio of met criteria among remaining non-size/industry criteria, else unknown
    other_criteria = [
        c for c in criteria_results if c.requirement.casefold() not in {"msme classification", "enterprise size", "industry applicability"}
    ]
    if other_criteria:
        met_count = sum(1 for c in other_criteria if c.status == "met")
        not_met_count = sum(1 for c in other_criteria if c.status == "not_met")
        if met_count == len(other_criteria):
            other_factor = SchemeMatchFactor(
                name="other_criteria",
                weight=15,
                status="match",
                points=15,
                explanation="All additional stated conditions match the business profile.",
            )
        elif not_met_count > 0 and met_count == 0:
            other_factor = SchemeMatchFactor(
                name="other_criteria",
                weight=15,
                status="no_match",
                points=0,
                explanation="Stated additional conditions were not met.",
            )
        elif met_count > 0:
            pts = round(15 * (met_count / len(other_criteria)))
            other_factor = SchemeMatchFactor(
                name="other_criteria",
                weight=15,
                status="match",
                points=pts,
                explanation=f"{met_count} of {len(other_criteria)} additional condition(s) matched; verify remaining items.",
            )
        else:
            other_factor = SchemeMatchFactor(
                name="other_criteria",
                weight=15,
                status="unknown",
                points=0,
                explanation="Additional scheme conditions require manual verification.",
            )
    else:
        other_factor = SchemeMatchFactor(
            name="other_criteria",
            weight=15,
            status="unknown",
            points=0,
            explanation="No additional criteria extracted; verify full scheme guidelines.",
        )

    factors = [
        industry_factor,
        category_factor,
        size_factor,
        location_factor,
        registration_factor,
        other_factor,
    ]
    match_score = sum(f.points for f in factors)
    score_coverage = sum(f.weight for f in factors if f.status != "unknown")

    mandatory_results = [c for c in criteria_results if c.mandatory is True]
    mandatory_failures = [c for c in mandatory_results if c.status == "not_met"]
    mandatory_unknowns = [c for c in mandatory_results if c.status == "unknown"]
    mandatory_passed = len(mandatory_failures) == 0

    if mandatory_failures:
        eligibility_status: Literal[
            "potentially_eligible",
            "potentially_eligible_verification_required",
            "eligibility_gap_identified",
            "insufficient_information",
            "appears_ineligible_based_on_stated_conditions",
        ] = "appears_ineligible_based_on_stated_conditions"
    elif mandatory_unknowns:
        has_profile = bool(business.industry or business.business_size or business.state)
        eligibility_status = (
            "eligibility_gap_identified" if has_profile else "insufficient_information"
        )
    elif not criteria_results:
        eligibility_status = "insufficient_information"
    elif any(c.status == "unknown" for c in criteria_results):
        eligibility_status = "potentially_eligible_verification_required"
    else:
        eligibility_status = "potentially_eligible"

    missing_docs = detect_scheme_missing_documents(business, docs, scheme)
    missing_info = [
        f"{c.requirement}: {c.explanation}"
        for c in criteria_results
        if c.status == "unknown"
    ]
    if not business.udyam_number and any("udyam" in r.casefold() for r in reg_reqs):
        if not any("udyam" in m.casefold() for m in missing_info):
            missing_info.append("Udyam Registration Number is not set in your business profile.")

    reasons: list[str] = []
    for f in factors:
        if f.status == "match":
            reasons.append(f"{f.name.replace('_', ' ').title()} ({f.points}/{f.weight}): {f.explanation}")
    if mandatory_failures:
        reasons.insert(
            0,
            "Mandatory condition not met: "
            + "; ".join(f"{c.requirement} ({c.explanation})" for c in mandatory_failures),
        )
    if not reasons:
        reasons.append("Limited automatic overlap; review official eligibility guidelines manually.")

    explanation = (
        f"Score {match_score}/100 ({score_coverage}% criteria evaluated). "
        + (
            "One or more mandatory conditions appear unmet based on stated profile values."
            if mandatory_failures
            else "No mandatory mismatches detected, but official portal verification is required."
        )
    )

    return SchemeEligibilityAssessment(
        eligibility_status=eligibility_status,
        match_score=match_score,
        score_coverage=score_coverage,
        mandatory_passed=mandatory_passed,
        factors=factors,
        criteria=criteria_results,
        missing_information=missing_info,
        missing_documents=missing_docs,
        recommendation_reasons=reasons,
        match_explanation=explanation,
        disclaimer=(
            "Indicative assessment only. SchemeSense never guarantees scheme approval, subsidy "
            "availability, or official eligibility; verify current norms on the official portal."
        ),
    )
