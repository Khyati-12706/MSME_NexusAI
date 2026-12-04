"""Tests for TenderPilot and SchemeSense."""

from uuid import uuid4
from fastapi.testclient import TestClient

from app.main import app
from app.modules.schemesense.service import match_schemes_with_gemini
from app.modules.tenderpilot.service import analyze_tender_with_gemini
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
        capabilities=BusinessCapabilitiesOut(products=["CNC Shafts"]),
    )


def test_tenderpilot_and_schemesense_require_auth():
    biz_id = str(uuid4())
    assert client.get(f"/api/tenders?business_id={biz_id}").status_code == 401
    assert client.get(f"/api/schemes?business_id={biz_id}").status_code == 401


def test_tenderpilot_and_schemesense_structured_output():
    biz = _sample_business()
    tender_res = analyze_tender_with_gemini(
        business=biz,
        query="Evaluate CNC shaft tender",
        tender_reference="GEM/2026/B/999",
    )
    assert "tender_summary" in tender_res
    assert "eligibility_assessment" in tender_res
    assert "required_documents" in tender_res

    scheme_res = match_schemes_with_gemini(
        business=biz,
        query="Machinery upgrade schemes",
    )
    assert "matched_schemes" in scheme_res
    assert len(scheme_res["matched_schemes"]) >= 1
