"""Tests for TenderPilot and SchemeSense."""

from datetime import date, datetime, timedelta, timezone
from types import SimpleNamespace
from uuid import uuid4
from fastapi.testclient import TestClient

from app.api.deps import AuthenticatedUser, get_current_user
from app.integrations.llm.base import LLMProviderError
from app.main import app
from app.modules.schemesense import extraction as schemesense_extraction
from app.modules.schemesense import router as schemesense_router
from app.modules.schemesense.eligibility import assess_scheme_eligibility
from app.modules.schemesense.service import match_schemes_with_gemini
from app.modules.schemesense.application_assistance import (
    build_application_checklist,
    build_application_documents,
    build_deadline_entry,
    calculate_application_progress,
)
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


def test_schemesense_phase5_curated_import_discovery_and_details(monkeypatch):
    business = _sample_business()
    user = AuthenticatedUser(
        id=business.owner_id,
        email=business.email,
        full_name=business.owner_name,
        access_token="test-token",
    )
    rows: list[dict] = []

    class FakeSchemeQuery:
        def __init__(self):
            self.filters = []
            self.insert_row = None

        def select(self, *_args, **_kwargs):
            return self

        def eq(self, col, val):
            self.filters.append((col, "eq", val))
            return self

        def ilike(self, col, pat):
            self.filters.append((col, "ilike", pat.strip("%")))
            return self

        def order(self, *_args, **_kwargs):
            return self

        def limit(self, _n):
            return self

        def insert(self, row):
            self.insert_row = row
            return self

        def execute(self):
            if self.insert_row is not None:
                saved = {
                    "id": str(uuid4()),
                    "created_at": datetime.now(timezone.utc).isoformat(),
                    **self.insert_row,
                }
                rows.append(saved)
                return SimpleNamespace(data=[saved], count=1)

            matched = rows
            for col, op, val in self.filters:
                if op == "eq":
                    matched = [r for r in matched if r.get(col) == val]
                else:
                    matched = [r for r in matched if val.lower() in str(r.get(col) or "").lower()]
            return SimpleNamespace(data=matched, count=len(matched))

    fake_supabase = SimpleNamespace(table=lambda _name: FakeSchemeQuery())
    app.dependency_overrides[get_current_user] = lambda: user
    monkeypatch.setattr(schemesense_router, "get_business_profile", lambda *_args: business)
    monkeypatch.setattr(schemesense_router, "get_supabase_user_client", lambda _tok: fake_supabase)

    try:
        with TestClient(app) as test_client:
            first = test_client.post(f"/api/schemes/import-curated?business_id={business.id}")
            second = test_client.post(f"/api/schemes/import-curated?business_id={business.id}")
            assert first.status_code == 201
            assert first.json()["result"]["imported"] == 6
            assert all(s.get("official_source_url") and s.get("last_verified_at") for s in first.json()["result"]["schemes"])
            assert second.json()["result"]["imported"] == 0
            assert second.json()["result"]["skipped_existing"] == 6

            listed = test_client.get(
                f"/api/schemes?business_id={business.id}&search=ZED&business_size=Small&status=current"
            )
            assert listed.status_code == 200
            list_res = listed.json()["result"]
            assert list_res["total"] == 1
            scheme_id = list_res["schemes"][0]["id"]
            assert list_res["overview"]["current_count"] == 1

            detail = test_client.get(f"/api/schemes/{scheme_id}?business_id={business.id}")
            assert detail.status_code == 200
            assert detail.json()["result"]["scheme"]["scheme_code"] == "MSME-ZED"

            missing = test_client.get(f"/api/schemes/{uuid4()}?business_id={business.id}")
            assert missing.status_code == 404
    finally:
        app.dependency_overrides.clear()


