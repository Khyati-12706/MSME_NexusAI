"""Pydantic schemas for TenderPilot."""

from datetime import date
from typing import Any, Literal, Optional
from uuid import UUID
from pydantic import BaseModel, ConfigDict, Field, model_validator


class TenderPilotEnvelope(BaseModel):
    """Standard shared module response envelope."""

    success: bool = True
    module: Literal["tenderpilot"] = "tenderpilot"
    business_id: UUID
    result: dict[str, Any] = Field(default_factory=dict)
    message: str = "Request processed successfully"


class TenderAnalyzeRequest(BaseModel):
    """Request payload for POST /api/tenders/analyze (matches shared API contract)."""

    business_id: UUID
    action: Literal["discover", "extract", "analyze", "bid_checklist"] = "analyze"
    query: str = Field(..., min_length=3, max_length=2000)
    tender_reference: Optional[str] = Field(default=None, max_length=120)
    document_id: Optional[UUID] = None
    tender_text: Optional[str] = Field(default=None, max_length=15000)


class SourcedText(BaseModel):
    """Tender fact with page-level provenance where available."""

    model_config = ConfigDict(extra="forbid")

    value: str = Field(min_length=1, max_length=2000)
    source_page: int | None = Field(default=None, ge=1)
    source_quote: str | None = Field(default=None, max_length=1000)


class TenderCriterion(BaseModel):
    """One extracted condition, kept separate from business eligibility."""

    model_config = ConfigDict(extra="forbid")

    requirement_type: Literal[
        "industry", "product", "technical", "capacity", "turnover",
        "experience", "certification", "registration", "location",
        "delivery", "participation", "other",
    ] = "other"
    label: str = Field(min_length=1, max_length=200)
    condition: str = Field(min_length=1, max_length=2000)
    mandatory: bool | None = None
    expected_values: list[str] = Field(default_factory=list, max_length=30)
    source_page: int | None = Field(default=None, ge=1)
    source_quote: str | None = Field(default=None, max_length=1000)


class ExtractedTender(BaseModel):
    """Validated Gemini extraction; absent tender facts remain null/empty."""

    model_config = ConfigDict(extra="forbid")

    tender_title: str | None = Field(default=None, max_length=300)
    reference_number: str | None = Field(default=None, max_length=120)
    issuing_organisation: str | None = Field(default=None, max_length=300)
    department: str | None = Field(default=None, max_length=200)
    location: str | None = Field(default=None, max_length=200)
    industry: str | None = Field(default=None, max_length=120)
    scope_of_work: SourcedText | None = None
    product_specifications: list[SourcedText] = Field(default_factory=list, max_length=100)
    technical_requirements: list[SourcedText] = Field(default_factory=list, max_length=100)
    minimum_turnover: SourcedText | None = None
    previous_experience: SourcedText | None = None
    certifications: list[SourcedText] = Field(default_factory=list, max_length=50)
    emd_requirement: SourcedText | None = None
    tender_fee: SourcedText | None = None
    delivery_requirements: list[SourcedText] = Field(default_factory=list, max_length=50)
    required_documents: list[SourcedText] = Field(default_factory=list, max_length=100)
    submission_deadline: date | None = None
    deadline_source_page: int | None = Field(default=None, ge=1)
    deadline_source_quote: str | None = Field(default=None, max_length=1000)
    participation_conditions: list[SourcedText] = Field(default_factory=list, max_length=50)
    requirements: list[TenderCriterion] = Field(default_factory=list, max_length=150)
    extraction_confidence: float | None = Field(default=None, ge=0, le=1)


class ExtractionRequest(BaseModel):
    """Request extraction from an owned stored PDF or supplied tender text."""

    business_id: UUID
    document_id: UUID | None = None
    tender_text: str | None = Field(default=None, min_length=50, max_length=15000)

    @model_validator(mode="after")
    def require_one_source(self) -> "ExtractionRequest":
        if (self.document_id is None) == (self.tender_text is None):
            raise ValueError("Provide exactly one of document_id or tender_text.")
        return self


class TenderMatchRequest(BaseModel):
    """Run deterministic assessment against already structured tender facts."""

    business_id: UUID
    tender: ExtractedTender


class MatchFactor(BaseModel):
    name: Literal[
        "industry", "product", "technical", "capacity", "experience",
        "certification", "location",
    ]
    weight: int = Field(ge=0, le=100)
    status: Literal["match", "no_match", "unknown"]
    points: int = Field(ge=0, le=100)
    explanation: str


class EligibilityCriterionResult(BaseModel):
    requirement: str
    condition: str
    mandatory: bool | None
    status: Literal["met", "not_met", "unknown"]
    source_page: int | None = None
    source_quote: str | None = None
    business_value: str | None = None
    explanation: str
    recommended_next_step: str | None = None


