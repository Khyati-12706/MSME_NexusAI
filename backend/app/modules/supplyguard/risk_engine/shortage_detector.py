"""Deterministic rule-based stock shortage detection engine."""

from typing import Any, Optional
from uuid import UUID

from app.modules.supplyguard.schemas import ShortageAlertOut, UrgencyLevel


def calculate_days_remaining(
    quantity_available: float,
    daily_consumption: float,
) -> Optional[float]:
    """Calculate Days Remaining = Available Quantity / Average Daily Consumption.

    Returns None when daily_consumption <= 0 so zero consumption is handled safely.
    """
    if daily_consumption <= 0:
        return None
    return round(quantity_available / daily_consumption, 2)


def evaluate_item_shortage(
    item: dict[str, Any],
    suppliers: list[dict[str, Any]],
) -> tuple[Optional[float], UrgencyLevel, bool, list[str]]:
    """Evaluate a single inventory item against shortage rules.

    Returns (days_remaining, urgency, is_low_stock, reasons).
    """
    qty = float(item.get("quantity_available", 0))
    min_stock = float(item.get("minimum_stock", 0))
    daily = float(item.get("daily_consumption", 0))
    reorder_level = float(item.get("reorder_level", 0))
    material_name = str(item.get("material_name", "")).strip().lower()

    days_remaining = calculate_days_remaining(qty, daily)
    reasons: list[str] = []

    matching_suppliers = [
        sup
        for sup in suppliers
        if any(material_name in str(m).lower() for m in (sup.get("materials") or []))
        and str(sup.get("availability_status", "")).lower() != "unavailable"
    ]
    has_active_supplier = len(matching_suppliers) > 0
    fastest_delivery = (
        min(int(sup.get("estimated_delivery_days", 7)) for sup in matching_suppliers)
        if matching_suppliers
        else None
    )

    is_low_stock = qty <= min_stock or (reorder_level > 0 and qty <= reorder_level)

    if qty <= 0:
        reasons.append("Stock is completely depleted (0 units available).")
    elif qty < min_stock:
        reasons.append(
            f"Available stock ({qty}) is below minimum threshold ({min_stock})."
        )
    elif reorder_level > 0 and qty <= reorder_level:
        reasons.append(
            f"Available stock ({qty}) has reached reorder level ({reorder_level})."
        )

    if days_remaining is not None and fastest_delivery is not None:
        if days_remaining < fastest_delivery:
            reasons.append(
                f"Estimated {days_remaining} days remaining is less than fastest supplier delivery ({fastest_delivery} days)."
            )

    if not has_active_supplier:
        reasons.append("No active supplier configured for this material.")

    if reorder_level > 0 and reorder_level < min_stock:
        reasons.append(
            f"Configured reorder level ({reorder_level}) is below minimum stock ({min_stock})."
        )

    # Urgency classification
    if qty <= 0 or (days_remaining is not None and days_remaining <= 2):
        urgency: UrgencyLevel = "critical"
    elif (
        qty < min_stock
        or (days_remaining is not None and days_remaining <= 5)
        or (
            days_remaining is not None
            and fastest_delivery is not None
            and days_remaining < fastest_delivery
        )
    ):
        urgency = "high"
    elif is_low_stock or not has_active_supplier:
        urgency = "medium"
    else:
        urgency = "low"

    return days_remaining, urgency, is_low_stock, reasons


def detect_shortages_for_business(
    inventory_rows: list[dict[str, Any]],
    supplier_rows: list[dict[str, Any]],
) -> list[ShortageAlertOut]:
    """Run rule-based shortage detection across all inventory items."""
    alerts: list[ShortageAlertOut] = []
    for row in inventory_rows:
        days_rem, urgency, _is_low, reasons = evaluate_item_shortage(
            row, supplier_rows
        )
        if not reasons:
            continue

        material_lower = str(row.get("material_name", "")).strip().lower()
        has_active_supplier = any(
            material_lower in str(m).lower()
            and str(sup.get("availability_status", "")).lower() != "unavailable"
            for sup in supplier_rows
            for m in (sup.get("materials") or [])
        )
        alerts.append(
            ShortageAlertOut(
                inventory_item_id=UUID(str(row["id"])),
                material_name=row["material_name"],
                urgency=urgency,
                reasons=reasons,
                quantity_available=float(row["quantity_available"]),
                unit=row["unit"],
                days_remaining=days_rem,
                has_active_supplier=has_active_supplier,
            )
        )

    severity_order = {"critical": 0, "high": 1, "medium": 2, "low": 3}
    alerts.sort(key=lambda a: severity_order[a.urgency])
    return alerts
