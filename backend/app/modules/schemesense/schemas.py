"""Pydantic schemas for SchemeSense."""

from datetime import date
from typing import Any, Literal, Optional
from uuid import UUID
from pydantic import BaseModel, ConfigDict, Field, model_validator


class SchemeSenseEnvelope(BaseModel):
    """Standard shared module response envelope."""

    success: bool = True
    module: Literal["schemesense"] = "schemesense"
    business_id: UUID
    result: dict[str, Any] = Field(default_factory=dict)
    message: str = "Request processed successfully"


class SchemeMatchRequest(BaseModel):
    """Request payload for POST /api/schemes/match (matches shared API contract)."""

    business_id: UUID
    query: str = Field(..., min_length=3, max_length=2000)
    scheme_focus: list[str] = Field(default_factory=list)
    document_id: Optional[UUID] = None


class CuratedSchemeImportResult(BaseModel):
    """Summary of curated MSME schemes imported into the business workspace."""

    imported: int
    skipped_existing: int
    schemes: list[dict[str, Any]] = Field(default_factory=list)
    dataset_label: str = (
        "Curated Indian MSME scheme reference — verify live guidelines on official portals before applying"
    )


class SourcedSchemeText(BaseModel):
    """Extracted scheme fact with source page and quote provenance."""

    model_config = ConfigDict(extra="forbid")

    value: str = Field(min_length=1, max_length=2000)
    source_page: int | None = Field(default=None, ge=1)
    source_quote: str | None = Field(default=None, max_length=1000)


class SchemeCriterion(BaseModel):
    """Single extracted scheme eligibility condition."""

    model_config = ConfigDict(extra="forbid")

    criterion_type: Literal[
        "industry",
        "category",
        "business_size",
        "location",
        "registration",
        "financial",
        "certification",
        "other",
    ] = "other"
    label: str = Field(min_length=1, max_length=200)
    condition: str = Field(min_length=1, max_length=2000)
    mandatory: bool | None = None
    expected_values: list[str] = Field(default_factory=list, max_length=30)
    source_page: int | None = Field(default=None, ge=1)
    source_quote: str | None = Field(default=None, max_length=1000)


class ExtractedScheme(BaseModel):
    """Validated Gemini extraction of an official government scheme document."""

    model_config = ConfigDict(extra="forbid")

    scheme_name: str | None = Field(default=None, max_length=300)
    scheme_code: str | None = Field(default=None, max_length=120)
    government_department: str | None = Field(default=None, max_length=300)
    authority: str | None = Field(default=None, max_length=300)
    category: str | None = Field(default=None, max_length=120)
    description: str | None = Field(default=None, max_length=4000)
    beneficiary_categories: list[str] = Field(default_factory=list, max_length=30)
    industry_restrictions: list[str] = Field(default_factory=list, max_length=30)
    business_size_requirements: list[str] = Field(default_factory=list, max_length=20)
    location_requirements: str | None = Field(default=None, max_length=200)
    registration_requirements: list[SourcedSchemeText] = Field(default_factory=list, max_length=30)
    financial_requirements: SourcedSchemeText | None = None
    benefits: list[SourcedSchemeText] = Field(default_factory=list, max_length=40)
    required_documents: list[SourcedSchemeText] = Field(default_factory=list, max_length=60)
    eligibility_conditions: list[SchemeCriterion] = Field(default_factory=list, max_length=100)
    application_process: list[str] = Field(default_factory=list, max_length=30)
    important_dates: list[SourcedSchemeText] = Field(default_factory=list, max_length=20)
    application_deadline: date | None = None
    official_source_url: str | None = Field(default=None, max_length=500)
    extraction_confidence: float | None = Field(default=None, ge=0, le=1)


class SchemeExtractionRequest(BaseModel):
    """Request extraction from an owned scheme PDF or supplied scheme text."""

    business_id: UUID
    document_id: UUID | None = None
    scheme_text: str | None = Field(default=None, min_length=50, max_length=15000)

    @model_validator(mode="after")
    def require_one_source(self) -> "SchemeExtractionRequest":
        if (self.document_id is None) == (self.scheme_text is None):
            raise ValueError("Provide exactly one of document_id or scheme_text.")
        return self


