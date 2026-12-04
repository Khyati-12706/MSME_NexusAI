"""Pydantic schemas for SupplyGuard (Phase 2)."""

from datetime import datetime
from typing import Any, Literal, Optional
from uuid import UUID
from pydantic import BaseModel, Field

UrgencyLevel = Literal["critical", "high", "medium", "low"]


class SupplyGuardEnvelope(BaseModel):
    """Standard shared module response envelope."""

    success: bool = True
    module: Literal["supplyguard"] = "supplyguard"
    business_id: UUID
    result: dict[str, Any] = Field(default_factory=dict)
    message: str = "Request processed successfully"


class InventoryCreateRequest(BaseModel):
    """Payload to create an inventory item."""

    business_id: UUID
    material_name: str = Field(..., min_length=1, max_length=160)
    category: str = Field(..., min_length=1, max_length=100)
    quantity_available: float = Field(..., ge=0)
    unit: str = Field(default="kg", min_length=1, max_length=30)
    minimum_stock: float = Field(default=0, ge=0)
    daily_consumption: float = Field(default=0, ge=0)
    reorder_level: float = Field(default=0, ge=0)


class InventoryUpdateRequest(BaseModel):
    """Payload to update an inventory item."""

    material_name: Optional[str] = Field(default=None, min_length=1, max_length=160)
    category: Optional[str] = Field(default=None, min_length=1, max_length=100)
    quantity_available: Optional[float] = Field(default=None, ge=0)
    unit: Optional[str] = Field(default=None, min_length=1, max_length=30)
    minimum_stock: Optional[float] = Field(default=None, ge=0)
    daily_consumption: Optional[float] = Field(default=None, ge=0)
    reorder_level: Optional[float] = Field(default=None, ge=0)


class InventoryItemOut(BaseModel):
    """Inventory item enriched with deterministic days remaining and risk status."""

    id: UUID
    business_id: UUID
    material_name: str
    category: str
    quantity_available: float
    unit: str
    minimum_stock: float
    daily_consumption: float
    reorder_level: float
    days_remaining: Optional[float] = None
    urgency: UrgencyLevel = "low"
    is_low_stock: bool = False
    updated_at: Optional[datetime] = None


class SupplierCreateRequest(BaseModel):
    """Payload to add a supplier."""

    business_id: UUID
    supplier_name: str = Field(..., min_length=2, max_length=180)
    contact_info: str = Field(default="", max_length=200)
    location: str = Field(..., min_length=2, max_length=160)
    materials: list[str] = Field(default_factory=list)
    specifications: str = Field(default="", max_length=1000)
    price_per_unit: float = Field(default=0, ge=0)
    minimum_order_quantity: float = Field(default=1, ge=0)
    estimated_delivery_days: int = Field(default=7, ge=0, le=365)
    availability_status: str = Field(default="available", max_length=40)
    is_simulated: bool = False


class SupplierUpdateRequest(BaseModel):
    """Payload to update an existing supplier."""

    supplier_name: Optional[str] = Field(default=None, min_length=2, max_length=180)
    contact_info: Optional[str] = Field(default=None, max_length=200)
    location: Optional[str] = Field(default=None, min_length=2, max_length=160)
    materials: Optional[list[str]] = None
    specifications: Optional[str] = Field(default=None, max_length=1000)
    price_per_unit: Optional[float] = Field(default=None, ge=0)
    minimum_order_quantity: Optional[float] = Field(default=None, ge=0)
    estimated_delivery_days: Optional[int] = Field(default=None, ge=0, le=365)
    availability_status: Optional[str] = Field(default=None, max_length=40)
    is_simulated: Optional[bool] = None


class SupplierOut(BaseModel):
    """Supplier record."""

    id: UUID
    business_id: UUID
    supplier_name: str
    contact_info: str = ""
    location: str
    materials: list[str] = Field(default_factory=list)
    specifications: str = ""
    price_per_unit: float
    minimum_order_quantity: float
    estimated_delivery_days: int
    availability_status: str
    is_simulated: bool = False
    created_at: Optional[datetime] = None


class ShortageAlertOut(BaseModel):
    """Rule-based stock shortage alert."""

    inventory_item_id: UUID
    material_name: str
    urgency: UrgencyLevel
    reasons: list[str]
    quantity_available: float
    unit: str
    days_remaining: Optional[float] = None
    has_active_supplier: bool


class SupplyGuardAnalyzeRequest(BaseModel):
    """Request payload for POST /api/supplyguard/analyze (matches shared API contract)."""

    business_id: UUID
    analysis_type: str = Field(default="supplier_risk", max_length=60)
    raw_material: Optional[str] = Field(default=None, max_length=160)
    current_stock_days: Optional[int] = Field(default=None, ge=0)
    supplier_name: Optional[str] = Field(default=None, max_length=160)
    reported_delay_days: Optional[int] = Field(default=None, ge=0)
    query: str = Field(..., min_length=3, max_length=2000)
    constraints: dict[str, Any] = Field(default_factory=dict)


class RecoveryRecommendationRequest(BaseModel):
    """Request payload for POST /api/supplyguard/recommendations."""

    business_id: UUID
    material_name: str = Field(..., min_length=1, max_length=160)
    supplier_issue: str = Field(
        default="Supplier delay or low stock threshold breach",
        max_length=500,
    )
    preferred_location: Optional[str] = Field(default=None, max_length=120)

