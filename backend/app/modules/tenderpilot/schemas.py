"""Pydantic schemas for TenderPilot."""

from typing import Any, Literal, Optional
from uuid import UUID
from pydantic import BaseModel, Field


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
