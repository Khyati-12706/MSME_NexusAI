"""SupplyGuard API router (Phase 2: Inventory, Suppliers, Shortage Alerts)."""

from typing import Optional
from uuid import UUID
from fastapi import APIRouter, Depends, Query, status

from app.api.deps import AuthenticatedUser, get_current_user
from app.database.supabase_client import get_supabase_user_client
from app.modules.supplyguard.inventory.service import (
    create_inventory_item,
    delete_inventory_item,
    list_inventory_items,
    update_inventory_item,
)
from app.modules.supplyguard.procurement.recovery_service import build_recovery_plan
from app.modules.supplyguard.risk_engine.shortage_detector import (
    detect_shortages_for_business,
)
from app.modules.supplyguard.risk_engine.supplier_scoring import calculate_supplier_score
from app.modules.supplyguard.schemas import (
    InventoryCreateRequest,
    InventoryUpdateRequest,
    RecoveryRecommendationRequest,
    SupplyGuardAnalyzeRequest,
    SupplyGuardEnvelope,
    SupplierCreateRequest,
    SupplierUpdateRequest,
)
from app.modules.supplyguard.suppliers.service import (
    create_supplier,
    list_suppliers,
    update_supplier,
)
from app.services.business_service import get_business_profile

router = APIRouter(prefix="/supplyguard", tags=["SupplyGuard"])


@router.get("/status")
def supplyguard_status() -> dict[str, object]:
    """Return SupplyGuard module readiness."""
    return {
        "success": True,
        "module": "supplyguard",
        "status": "phase_2_ready",
        "message": "SupplyGuard Phase 2 (Inventory, Suppliers, Shortage Detection) ready.",
    }


@router.post(
    "/inventory",
    response_model=SupplyGuardEnvelope,
    status_code=status.HTTP_201_CREATED,
)
def add_inventory_item(
    payload: InventoryCreateRequest,
    current_user: AuthenticatedUser = Depends(get_current_user),
) -> SupplyGuardEnvelope:
    """Create a new inventory item."""
    item = create_inventory_item(current_user, payload)
    return SupplyGuardEnvelope(
        business_id=payload.business_id,
        result={"item": item.model_dump()},
        message="Inventory item created successfully",
    )


@router.get("/inventory", response_model=SupplyGuardEnvelope)
def get_inventory(
    business_id: UUID = Query(...),
    search: Optional[str] = Query(default=None),
    category: Optional[str] = Query(default=None),
    low_stock_only: bool = Query(default=False),
    current_user: AuthenticatedUser = Depends(get_current_user),
) -> SupplyGuardEnvelope:
    """List inventory items with Days Remaining and shortage indicators."""
    items = list_inventory_items(
        current_user=current_user,
        business_id=business_id,
        search=search,
        category=category,
        low_stock_only=low_stock_only,
    )
    return SupplyGuardEnvelope(
        business_id=business_id,
        result={
            "items": [item.model_dump() for item in items],
            "total": len(items),
            "low_stock_count": sum(1 for item in items if item.is_low_stock),
        },
        message="Inventory retrieved successfully",
    )


@router.put("/inventory/{item_id}", response_model=SupplyGuardEnvelope)
def edit_inventory_item(
    item_id: UUID,
    payload: InventoryUpdateRequest,
    current_user: AuthenticatedUser = Depends(get_current_user),
) -> SupplyGuardEnvelope:
    """Update an inventory item."""
    item = update_inventory_item(current_user, item_id, payload)
    return SupplyGuardEnvelope(
        business_id=item.business_id,
        result={"item": item.model_dump()},
        message="Inventory item updated successfully",
    )


@router.delete("/inventory/{item_id}", response_model=SupplyGuardEnvelope)
def remove_inventory_item(
    item_id: UUID,
    current_user: AuthenticatedUser = Depends(get_current_user),
) -> SupplyGuardEnvelope:
    """Delete an inventory item."""
    business_id = delete_inventory_item(current_user, item_id)
    return SupplyGuardEnvelope(
        business_id=business_id,
        result={"deleted_item_id": str(item_id)},
        message="Inventory item deleted successfully",
    )


@router.get("/alerts", response_model=SupplyGuardEnvelope)
def get_shortage_alerts(
    business_id: UUID = Query(...),
    current_user: AuthenticatedUser = Depends(get_current_user),
) -> SupplyGuardEnvelope:
    """Run rule-based stock shortage detection for a business."""
    get_business_profile(current_user, business_id)
    client = get_supabase_user_client(current_user.access_token)
    inv_res = (
        client.table("inventory_items")
        .select("*")
        .eq("business_id", str(business_id))
        .execute()
    )
    sup_res = (
        client.table("suppliers")
        .select("*")
        .eq("business_id", str(business_id))
        .execute()
    )
    alerts = detect_shortages_for_business(
        inventory_rows=inv_res.data or [],
        supplier_rows=sup_res.data or [],
    )
    return SupplyGuardEnvelope(
        business_id=business_id,
        result={
            "alerts": [alert.model_dump() for alert in alerts],
            "total_alerts": len(alerts),
            "critical_count": sum(1 for a in alerts if a.urgency == "critical"),
        },
        message="Shortage detection completed successfully",
    )


