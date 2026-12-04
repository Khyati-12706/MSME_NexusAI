"""Tests for SupplyGuard Phase 2 (Inventory, Suppliers, Shortage Detection)."""

from uuid import uuid4
from fastapi.testclient import TestClient

from app.main import app
from app.modules.supplyguard.risk_engine.shortage_detector import (
    calculate_days_remaining,
    detect_shortages_for_business,
    evaluate_item_shortage,
)

client = TestClient(app)


def test_days_remaining_handles_zero_and_positive():
    assert calculate_days_remaining(100, 25) == 4.0
    assert calculate_days_remaining(100, 0) is None
    assert calculate_days_remaining(0, 10) == 0.0


def test_shortage_detection_urgency_and_rules():
    inv = [
        {
            "id": str(uuid4()),
            "material_name": "Cotton Yarn",
            "quantity_available": 40,
            "unit": "kg",
            "minimum_stock": 100,
            "daily_consumption": 25,
            "reorder_level": 120,
        },
        {
            "id": str(uuid4()),
            "material_name": "Packaging Boxes",
            "quantity_available": 500,
            "unit": "units",
            "minimum_stock": 100,
            "daily_consumption": 10,
            "reorder_level": 150,
        },
    ]
    suppliers = [
        {
            "supplier_name": "Tiruppur Yarns",
            "materials": ["Cotton Yarn"],
            "estimated_delivery_days": 5,
            "availability_status": "available",
        },
        {
            "supplier_name": "BoxCo",
            "materials": ["Packaging Boxes"],
            "estimated_delivery_days": 3,
            "availability_status": "available",
        },
    ]

    alerts = detect_shortages_for_business(inv, suppliers)
    assert len(alerts) == 1
    assert alerts[0].material_name == "Cotton Yarn"
    assert alerts[0].urgency == "critical"
    assert alerts[0].days_remaining == 1.6
    assert any("below minimum threshold" in r for r in alerts[0].reasons)

    days, urgency, is_low, reasons = evaluate_item_shortage(inv[1], suppliers)
    assert days == 50.0
    assert urgency == "low"
    assert is_low is False
    assert reasons == []


def test_supplyguard_routes_require_auth():
    biz_id = str(uuid4())
    assert client.get(f"/api/supplyguard/inventory?business_id={biz_id}").status_code == 401
    assert client.get(f"/api/supplyguard/alerts?business_id={biz_id}").status_code == 401
    assert client.get(f"/api/supplyguard/suppliers?business_id={biz_id}").status_code == 401
