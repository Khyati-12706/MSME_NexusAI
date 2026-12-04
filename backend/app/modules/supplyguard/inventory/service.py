"""Inventory CRUD and enrichment service for SupplyGuard."""

from typing import Any, Optional
from uuid import UUID
from fastapi import status
from postgrest.exceptions import APIError

from app.api.deps import AuthenticatedUser
from app.core.exceptions import AppException
from app.database.supabase_client import get_supabase_user_client
from app.modules.supplyguard.risk_engine.shortage_detector import evaluate_item_shortage
from app.modules.supplyguard.schemas import (
    InventoryCreateRequest,
    InventoryItemOut,
    InventoryUpdateRequest,
)
from app.services.business_service import get_business_profile


def _to_inventory_out(
    row: dict[str, Any],
    suppliers: list[dict[str, Any]],
) -> InventoryItemOut:
    days_remaining, urgency, is_low_stock, _reasons = evaluate_item_shortage(
        row, suppliers
    )
    return InventoryItemOut(
        id=UUID(str(row["id"])),
        business_id=UUID(str(row["business_id"])),
        material_name=row["material_name"],
        category=row["category"],
        quantity_available=float(row["quantity_available"]),
        unit=row["unit"],
        minimum_stock=float(row["minimum_stock"]),
        daily_consumption=float(row["daily_consumption"]),
        reorder_level=float(row["reorder_level"]),
        days_remaining=days_remaining,
        urgency=urgency,
        is_low_stock=is_low_stock,
        updated_at=row.get("updated_at"),
    )


def create_inventory_item(
    current_user: AuthenticatedUser,
    payload: InventoryCreateRequest,
) -> InventoryItemOut:
    """Insert a new inventory item for an owned business."""
    get_business_profile(current_user, payload.business_id)
    client = get_supabase_user_client(current_user.access_token)

    try:
        res = (
            client.table("inventory_items")
            .insert(
                {
                    "business_id": str(payload.business_id),
                    "material_name": payload.material_name.strip(),
                    "category": payload.category.strip(),
                    "quantity_available": payload.quantity_available,
                    "unit": payload.unit.strip(),
                    "minimum_stock": payload.minimum_stock,
                    "daily_consumption": payload.daily_consumption,
                    "reorder_level": payload.reorder_level,
                }
            )
            .execute()
        )
        if not res.data:
            raise AppException(
                message="Failed to create inventory item.",
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                error_code="INVENTORY_CREATE_FAILED",
            )
        sup_res = (
            client.table("suppliers")
            .select("*")
            .eq("business_id", str(payload.business_id))
            .execute()
        )
        return _to_inventory_out(res.data[0], sup_res.data or [])
    except APIError as exc:
        raise AppException(
            message=f"Database error creating inventory item: {exc.message}",
            status_code=status.HTTP_400_BAD_REQUEST,
            error_code="DATABASE_ERROR",
        ) from exc


def list_inventory_items(
    current_user: AuthenticatedUser,
    business_id: UUID,
    search: Optional[str] = None,
    category: Optional[str] = None,
    low_stock_only: bool = False,
) -> list[InventoryItemOut]:
    """List inventory items for a business with optional search/filter."""
    get_business_profile(current_user, business_id)
    client = get_supabase_user_client(current_user.access_token)

    try:
        inv_res = (
            client.table("inventory_items")
            .select("*")
            .eq("business_id", str(business_id))
            .order("updated_at", desc=True)
            .execute()
        )
        sup_res = (
            client.table("suppliers")
            .select("*")
            .eq("business_id", str(business_id))
            .execute()
        )
        suppliers = sup_res.data or []
        items = [_to_inventory_out(row, suppliers) for row in (inv_res.data or [])]

        if search:
            q = search.strip().lower()
            items = [
                item
                for item in items
                if q in item.material_name.lower() or q in item.category.lower()
            ]
        if category:
            cat = category.strip().lower()
            items = [item for item in items if item.category.lower() == cat]
        if low_stock_only:
            items = [item for item in items if item.is_low_stock]
        return items
    except APIError as exc:
        raise AppException(
            message=f"Database error listing inventory: {exc.message}",
            status_code=status.HTTP_400_BAD_REQUEST,
            error_code="DATABASE_ERROR",
        ) from exc


def update_inventory_item(
    current_user: AuthenticatedUser,
    item_id: UUID,
    payload: InventoryUpdateRequest,
) -> InventoryItemOut:
    """Update an existing inventory item."""
    client = get_supabase_user_client(current_user.access_token)
    update_data = {
        k: (v.strip() if isinstance(v, str) else v)
        for k, v in payload.model_dump(exclude_none=True).items()
    }
    if not update_data:
        raise AppException(
            message="No fields provided to update.",
            status_code=status.HTTP_400_BAD_REQUEST,
            error_code="EMPTY_UPDATE",
        )

    try:
        res = (
            client.table("inventory_items")
            .update(update_data)
            .eq("id", str(item_id))
            .execute()
        )
        if not res.data:
            raise AppException(
                message="Inventory item not found or access denied.",
                status_code=status.HTTP_404_NOT_FOUND,
                error_code="INVENTORY_NOT_FOUND",
            )
        row = res.data[0]
        sup_res = (
            client.table("suppliers")
            .select("*")
            .eq("business_id", row["business_id"])
            .execute()
        )
        return _to_inventory_out(row, sup_res.data or [])
    except APIError as exc:
        raise AppException(
            message=f"Database error updating inventory item: {exc.message}",
            status_code=status.HTTP_400_BAD_REQUEST,
            error_code="DATABASE_ERROR",
        ) from exc


def delete_inventory_item(
    current_user: AuthenticatedUser,
    item_id: UUID,
) -> UUID:
    """Delete an inventory item and return its business_id."""
    client = get_supabase_user_client(current_user.access_token)
    try:
        res = (
            client.table("inventory_items")
            .delete()
            .eq("id", str(item_id))
            .execute()
        )
        if not res.data:
            raise AppException(
                message="Inventory item not found or access denied.",
                status_code=status.HTTP_404_NOT_FOUND,
                error_code="INVENTORY_NOT_FOUND",
            )
        return UUID(str(res.data[0]["business_id"]))
    except APIError as exc:
        raise AppException(
            message=f"Database error deleting inventory item: {exc.message}",
            status_code=status.HTTP_400_BAD_REQUEST,
            error_code="DATABASE_ERROR",
        ) from exc