class EligibilityAssessment(BaseModel):
    eligibility_status: Literal[
        "potentially_eligible",
        "potentially_eligible_verification_required",
        "eligibility_gap_identified",
        "insufficient_business_information",
        "appears_ineligible_based_on_stated_conditions",
    ]
    match_score: int = Field(ge=0, le=100)
    score_coverage: int = Field(ge=0, le=100)
    factors: list[MatchFactor]
    criteria: list[EligibilityCriterionResult]
    disclaimer: str


class TenderDocumentUploadResult(BaseModel):
    """Metadata returned after a private tender PDF is stored."""

    document_id: UUID
    business_id: UUID
    tender_id: Optional[UUID] = None
    file_name: str
    mime_type: str
    file_size_bytes: int
    storage_bucket: str
    extraction_status: Literal["not_started"] = "not_started"


class DemoTenderImportResult(BaseModel):
    """Summary of clearly labelled illustrative sample records."""

    imported: int
    skipped_existing: int
    tenders: list[dict[str, Any]] = Field(default_factory=list)
    dataset_label: str = "Illustrative demo data — not live government tenders"


BidChecklistStatus = Literal[
    "Not Started",
    "In Progress",
    "Completed",
    "Needs Verification",
]

BidWorkspaceStatus = Literal[
    "watching",
    "preparing",
    "ready_for_review",
    "submitted_offline",
    "archived",
]


class BidChecklistItem(BaseModel):
    """Single preparation checklist step with saved progress state."""

    id: str = Field(min_length=1, max_length=100)
    title: str = Field(min_length=1, max_length=300)
    category: Literal[
        "eligibility", "technical", "commercial", "administrative", "compliance"
    ] = "administrative"
    status: BidChecklistStatus = "Not Started"
    mandatory: bool | None = None
    source_page: int | None = Field(default=None, ge=1)
    source_quote: str | None = Field(default=None, max_length=1000)
    notes: str = Field(default="", max_length=1000)


class RequiredDocumentChecklistItem(BaseModel):
    """Required tender document entry paired with business availability status."""

    id: str = Field(min_length=1, max_length=100)
    document_name: str = Field(min_length=1, max_length=300)
    status: BidChecklistStatus = "Not Started"
    availability_status: Literal[
        "available_in_profile",
        "uploaded_in_vault",
        "missing_or_unverified",
    ] = "missing_or_unverified"
    matched_source: str | None = Field(default=None, max_length=300)
    source_page: int | None = Field(default=None, ge=1)
    source_quote: str | None = Field(default=None, max_length=1000)
    notes: str = Field(default="", max_length=1000)


class MissingDocumentFinding(BaseModel):
    """Document required by the tender that is absent or unverified in business records."""

    document_name: str
    reason: str
    source_page: int | None = None
    recommended_action: str


class BidOutlineSection(BaseModel):
    """Editable draft section for technical or administrative bid outlines."""

    heading: str = Field(min_length=1, max_length=200)
    guidance: str = Field(default="", max_length=1000)
    draft_points: list[str] = Field(default_factory=list, max_length=30)
    needs_verification: list[str] = Field(default_factory=list, max_length=20)


class BidDocumentOutline(BaseModel):
    """User-reviewed draft bid outline (never auto-submitted)."""

    outline_type: Literal["technical", "administrative"]
    title: str = Field(min_length=1, max_length=300)
    draft_notice: str = (
        "User-reviewed draft outline only. Verify every figure and enclosure against company "
        "records and official tender documents. MSME Nexus AI never auto-submits bids."
    )
    sections: list[BidOutlineSection] = Field(default_factory=list, max_length=20)
    edited_notes: str = Field(default="", max_length=4000)


class BidWorkspaceUpdateRequest(BaseModel):
    """Update saved tender flag, checklist item states, and draft outlines."""

    business_id: UUID
    document_id: UUID | None = None
    is_saved: bool | None = None
    bid_status: BidWorkspaceStatus | None = None
    preparation_checklist: list[BidChecklistItem] | None = None
    required_documents_checklist: list[RequiredDocumentChecklistItem] | None = None
    technical_outline: BidDocumentOutline | None = None
    administrative_outline: BidDocumentOutline | None = None
    notes: str | None = Field(default=None, max_length=4000)


class SaveExtractedTenderRequest(BaseModel):
    """Persist an extracted tender notice into the workspace and initialize bid prep."""

    business_id: UUID
    document_id: UUID | None = None
    extracted_tender: ExtractedTender
    is_saved: bool = True
