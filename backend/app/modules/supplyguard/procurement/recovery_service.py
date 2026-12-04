"""Alternative supplier discovery and procurement recovery recommendations."""

from typing import Any, Optional
from uuid import UUID

from app.modules.supplyguard.groq_service import generate_structured_explanation
from app.modules.supplyguard.risk_engine.shortage_detector import (
    calculate_days_remaining,
)
from app.modules.supplyguard.risk_engine.supplier_scoring import (
    calculate_supplier_score,
)


def rank_alternative_suppliers(
    material_name: str,
    suppliers: list[dict[str, Any]],
    perf_by_supplier: dict[str, dict[str, Any]],
    preferred_location: Optional[str] = None,
) -> list[dict[str, Any]]:
    """Filter and rank compatible suppliers (never by lowest price alone)."""
    mat_lower = material_name.strip().lower()
    ranked: list[dict[str, Any]] = []

    for sup in suppliers:
        materials = [str(m).lower() for m in (sup.get("materials") or [])]
        if not any(mat_lower in m or m in mat_lower for m in materials):
            continue
        if str(sup.get("availability_status", "")).lower() == "unavailable":
            continue

        sup_id = str(sup["id"])
        perf = perf_by_supplier.get(sup_id)
        reliability = (
            calculate_supplier_score(perf)["overall_score"] if perf else 50.0
        )
        delivery_days = int(sup.get("estimated_delivery_days", 7))
        delivery_score = max(0.0, 100.0 - delivery_days * 4.0)
        location_bonus = (
            15.0
            if preferred_location
            and preferred_location.lower() in str(sup.get("location", "")).lower()
            else 0.0
        )

        # Balanced composite: reliability + delivery speed + location proximity
        composite = round(0.55 * reliability + 0.35 * delivery_score + location_bonus, 2)
        ranked.append(
            {
                "supplier_id": sup_id,
                "supplier_name": sup["supplier_name"],
                "location": sup["location"],
                "specifications": sup.get("specifications", ""),
                "price_per_unit": float(sup.get("price_per_unit", 0)),
                "minimum_order_quantity": float(sup.get("minimum_order_quantity", 1)),
                "estimated_delivery_days": delivery_days,
                "reliability_score": reliability,
                "composite_rank_score": composite,
                "is_simulated": bool(sup.get("is_simulated", False)),
            }
        )

    ranked.sort(key=lambda item: item["composite_rank_score"], reverse=True)
    return ranked


def build_recovery_plan(
    business_id: UUID,
    material_name: str,
    inventory_row: Optional[dict[str, Any]],
    suppliers: list[dict[str, Any]],
    perf_by_supplier: dict[str, dict[str, Any]],
    supplier_issue: str = "Potential delivery delay or low stock threshold breach",
    preferred_location: Optional[str] = None,
) -> dict[str, Any]:
    """Generate a procurement recovery plan with deterministic math + Groq explanation."""
    qty = float(inventory_row.get("quantity_available", 0)) if inventory_row else 0.0
    unit = str(inventory_row.get("unit", "units")) if inventory_row else "units"
    daily = float(inventory_row.get("daily_consumption", 0)) if inventory_row else 0.0
    reorder_qty = (
        float(inventory_row.get("reorder_level", 0)) if inventory_row else 100.0
    )
    if reorder_qty <= 0:
        reorder_qty = max(daily * 14, 100.0)

    days_rem = calculate_days_remaining(qty, daily)
    alternatives = rank_alternative_suppliers(
        material_name=material_name,
        suppliers=suppliers,
        perf_by_supplier=perf_by_supplier,
        preferred_location=preferred_location,
    )

    top_alt = alternatives[0] if alternatives else None
    est_cost = (
        round(
            max(reorder_qty, top_alt["minimum_order_quantity"])
            * top_alt["price_per_unit"],
            2,
        )
        if top_alt
        else None
    )
    expected_delivery = (
        f"{top_alt['estimated_delivery_days']} days" if top_alt else "No active supplier"
    )

    fallback_ai = {
        "summary": (
            f"{material_name} has {qty} {unit} remaining"
            + (f" (~{days_rem} days)." if days_rem is not None else ".")
        ),
        "recommended_next_action": (
            f"Request quotation from {top_alt['supplier_name']} ({top_alt['location']}) "
            f"and verify technical specifications before issuing a purchase order."
            if top_alt
            else "Add an active supplier for this material or source via MSME Connect."
        ),
    }

    ai_explanation, ai_source = generate_structured_explanation(
        system_prompt=(
            "You are SupplyGuard AI. Explain the supply risk and recommend a procurement "
            "recovery action using ONLY the provided numbers and supplier records. "
            'Return JSON: {"summary": "...", "recommended_next_action": "..."}.'
        ),
        user_prompt=(
            f"Material: {material_name} | Remaining: {qty} {unit} | "
            f"Days remaining: {days_rem} | Issue: {supplier_issue} | "
            f"Top alternative: {top_alt['supplier_name'] if top_alt else 'None'}"
        ),
        required_keys=["summary", "recommended_next_action"],
        fallback_payload=fallback_ai,
    )

    return {
        "business_id": str(business_id),
        "problem_detected": supplier_issue,
        "affected_material": material_name,
        "remaining_inventory": f"{qty} {unit}",
        "estimated_days_before_stockout": days_rem,
        "current_supplier_issue": supplier_issue,
        "alternative_suppliers": alternatives[:5],
        "estimated_procurement_cost": est_cost,
        "expected_delivery": expected_delivery,
        "recommended_next_action": ai_explanation["recommended_next_action"],
        "ai_summary": ai_explanation["summary"],
        "ai_source": ai_source,
        "approval_required": True,
        "technical_equivalence_warning": (
            "An engineer or authorized procurement officer must approve technical "
            "specification equivalence before placing any purchase order."
        ),
    }
