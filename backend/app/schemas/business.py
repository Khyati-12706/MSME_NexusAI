"""Business profile and capabilities schemas."""

from datetime import datetime
from typing import Optional
from uuid import UUID
from pydantic import BaseModel, EmailStr, Field


class BusinessCapabilitiesInput(BaseModel):
    """Capabilities, production capacity, machinery, and raw materials."""

    products: list[str] = Field(default_factory=list)
    services: list[str] = Field(default_factory=list)
    production_capacity: str = Field(default="", max_length=250)
    machinery: list[str] = Field(default_factory=list)
    raw_materials: list[str] = Field(default_factory=list)


class BusinessCapabilitiesOut(BusinessCapabilitiesInput):
    """Persisted capabilities record."""

    id: Optional[UUID] = None
    business_id: Optional[UUID] = None
    created_at: Optional[datetime] = None


class BusinessRegisterRequest(BaseModel):
    """Business registration payload matching the MSME onboarding form."""

    business_name: str = Field(..., min_length=2, max_length=200)
    owner_name: str = Field(..., min_length=2, max_length=120)
    email: EmailStr
    phone: str = Field(..., min_length=7, max_length=20)
    registration_type: str = Field(..., min_length=2, max_length=80)
    udyam_number: Optional[str] = Field(default=None, max_length=40)

    industry: str = Field(..., min_length=2, max_length=120)
    category: str = Field(..., min_length=2, max_length=120)
    business_size: str = Field(..., min_length=2, max_length=50)
    location: str = Field(..., min_length=2, max_length=200)
    state: str = Field(..., min_length=2, max_length=80)
    district: str = Field(..., min_length=2, max_length=80)
    description: str = Field(default="", max_length=2000)

    capabilities: BusinessCapabilitiesInput = Field(
        default_factory=BusinessCapabilitiesInput
    )


class BusinessUpdateRequest(BaseModel):
    """Payload to update an existing business profile and capabilities."""

    business_name: Optional[str] = Field(default=None, min_length=2, max_length=200)
    owner_name: Optional[str] = Field(default=None, min_length=2, max_length=120)
    email: Optional[EmailStr] = None
    phone: Optional[str] = Field(default=None, min_length=7, max_length=20)
    registration_type: Optional[str] = Field(default=None, min_length=2, max_length=80)
    udyam_number: Optional[str] = Field(default=None, max_length=40)

    industry: Optional[str] = Field(default=None, min_length=2, max_length=120)
    category: Optional[str] = Field(default=None, min_length=2, max_length=120)
    business_size: Optional[str] = Field(default=None, min_length=2, max_length=50)
    location: Optional[str] = Field(default=None, min_length=2, max_length=200)
    state: Optional[str] = Field(default=None, min_length=2, max_length=80)
    district: Optional[str] = Field(default=None, min_length=2, max_length=80)
    description: Optional[str] = Field(default=None, max_length=2000)

    capabilities: Optional[BusinessCapabilitiesInput] = None


class BusinessProfileData(BaseModel):
    """Complete business profile combined with capabilities and completion score."""

    id: UUID
    owner_id: UUID
    business_name: str
    owner_name: str = ""
    email: str = ""
    phone: str = ""
    registration_type: str
    udyam_number: Optional[str] = None
    industry: str
    category: str
    business_size: str
    location: str
    state: str
    district: str
    description: str = ""
    capabilities: BusinessCapabilitiesOut = Field(
        default_factory=BusinessCapabilitiesOut
    )
    completion_percentage: int = 0
    missing_fields: list[str] = Field(default_factory=list)
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None


class BusinessProfileResponse(BaseModel):
    """Standard API response wrapping a business profile."""

    success: bool = True
    business: BusinessProfileData
    message: str = "Business profile retrieved successfully"

