"""Transparent supplier reliability scoring system (0-100 scale)."""

from typing import Any


def calculate_supplier_score(perf: dict[str, Any]) -> dict[str, Any]:
    """Compute Supplier Score = 0.35*Delivery + 0.30*Quality + 0.20*Price + 0.15*Response."""
    delivery = max(0.0, min(100.0, float(perf.get("delivery_reliability", 0))))
    quality = max(0.0, min(100.0, float(perf.get("quality_score", 0))))
    price = max(0.0, min(100.0, float(perf.get("price_stability", 0))))
    response = max(0.0, min(100.0, float(perf.get("response_score", 0))))

    overall = round(
        0.35 * delivery + 0.30 * quality + 0.20 * price + 0.15 * response,
        2,
    )

    if overall >= 80:
        tier = "low_risk"
    elif overall >= 60:
        tier = "moderate_risk"
    else:
        tier = "high_risk"

    return {
        "overall_score": overall,
        "risk_tier": tier,
        "components": {
            "delivery_reliability": {"score": delivery, "weight": 0.35},
            "quality_score": {"score": quality, "weight": 0.30},
            "price_stability": {"score": price, "weight": 0.20},
            "response_score": {"score": response, "weight": 0.15},
        },
    }