class SaveExtractedSchemeRequest(BaseModel):
    """Save a validated extracted scheme into public.government_schemes."""

    business_id: UUID
    document_id: UUID | None = None
    extracted_scheme: ExtractedScheme


class SchemeMatchFactor(BaseModel):
    """Weighted deterministic dimension in the 0-100 scheme recommendation score."""

    name: Literal[
        "industry",
        "business_category",
        "msme_classification",
        "location",
        "registration",
        "other_criteria",
    ]
    weight: int = Field(ge=0, le=100)
    status: Literal["match", "no_match", "unknown"]
    points: int = Field(ge=0, le=100)
    explanation: str


class SchemeCriterionResult(BaseModel):
    """Per-condition deterministic assessment for a scheme."""

    requirement: str
    condition: str
    mandatory: bool | None
    status: Literal["met", "not_met", "unknown"]
    source_page: int | None = None
    source_quote: str | None = None
    business_value: str | None = None
    explanation: str
    recommended_next_step: str | None = None


class SchemeMissingDocumentItem(BaseModel):
    """Document required by the actual scheme compared against business records."""

    document_name: str
    info_available: bool
    uploaded_in_vault: bool
    matched_source: str | None = None
    what_business_must_provide: str
    manual_verification_required: bool = True
    source_page: int | None = None


class SchemeEligibilityAssessment(BaseModel):
    """Complete deterministic scheme eligibility, score, and missing doc report."""

    eligibility_status: Literal[
        "potentially_eligible",
        "potentially_eligible_verification_required",
        "eligibility_gap_identified",
        "insufficient_information",
        "appears_ineligible_based_on_stated_conditions",
    ]
    match_score: int = Field(ge=0, le=100)
    score_coverage: int = Field(ge=0, le=100)
    mandatory_passed: bool
    factors: list[SchemeMatchFactor]
    criteria: list[SchemeCriterionResult]
    missing_information: list[str]
    missing_documents: list[SchemeMissingDocumentItem]
    recommendation_reasons: list[str]
    match_explanation: str
    disclaimer: str


SchemeApplicationStatus = Literal[
    "watching",
    "preparing",
    "ready_for_review",
    "submitted_offline",
    "archived",
]

SchemeChecklistStatus = Literal[
    "Not Started",
    "In Progress",
    "Completed",
    "Needs Verification",
]


class SchemeApplicationChecklistItem(BaseModel):
    """A single user-controlled scheme application preparation step."""

    id: str = Field(min_length=1, max_length=100)
    title: str = Field(min_length=1, max_length=300)
    category: Literal["eligibility", "documents", "registration", "submission", "verification"] = "verification"
    status: SchemeChecklistStatus = "Not Started"
    mandatory: bool = True
    source_page: int | None = Field(default=None, ge=1)
    source_quote: str | None = Field(default=None, max_length=1000)
    notes: str = Field(default="", max_length=1000)


class SchemeApplicationDocumentItem(BaseModel):
    """Required scheme document paired with availability status."""

    id: str = Field(min_length=1, max_length=100)
    document_name: str = Field(min_length=1, max_length=300)
    status: SchemeChecklistStatus = "Not Started"
    availability_status: Literal[
        "available_in_profile",
        "uploaded_in_vault",
        "missing_or_unverified",
    ] = "missing_or_unverified"
    matched_source: str | None = Field(default=None, max_length=300)
    source_page: int | None = Field(default=None, ge=1)
    what_business_must_provide: str = Field(default="", max_length=1000)


class SchemeApplicationWorkspaceUpdateRequest(BaseModel):
    """Update an application workspace without permitting automatic submission."""

    business_id: UUID
    is_saved: bool | None = None
    application_status: SchemeApplicationStatus | None = None
    application_checklist: list[SchemeApplicationChecklistItem] | None = None
    required_documents_checklist: list[SchemeApplicationDocumentItem] | None = None
    target_submission_date: date | None = None
    notes: str | None = Field(default=None, max_length=4000)
