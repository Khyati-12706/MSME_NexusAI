"""Supplier directory CRUD and filtering service for SupplyGuard."""

from typing import Any, Optional
from uuid import UUID
from fastapi import status
from postgrest.exceptions import APIError

from app.api.deps import AuthenticatedUser
from app.core.exceptions import AppException
from app.database.supabase_client import get_supabase_user_client
from app.modules.supplyguard.schemas import (
    SupplierCreateRequest,
    SupplierOut,
    SupplierUpdateRequest,
)
from app.services.business_service import get_business_profile


def _to_supplier_out(row: dict[str, Any]) -> SupplierOut:
    return SupplierOut(
        id=UUID(str(row["id"])),
        business_id=UUID(str(row["business_id"])),
        supplier_name=row["supplier_name"],
        contact_info=row.get("contact_info", ""),
        location=row["location"],
        materials=list(row.get("materials") or []),
        specifications=row.get("specifications", ""),
        price_per_unit=float(row.get("price_per_unit", 0)),
        minimum_order_quantity=float(row.get("minimum_order_quantity", 1)),
        estimated_delivery_days=int(row.get("estimated_delivery_days", 7)),
        availability_status=row.get("availability_status", "available"),
        is_simulated=bool(row.get("is_simulated", False)),
        created_at=row.get("created_at"),
    )


def create_supplier(
    current_user: AuthenticatedUser,
    payload: SupplierCreateRequest,
) -> SupplierOut:
    """Add a supplier to the business's SupplyGuard directory."""
    get_business_profile(current_user, payload.business_id)
    client = get_supabase_user_client(current_user.access_token)

    try:
        res = (
            client.table("suppliers")
            .insert(
                {
                    "business_id": str(payload.business_id),
                    "supplier_name": payload.supplier_name.strip(),
                    "contact_info": payload.contact_info.strip(),
                    "location": payload.location.strip(),
                    "materials": [m.strip() for m in payload.materials if m.strip()],
                    "specifications": payload.specifications.strip(),
                    "price_per_unit": payload.price_per_unit,
                    "minimum_order_quantity": payload.minimum_order_quantity,
                    "estimated_delivery_days": payload.estimated_delivery_days,
                    "availability_status": payload.availability_status.strip(),
                    "is_simulated": payload.is_simulated,
                }
            )
            .execute()
        )
        if not res.data:
            raise AppException(
                message="Failed to create supplier.",
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                error_code="SUPPLIER_CREATE_FAILED",
            )
        return _to_supplier_out(res.data[0])
    except APIError as exc:
        raise AppException(
            message=f"Database error creating supplier: {exc.message}",
            status_code=status.HTTP_400_BAD_REQUEST,
            error_code="DATABASE_ERROR",
        ) from exc


def list_suppliers(
    current_user: AuthenticatedUser,
    business_id: UUID,
    material: Optional[str] = None,
    location: Optional[str] = None,
    max_delivery_days: Optional[int] = None,
) -> list[SupplierOut]:
    """List suppliers for a business with material, location, and lead-time filters."""
    get_business_profile(current_user, business_id)
    client = get_supabase_user_client(current_user.access_token)

    try:
        res = (
            client.table("suppliers")
            .select("*")
            .eq("business_id", str(business_id))
            .order("created_at", desc=True)
            .execute()
        )
        suppliers = [_to_supplier_out(row) for row in (res.data or [])]

        if material:
            mat = material.strip().lower()
            suppliers = [
                s for s in suppliers if any(mat in m.lower() for m in s.materials)
            ]
        if location:
            loc = location.strip().lower()
            suppliers = [s for s in suppliers if loc in s.location.lower()]
        if max_delivery_days is not None:
            suppliers = [
                s
                for s in suppliers
                if s.estimated_delivery_days <= max_delivery_days
            ]
        return suppliers
    except APIError as exc:
        raise AppException(
            message=f"Database error listing suppliers: {exc.message}",
            status_code=status.HTTP_400_BAD_REQUEST,
            error_code="DATABASE_ERROR",
        ) from exc


def update_supplier(
    current_user: AuthenticatedUser,
    supplier_id: UUID,
    payload: SupplierUpdateRequest,
) -> SupplierOut:
    """Update an existing supplier record."""
    client = get_supabase_user_client(current_user.access_token)
    update_data: dict[str, Any] = {}
    for key, val in payload.model_dump(exclude_none=True).items():
        if isinstance(val, str):
            update_data[key] = val.strip()
        elif isinstance(val, list):
            update_data[key] = [str(item).strip() for item in val if str(item).strip()]
        else:
            update_data[key] = val

    if not update_data:
        raise AppException(
            message="No fields provided to update.",
            status_code=status.HTTP_400_BAD_REQUEST,
            error_code="EMPTY_UPDATE",
        )

    try:
        res = (
            client.table("suppliers")
            .update(update_data)
            .eq("id", str(supplier_id))
            .execute()
        )
        if not res.data:
            raise AppException(
                message="Supplier not found or access denied.",
                status_code=status.HTTP_404_NOT_FOUND,
                error_code="SUPPLIER_NOT_FOUND",
            )
        return _to_supplier_out(res.data[0])
    except APIError as exc:
        raise AppException(
            message=f"Database error updating supplier: {exc.message}",
            status_code=status.HTTP_400_BAD_REQUEST,
            error_code="DATABASE_ERROR",
        ) from exc
