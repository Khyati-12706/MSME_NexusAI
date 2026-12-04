"""Tests for SupplyGuard (Phase 3) and MSME Connect (Phases 4-7)."""

from uuid import uuid4
from fastapi.testclient import TestClient

from app.main import app
from app.modules.msme_connect.matching.matcher import (
    compute_business_match_score,
    sanitize_public_business_profile,
)
from app.modules.supplyguard.procurement.recovery_service import (
    build_recovery_plan,
    rank_alternative_suppliers,
)
from app.modules.supplyguard.risk_engine.supplier_scoring import calculate_supplier_score

client = TestClient(app)


def test_supplier_reliability_scoring_formula():
    result = calculate_supplier_score(
        {
            "delivery_reliability": 90,
            "quality_score": 80,
            "price_stability": 70,
            "response_score": 100,
        }
    )
    # 0.35*90 + 0.30*80 + 0.20*70 + 0.15*100 = 31.5 + 24 + 14 + 15 = 84.5
    assert result["overall_score"] == 84.5
    assert result["risk_tier"] == "low_risk"
    assert "delivery_reliability" in result["components"]


def test_recovery_plan_includes_warning_and_approval_flag():
    sup_id = str(uuid4())
    suppliers = [
        {
            "id": sup_id,
            "supplier_name": "Tiruppur Cotton Mills",
            "location": "Tiruppur, Tamil Nadu",
            "materials": ["Cotton Yarn"],
            "specifications": "40s Combed",
            "price_per_unit": 240,
            "minimum_order_quantity": 100,
            "estimated_delivery_days": 3,
            "availability_status": "available",
            "is_simulated": True,
        }
    ]
    perf = {
        sup_id: {
            "delivery_reliability": 88,
            "quality_score": 90,
            "price_stability": 80,
            "response_score": 85,
        }
    }
    ranked = rank_alternative_suppliers("Cotton Yarn", suppliers, perf, "Tiruppur")
    assert len(ranked) == 1
    assert ranked[0]["supplier_name"] == "Tiruppur Cotton Mills"

    plan = build_recovery_plan(
        business_id=uuid4(),
        material_name="Cotton Yarn",
        inventory_row={
            "quantity_available": 100,
            "unit": "kg",
            "daily_consumption": 25,
            "reorder_level": 150,
        },
        suppliers=suppliers,
        perf_by_supplier=perf,
        supplier_issue="7-day delivery delay",
        preferred_location="Tiruppur",
    )
    assert plan["estimated_days_before_stockout"] == 4.0
    assert plan["approval_required"] is True
    assert "technical specification equivalence" in plan["technical_equivalence_warning"].lower()


def test_msme_connect_privacy_and_matching_score():
    biz_row = {
        "id": str(uuid4()),
        "business_name": "Kovai Spinners",
        "email": "secret@kovai.in",
        "phone": "9999999999",
        "industry": "Textiles",
        "category": "Manufacturing",
        "business_size": "Small",
        "location": "Tiruppur",
        "state": "Tamil Nadu",
        "district": "Tiruppur",
    }
    sanitized = sanitize_public_business_profile(biz_row, {"products": ["Cotton Yarn"]})
    assert sanitized is not None
    assert "email" not in sanitized
    assert "phone" not in sanitized

    private_sanitized = sanitize_public_business_profile(
        biz_row, None, {"visibility_setting": "private"}
    )
    assert private_sanitized is None

    score = compute_business_match_score(
        requester={"industry": "Textiles", "state": "Tamil Nadu", "district": "Tiruppur", "products": ["Garments"]},
        candidate=sanitized,
        query="cotton yarn supplier in Tiruppur",
    )
    assert 0 <= score["match_score"] <= 100
    assert "geographic_compatibility" in score["factors"]


def test_msme_connect_routes_require_auth():
    biz_id = str(uuid4())
    assert client.get(f"/api/msme/discover?business_id={biz_id}").status_code == 401
    assert client.get(f"/api/msme/collaboration?business_id={biz_id}").status_code == 401
    assert client.get(f"/api/msme/workspaces?business_id={biz_id}").status_code == 401
