"""Deterministic tender-to-business matching and eligibility gap assessment."""

import re
from typing import Literal

from app.modules.tenderpilot.schemas import (
    EligibilityAssessment,
    EligibilityCriterionResult,
    ExtractedTender,
    MatchFactor,
)
from app.schemas.business import BusinessProfileData


WEIGHTS: dict[str, int] = {
    "industry": 20,
    "product": 20,
    "technical": 20,
    "capacity": 15,
    "experience": 10,
    "certification": 10,
    "location": 5,
}
STOP_WORDS = {
    "a", "an", "and", "are", "as", "at", "be", "by", "for", "from", "in",
    "is", "of", "on", "or", "the", "to", "with", "must", "shall", "required",
    "minimum", "supply", "providing", "provide", "work", "works", "services",
}


def _normalize(value: str) -> str:
    return " ".join(re.findall(r"[a-z0-9]+", value.casefold()))


def _tokens(value: str) -> set[str]:
    return {token for token in _normalize(value).split() if token not in STOP_WORDS and len(token) > 1}


def _matches(expected: list[str], available: list[str]) -> bool | None:
    """Return match, mismatch, or unknown using conservative normalized text comparison."""
    expected_values = [_normalize(value) for value in expected if value.strip()]
    available_values = [_normalize(value) for value in available if value.strip()]
    if not expected_values or not available_values:
        return None
    if any(
        expected_value == available_value
        or expected_value in available_value
        or available_value in expected_value
        for expected_value in expected_values
        for available_value in available_values
    ):
        return True
    expected_tokens = set().union(*(_tokens(value) for value in expected_values))
    available_tokens = set().union(*(_tokens(value) for value in available_values))
    if expected_tokens and expected_tokens.intersection(available_tokens):
        return True
    return False


def _values_from_condition(condition: str, expected_values: list[str]) -> list[str]:
    return expected_values or ([condition] if condition.strip() else [])


def _business_values_for(criterion, business: BusinessProfileData) -> list[str]:
    requirement_type = criterion.requirement_type
    if requirement_type == "industry":
        return [value for value in (business.industry, business.category) if value]
    if requirement_type == "product":
        return business.capabilities.products
    if requirement_type == "location":
        return [value for value in (business.state, business.district, business.location) if value]
    if requirement_type == "capacity":
        return [business.capabilities.production_capacity] if business.capabilities.production_capacity else []
    if requirement_type == "technical":
        return [
            *business.capabilities.products,
            *business.capabilities.services,
            *business.capabilities.machinery,
        ]
    if requirement_type == "registration" and (
        "udyam" in criterion.label.casefold() or "udyam" in criterion.condition.casefold()
    ):
        return [business.udyam_number] if business.udyam_number else []
    return []


def _criterion_status(criterion, business: BusinessProfileData) -> tuple[str, str, str | None]:
    expected = _values_from_condition(criterion.condition, criterion.expected_values)
    requirement_type = criterion.requirement_type
    available = _business_values_for(criterion, business)
    matched = _matches(expected, available)
    if matched is True:
        return "met", "Profile information matches the extracted condition.", None
    if matched is False:
        if requirement_type in {"industry", "product", "location", "registration"}:
            return "not_met", "The stated profile value does not match the extracted condition.", None
        return "unknown", "The available profile does not establish this condition.", "Verify against business records."
    return "unknown", "Required business information is not present in the shared profile.", "Add or verify this information before relying on the assessment."


def _factor_match(name: str, expected: list[str], available: list[str]) -> MatchFactor:
    matched = _matches(expected, available)
    if matched is True:
        return MatchFactor(name=name, weight=WEIGHTS[name], status="match", points=WEIGHTS[name], explanation="Tender and profile descriptions overlap.")
    if matched is False:
        return MatchFactor(name=name, weight=WEIGHTS[name], status="no_match", points=0, explanation="No normalized text overlap found; review the original conditions.")
    return MatchFactor(name=name, weight=WEIGHTS[name], status="unknown", points=0, explanation="Insufficient tender or profile information; not counted as a pass.")


def assess_tender_eligibility(
    business: BusinessProfileData,
    tender: ExtractedTender,
) -> EligibilityAssessment:
    """Score fit and assess extracted conditions without treating missing data as a pass."""
    criterion_results: list[EligibilityCriterionResult] = []
    for criterion in tender.requirements:
        status, explanation, next_step = _criterion_status(criterion, business)
        criterion_results.append(
            EligibilityCriterionResult(
                requirement=criterion.label,
                condition=criterion.condition,
                mandatory=criterion.mandatory,
                status=status,
                source_page=criterion.source_page,
                source_quote=criterion.source_quote,
                business_value="; ".join(_business_values_for(criterion, business)) or None,
                explanation=explanation,
                recommended_next_step=next_step,
            )
        )

    industry_expected = [tender.industry or ""]
    industry_factor = _factor_match(
        "industry", industry_expected, [business.industry, business.category]
    )
    product_factor = _factor_match(
        "product",
        [item.value for item in tender.product_specifications],
        business.capabilities.products,
    )
    technical_factor = _factor_match(
        "technical",
        [item.value for item in tender.technical_requirements],
        [
            *business.capabilities.products,
            *business.capabilities.services,
            *business.capabilities.machinery,
        ],
    )
    capacity_factor = _factor_match(
        "capacity",
        [item.value for item in tender.technical_requirements if "capacity" in item.value.casefold() or "quantity" in item.value.casefold()],
        [business.capabilities.production_capacity],
    )
    experience_factor = _factor_match(
        "experience",
        [tender.previous_experience.value] if tender.previous_experience else [],
        [],
    )
    certification_factor = _factor_match(
        "certification",
        [item.value for item in tender.certifications],
        [],
    )
    location_factor = _factor_match(
        "location",
        [tender.location or ""],
        [business.state, business.district, business.location],
    )
    factors = [
        industry_factor,
        product_factor,
        technical_factor,
        capacity_factor,
        experience_factor,
        certification_factor,
        location_factor,
    ]
    match_score = sum(factor.points for factor in factors)
    evaluated_weight = sum(factor.weight for factor in factors if factor.status != "unknown")
    coverage_score = round(evaluated_weight)

    mandatory_results = [result for result in criterion_results if result.mandatory is True]
    mandatory_failures = [result for result in mandatory_results if result.status == "not_met"]
    mandatory_unknowns = [result for result in mandatory_results if result.status == "unknown"]
    if mandatory_failures:
        eligibility_status: Literal[
            "potentially_eligible", "potentially_eligible_verification_required",
            "eligibility_gap_identified", "insufficient_business_information",
            "appears_ineligible_based_on_stated_conditions",
        ] = "appears_ineligible_based_on_stated_conditions"
    elif mandatory_unknowns:
        known_profile_fields = bool(
            business.industry or business.capabilities.products or business.state
        )
        eligibility_status = (
            "eligibility_gap_identified" if known_profile_fields
            else "insufficient_business_information"
        )
    elif not criterion_results:
        eligibility_status = "insufficient_business_information"
    elif any(result.status == "unknown" for result in criterion_results):
        eligibility_status = "potentially_eligible_verification_required"
    else:
        eligibility_status = "potentially_eligible"

    return EligibilityAssessment(
        eligibility_status=eligibility_status,
        match_score=match_score,
        score_coverage=coverage_score,
        factors=factors,
        criteria=criterion_results,
        disclaimer="Indicative analysis only. Verify each condition against the complete official tender and business records; this is not an eligibility guarantee.",
    )
