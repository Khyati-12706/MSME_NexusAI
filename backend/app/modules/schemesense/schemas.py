"""Pydantic schemas for SchemeSense."""

from typing import Any, Literal, Optional
from uuid import UUID
from pydantic import BaseModel, Field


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