def test_schemesense_phase6_mandatory_rules_override_score():
    medium_biz = _sample_business()
    medium_biz.business_size = "Medium"
    medium_biz.industry = "Manufacturing"
    medium_biz.category = "Manufacturing"

    scheme = {
        "scheme_name": "CGTMSE Credit Guarantee",
        "industry": "Manufacturing",
        "business_size_requirements": ["Micro", "Small"],
        "location_requirements": "All India",
        "required_registrations": ["Udyam Registration"],
        "document_checklist": ["Udyam Registration Certificate", "Business Project Report"],
        "eligibility_conditions": [
            {
                "criterion_type": "business_size",
                "label": "Enterprise Size",
                "condition": "Restricted to Micro and Small enterprises",
                "mandatory": True,
                "expected_values": ["Micro", "Small"],
            }
        ],
    }

    assessment = assess_scheme_eligibility(medium_biz, scheme, [])
    assert assessment.match_score >= 55  # Industry + category + location + registration overlap
    assert assessment.mandatory_passed is False
    assert assessment.eligibility_status == "appears_ineligible_based_on_stated_conditions"
    assert len(assessment.missing_documents) == 2
    udyam_doc = next(d for d in assessment.missing_documents if "Udyam" in d.document_name)
    assert udyam_doc.info_available is True
    assert udyam_doc.uploaded_in_vault is False


def test_schemesense_phase6_pdf_extraction_fallback_and_recommendations(monkeypatch):
    business = _sample_business()
    business.udyam_number = None  # Missing Udyam must be flagged as unknown / missing info
    user = AuthenticatedUser(
        id=business.owner_id,
        email=business.email,
        full_name=business.owner_name,
        access_token="test-token",
    )
    tables: dict[str, list[dict]] = {
        "government_schemes": [],
        "business_documents": [],
        "scheme_matches": [],
    }
    uploaded_files: dict[str, bytes] = {}

    class FakeTableQuery:
        def __init__(self, table_name: str):
            self.table_name = table_name
            self.filters = []
            self.insert_row = None
            self.update_row = None

        def select(self, *_args, **_kwargs):
            return self

        def eq(self, col, val):
            self.filters.append((col, "eq", val))
            return self

        def ilike(self, col, pat):
            self.filters.append((col, "ilike", pat.strip("%")))
            return self

        def order(self, *_args, **_kwargs):
            return self

        def limit(self, _n):
            return self

        def insert(self, row):
            self.insert_row = row
            return self

        def update(self, row):
            self.update_row = row
            return self

        def execute(self):
            rows = tables.setdefault(self.table_name, [])
            if self.insert_row is not None:
                saved = {
                    "id": self.insert_row.get("id", str(uuid4())),
                    "created_at": datetime.now(timezone.utc).isoformat(),
                    **self.insert_row,
                }
                rows.append(saved)
                return SimpleNamespace(data=[saved], count=1)

            matched = rows
            for col, op, val in self.filters:
                if op == "eq":
                    matched = [r for r in matched if r.get(col) == val]
                else:
                    matched = [r for r in matched if val.lower() in str(r.get(col) or "").lower()]
            if self.update_row is not None:
                for r in matched:
                    r.update(self.update_row)
            return SimpleNamespace(data=matched, count=len(matched))

    class FakeStorage:
        def from_(self, _bucket):
            return self

        def upload(self, path, contents, _opts):
            uploaded_files[path] = contents
            return {"path": path}

        def download(self, path):
            return uploaded_files[path]

        def remove(self, paths):
            for p in paths:
                uploaded_files.pop(p, None)

    class FailingGemini:
        is_configured = True

        def generate_pdf_json(self, *_args, **_kwargs):
            raise LLMProviderError("gemini", "Transient HTTP 503", status_code=503, retryable=True)

    fake_supabase = SimpleNamespace(table=lambda name: FakeTableQuery(name), storage=FakeStorage())
    app.dependency_overrides[get_current_user] = lambda: user
    monkeypatch.setattr(schemesense_router, "get_business_profile", lambda *_args: business)
    monkeypatch.setattr(schemesense_router, "get_supabase_user_client", lambda _tok: fake_supabase)
    monkeypatch.setattr(schemesense_extraction, "GeminiClient", FailingGemini)

    try:
        with TestClient(app) as test_client:
            pdf_bytes = (
                b"%PDF-1.7\n"
                b"Scheme Name: Technology Upgradation Grant Scheme\n"
                b"Scheme Code: MSME-TECH-2026\n"
                b"Ministry: Ministry of MSME\n"
                b"Category: Technology Upgrade\n"
                b"Industry: Manufacturing\n"
                b"Eligible for Micro and Small enterprises.\n"
                b"Udyam Registration is mandatory.\n"
                b"Benefit: Capital subsidy support for machinery modernization.\n"
                b"Required Documents:\n"
                b"- Udyam Registration Certificate\n"
                b"- Project Report\n"
            )
            up = test_client.post(
                "/api/schemes/upload",
                data={"business_id": str(business.id)},
                files={"file": ("scheme.pdf", pdf_bytes, "application/pdf")},
            )
            assert up.status_code == 201
            doc_id = up.json()["result"]["document_id"]

            ext = test_client.post(
                "/api/schemes/extract",
                json={"business_id": str(business.id), "document_id": doc_id},
            )
            assert ext.status_code == 200
            ext_res = ext.json()["result"]
            assert ext_res["extraction_status"] == "fallback"
            assert ext_res["extracted_scheme"]["scheme_name"] == "Technology Upgradation Grant Scheme"
            assert ext_res["eligibility_assessment"]["eligibility_status"] == "eligibility_gap_identified"
            assert len(ext_res["eligibility_assessment"]["missing_documents"]) >= 2

            saved = test_client.post(
                "/api/schemes/save-extracted",
                json={
                    "business_id": str(business.id),
                    "document_id": doc_id,
                    "extracted_scheme": ext_res["extracted_scheme"],
                },
            )
            assert saved.status_code == 201
            scheme_id = saved.json()["result"]["scheme"]["id"]

            elig = test_client.get(f"/api/schemes/{scheme_id}/eligibility?business_id={business.id}")
            assert elig.status_code == 200
            assert elig.json()["result"]["eligibility_assessment"]["match_score"] > 0

            recs = test_client.get(f"/api/schemes/recommendations?business_id={business.id}")
            assert recs.status_code == 200
            assert recs.json()["result"]["total"] == 1

            matches = test_client.get(f"/api/schemes/matches?business_id={business.id}")
            assert matches.status_code == 200
            assert matches.json()["result"]["total"] == 1
    finally:
        app.dependency_overrides.clear()


