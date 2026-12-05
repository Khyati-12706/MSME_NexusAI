"""Tests for Member 3: TenderPilot & SchemeSense full deterministic engines."""

from uuid import uuid4
from fastapi.testclient import TestClient

from app.main import app
from app.modules.schemesense.eligibility_engine import (
    CURATED_SCHEMES,
    evaluate_scheme_eligibility,
)
from app.modules.tenderpilot.eligibility_engine import (
    CURATED_TENDERS,
    evaluate_tender_eligibility,
)
from app.schemas.business import BusinessCapabilitiesOut, BusinessProfileData

client = TestClient(app)


def _sample_business() -> BusinessProfileData:
    return BusinessProfileData(
        id=uuid4(),
        owner_id=uuid4(),
        business_name="Precision Gears India",
        owner_name="Anil",
        email="anil@gears.in",
        phone="9876543210",
        registration_type="Private Limited",
        udyam_number="UDYAM-MH-01-0099887",
        industry="Auto Components",
        category="Manufacturing",
        business_size="Small",
        location="Pune",
        state="Maharashtra",
        district="Pune",
        capabilities=BusinessCapabilitiesOut(
            products=["CNC Turned Shafts"],
            machinery=["5-Axis CNC"],
            production_capacity="10000 units/month",
        ),
    )


def test_tenderpilot_deterministic_eligibility_and_gap_report():
    biz = _sample_business()
    result = evaluate_tender_eligibility(biz, CURATED_TENDERS[0])
    assert 0 <= result["match_score"] <= 100
    assert result["eligibility_status"] in (
        "Potentially eligible",
        "Potentially eligible — verification required",
        "Eligibility gap identified",
    )
    assert len(result["gap_report"]) == 3
    assert any(row["requirement"] == "Turnover" and row["status"] == "Unknown" for row in result["gap_report"])


def test_schemesense_deterministic_eligibility_and_missing_docs():
    biz = _sample_business()
    result = evaluate_scheme_eligibility(biz, CURATED_SCHEMES[0])
    assert 0 <= result["match_score"] <= 100
    assert result["eligibility_status"] == "Potentially eligible"
    assert len(result["missing_documents"]) >= 1
    assert "advisory only" in result["disclaimer"].lower()


def test_tenderpilot_upload_requires_auth():
    res = client.post("/api/tenders/upload")
    assert res.status_code in (401, 422)