@router.get("/suppliers", response_model=SupplyGuardEnvelope)
def get_suppliers(
    business_id: UUID = Query(...),
    material: Optional[str] = Query(default=None),
    location: Optional[str] = Query(default=None),
    max_delivery_days: Optional[int] = Query(default=None, ge=0),
    current_user: AuthenticatedUser = Depends(get_current_user),
) -> SupplyGuardEnvelope:
    """List suppliers with material, location, and delivery-time filters."""
    suppliers = list_suppliers(
        current_user=current_user,
        business_id=business_id,
        material=material,
        location=location,
        max_delivery_days=max_delivery_days,
    )
    return SupplyGuardEnvelope(
        business_id=business_id,
        result={
            "suppliers": [s.model_dump() for s in suppliers],
            "total": len(suppliers),
        },
        message="Suppliers retrieved successfully",
    )


@router.post(
    "/suppliers",
    response_model=SupplyGuardEnvelope,
    status_code=status.HTTP_201_CREATED,
)
def add_supplier(
    payload: SupplierCreateRequest,
    current_user: AuthenticatedUser = Depends(get_current_user),
) -> SupplyGuardEnvelope:
    """Add a supplier to the SupplyGuard directory."""
    supplier = create_supplier(current_user, payload)
    return SupplyGuardEnvelope(
        business_id=payload.business_id,
        result={"supplier": supplier.model_dump()},
        message="Supplier created successfully",
    )


@router.put("/suppliers/{supplier_id}", response_model=SupplyGuardEnvelope)
def edit_supplier(
    supplier_id: UUID,
    payload: SupplierUpdateRequest,
    current_user: AuthenticatedUser = Depends(get_current_user),
) -> SupplyGuardEnvelope:
    """Update supplier details."""
    supplier = update_supplier(current_user, supplier_id, payload)
    return SupplyGuardEnvelope(
        business_id=supplier.business_id,
        result={"supplier": supplier.model_dump()},
        message="Supplier updated successfully",
    )


@router.get("/risk", response_model=SupplyGuardEnvelope)
def get_supplier_risk_scores(
    business_id: UUID = Query(...),
    current_user: AuthenticatedUser = Depends(get_current_user),
) -> SupplyGuardEnvelope:
    """Compute transparent supplier reliability scores for a business."""
    get_business_profile(current_user, business_id)
    client = get_supabase_user_client(current_user.access_token)
    sup_res = (
        client.table("suppliers")
        .select("*")
        .eq("business_id", str(business_id))
        .execute()
    )
    suppliers = sup_res.data or []
    supplier_ids = [s["id"] for s in suppliers]
    perf_rows = (
        client.table("supplier_performance")
        .select("*")
        .in_("supplier_id", supplier_ids)
        .execute()
        .data
        if supplier_ids
        else []
    ) or []
    perf_map = {str(p["supplier_id"]): p for p in perf_rows}

    scored = []
    for sup in suppliers:
        perf = perf_map.get(str(sup["id"]))
        score_data = (
            calculate_supplier_score(perf)
            if perf
            else {
                "overall_score": None,
                "risk_tier": "unverified",
                "components": None,
            }
        )
        scored.append(
            {
                "supplier_id": sup["id"],
                "supplier_name": sup["supplier_name"],
                "location": sup["location"],
                "is_simulated": bool(sup.get("is_simulated", False)),
                **score_data,
            }
        )

    return SupplyGuardEnvelope(
        business_id=business_id,
        result={"suppliers": scored, "total": len(scored)},
        message="Supplier risk scores computed successfully",
    )


@router.post("/recommendations", response_model=SupplyGuardEnvelope)
def generate_recovery_recommendation(
    payload: RecoveryRecommendationRequest,
    current_user: AuthenticatedUser = Depends(get_current_user),
) -> SupplyGuardEnvelope:
    """Generate a procurement recovery plan with alternative suppliers."""
    get_business_profile(current_user, payload.business_id)
    client = get_supabase_user_client(current_user.access_token)
    inv_rows = (
        client.table("inventory_items")
        .select("*")
        .eq("business_id", str(payload.business_id))
        .execute()
        .data
        or []
    )
    matching_inv = next(
        (
            r
            for r in inv_rows
            if payload.material_name.lower() in str(r.get("material_name", "")).lower()
        ),
        None,
    )
    sup_rows = (
        client.table("suppliers")
        .select("*")
        .eq("business_id", str(payload.business_id))
        .execute()
        .data
        or []
    )
    supplier_ids = [s["id"] for s in sup_rows]
    perf_rows = (
        client.table("supplier_performance")
        .select("*")
        .in_("supplier_id", supplier_ids)
        .execute()
        .data
        if supplier_ids
        else []
    ) or []
    perf_map = {str(p["supplier_id"]): p for p in perf_rows}

    plan = build_recovery_plan(
        business_id=payload.business_id,
        material_name=payload.material_name,
        inventory_row=matching_inv,
        suppliers=sup_rows,
        perf_by_supplier=perf_map,
        supplier_issue=payload.supplier_issue,
        preferred_location=payload.preferred_location,
    )
    return SupplyGuardEnvelope(
        business_id=payload.business_id,
        result=plan,
        message="Procurement recovery recommendation generated successfully",
    )


@router.post("/analyze", response_model=SupplyGuardEnvelope)
def analyze_supplyguard(
    payload: SupplyGuardAnalyzeRequest,
    current_user: AuthenticatedUser = Depends(get_current_user),
) -> SupplyGuardEnvelope:
    """Shared contract endpoint for SupplyGuard analysis and recovery."""
    material = payload.raw_material or payload.query
    issue = (
        f"Reported {payload.reported_delay_days}-day delay from {payload.supplier_name}"
        if payload.reported_delay_days and payload.supplier_name
        else payload.query
    )
    rec_req = RecoveryRecommendationRequest(
        business_id=payload.business_id,
        material_name=material,
        supplier_issue=issue,
    )
    return generate_recovery_recommendation(rec_req, current_user)