def test_schemesense_phase7_application_checklist_progress_and_deadlines():
    scheme = {
        "id": str(uuid4()),
        "scheme_name": "Machinery Upgradation Scheme",
        "application_procedure": "Apply through the official state MSME portal.",
        "application_deadline_date": (date.today() + timedelta(days=5)).isoformat(),
        "application_deadline": "Ongoing",
        "official_source_url": "https://example.gov.in/scheme",
    }
    assessment = {
        "mandatory_passed": True,
        "missing_documents": [
            {
                "document_name": "Udyam Registration Certificate",
                "info_available": True,
                "uploaded_in_vault": False,
                "matched_source": "Business profile",
                "what_business_must_provide": "Attach official certificate.",
            }
        ],
    }

    checklist = build_application_checklist(scheme, assessment)
    documents = build_application_documents(assessment)
    assert len(checklist) >= 5
    assert len(documents) == 1
    assert documents[0].availability_status == "available_in_profile"

    checklist[0].status = "Completed"
    checklist[1].status = "In Progress"
    progress = calculate_application_progress(checklist, documents)
    assert 0 < progress < 100

    deadline = build_deadline_entry(
        scheme,
        {"application_status": "preparing", "progress_percent": progress, "is_saved": True},
    )
    assert deadline["deadline_status"] == "critical"
    assert deadline["days_remaining"] == 5
