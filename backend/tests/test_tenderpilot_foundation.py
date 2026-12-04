"""Phase 2 discovery, demo import, and secure PDF-upload tests."""

from datetime import datetime, timezone
import base64
from types import SimpleNamespace
from uuid import uuid4

import httpx
import pytest
from fastapi.testclient import TestClient

from app.api.deps import AuthenticatedUser, get_current_user
from app.integrations.llm.base import LLMProviderError
from app.integrations.llm.gemini_client import GeminiClient
from app.main import app
from app.modules.tenderpilot import router as tenderpilot_router
from app.modules.tenderpilot import extraction as tenderpilot_extraction
from app.modules.tenderpilot.eligibility import assess_tender_eligibility
from app.modules.tenderpilot.schemas import ExtractedTender, SourcedText, TenderCriterion
from app.schemas.business import BusinessCapabilitiesOut, BusinessProfileData


class FakeQuery:
    def __init__(self, client, table):
        self.client = client
        self.table_name = table
        self.filters = []
        self.insert_row = None
        self.update_row = None
        self.start = 0
        self.end = None

    def select(self, *_args, **_kwargs):
        return self

    def eq(self, column, value):
        self.filters.append((column, "eq", value))
        return self

    def ilike(self, column, pattern):
        self.filters.append((column, "ilike", pattern.strip("%")))
        return self

    def order(self, *_args, **_kwargs):
        return self

    def range(self, start, end):
        self.start, self.end = start, end
        return self

    def limit(self, _limit):
        return self

    def insert(self, row):
        self.insert_row = row
        return self

    def update(self, row):
        self.update_row = row
        return self

    def execute(self):
        rows = self.client.rows.setdefault(self.table_name, [])
        if self.insert_row is not None:
            saved = {
                "id": self.insert_row.get("id", str(uuid4())),
                "created_at": datetime.now(timezone.utc).isoformat(),
                **self.insert_row,
            }
            rows.append(saved)
            return SimpleNamespace(data=[saved], count=1)

        matched = rows
        for column, operator, value in self.filters:
            if operator == "eq":
                matched = [row for row in matched if row.get(column) == value]
            else:
                matched = [
                    row for row in matched
                    if value.lower() in str(row.get(column) or "").lower()
                ]
        if self.update_row is not None:
            for row in matched:
                row.update(self.update_row)
        total = len(matched)
        if self.end is not None:
            matched = matched[self.start : self.end + 1]
        return SimpleNamespace(data=matched, count=total)


class FakeStorage:
    def __init__(self):
        self.uploaded = {}
        self.removed = []

    def from_(self, _bucket):
        return self

    def upload(self, path, contents, _options):
        self.uploaded[path] = contents
        return {"path": path}

    def remove(self, paths):
        self.removed.extend(paths)

    def download(self, path):
        return self.uploaded[path]


class FakeSupabaseClient:
    def __init__(self):
        self.rows = {"tenders": [], "business_documents": []}
        self.storage = FakeStorage()

    def table(self, name):
        return FakeQuery(self, name)


@pytest.fixture

def tender_client(monkeypatch):
    business = BusinessProfileData(
        id=uuid4(),
        owner_id=uuid4(),
        business_name="Test Manufacturing",
        owner_name="Test User",
        email="test@example.com",
        phone="9876543210",
        registration_type="Private Limited",
        udyam_number=None,
        industry="Engineering",
        category="Manufacturing",
        business_size="Micro",
        location="Pune",
        state="Maharashtra",
        district="Pune",
        capabilities=BusinessCapabilitiesOut(products=["Fabricated components"]),
    )
    user = AuthenticatedUser(
        id=business.owner_id,
        email=business.email,
        full_name=business.owner_name,
        access_token="test-token",
    )
    supabase = FakeSupabaseClient()
    app.dependency_overrides[get_current_user] = lambda: user
    monkeypatch.setattr(tenderpilot_router, "get_business_profile", lambda *_args: business)
    monkeypatch.setattr(tenderpilot_router, "get_supabase_user_client", lambda _token: supabase)
    with TestClient(app) as test_client:
        yield test_client, business, supabase
    app.dependency_overrides.clear()


def test_demo_import_is_labelled_and_idempotent(tender_client):
    client, business, _supabase = tender_client
    url = f"/api/tenders/import-demo?business_id={business.id}"

    first = client.post(url)
    second = client.post(url)

    assert first.status_code == 201
    assert first.json()["result"]["imported"] == 3
    assert "not live government tenders" in first.json()["result"]["dataset_label"]
    assert all(row["is_simulated"] for row in first.json()["result"]["tenders"])
    assert second.json()["result"]["imported"] == 0
    assert second.json()["result"]["skipped_existing"] == 3


def test_list_tenders_applies_search_and_filter(tender_client):
    client, business, _supabase = tender_client
    client.post(f"/api/tenders/import-demo?business_id={business.id}")

    response = client.get(
        f"/api/tenders?business_id={business.id}&search=textiles&industry=Textiles"
    )

    assert response.status_code == 200
    result = response.json()["result"]
    assert result["total"] == 1
    assert result["tenders"][0]["tender_reference"] == "DEMO-TP-001"


def test_pdf_upload_uses_private_shared_storage_and_metadata(tender_client):
    client, business, supabase = tender_client
    response = client.post(
        "/api/tenders/upload",
        data={"business_id": str(business.id)},
        files={"file": ("notice.pdf", b"%PDF-1.7\nsynthetic test document", "application/pdf")},
    )

    assert response.status_code == 201
    result = response.json()["result"]
    assert result["storage_bucket"] == "msme-documents"
    assert result["extraction_status"] == "not_started"
    assert len(supabase.storage.uploaded) == 1
    storage_path = next(iter(supabase.storage.uploaded))
    assert storage_path.startswith(f"{business.id}/tenderpilot/")
    metadata = supabase.rows["business_documents"][0]
    assert metadata["module_name"] == "tenderpilot"
    assert metadata["tender_id"] is None


def test_pdf_upload_rejects_non_pdf(tender_client):
    client, business, supabase = tender_client
    response = client.post(
        "/api/tenders/upload",
        data={"business_id": str(business.id)},
        files={"file": ("notice.pdf", b"not a pdf", "application/pdf")},
    )

    assert response.status_code == 400
    assert response.json()["error_code"] == "INVALID_PDF"
    assert supabase.storage.uploaded == {}


def test_pdf_extraction_persists_validated_data_and_returns_gap_report(
    tender_client, monkeypatch
):
    client, business, supabase = tender_client
    uploaded = client.post(
        "/api/tenders/upload",
        data={"business_id": str(business.id)},
        files={"file": ("notice.pdf", b"%PDF-1.7\nsynthetic test document", "application/pdf")},
    )
    document_id = uploaded.json()["result"]["document_id"]
    extracted = ExtractedTender(
        tender_title="Supply of textile fabric",
        industry="Textiles",
        minimum_turnover=SourcedText(value="INR 50 lakh", source_page=3),
        requirements=[
            TenderCriterion(
                requirement_type="turnover",
                label="Minimum annual turnover",
                condition="Minimum INR 50 lakh",
                mandatory=True,
                source_page=3,
                source_quote="Minimum annual turnover of INR 50 lakh",
            )
        ],
        extraction_confidence=0.92,
    )
    monkeypatch.setattr(
        tenderpilot_router,
        "extract_tender_pdf",
        lambda _pdf: (extracted, {"provider": "gemini", "model": "test-model", "latency_ms": 1}),
    )

    response = client.post(
        "/api/tenders/extract",
        json={"business_id": str(business.id), "document_id": document_id},
    )

    assert response.status_code == 200
    result = response.json()["result"]
    assert result["extracted_tender"]["minimum_turnover"]["source_page"] == 3
    assert result["eligibility_assessment"]["eligibility_status"] == "eligibility_gap_identified"
    assert result["eligibility_assessment"]["criteria"][0]["status"] == "unknown"
    metadata = supabase.rows["business_documents"][0]
    assert metadata["extraction_status"] == "completed"
    assert metadata["extracted_data"]["tender_title"] == "Supply of textile fabric"


def test_pdf_extraction_cannot_read_another_business_document(tender_client):
    client, business, supabase = tender_client
    other_business_id = uuid4()
    other_document_id = uuid4()
    supabase.rows["business_documents"].append(
        {
            "id": str(other_document_id),
            "business_id": str(other_business_id),
            "module_name": "tenderpilot",
            "document_type": "tender_pdf",
            "storage_bucket": "msme-documents",
            "storage_path": f"{other_business_id}/tenderpilot/{other_document_id}.pdf",
        }
    )

    response = client.post(
        "/api/tenders/extract",
        json={"business_id": str(business.id), "document_id": str(other_document_id)},
    )

    assert response.status_code == 404
    assert supabase.storage.uploaded == {}


def test_mandatory_turnover_unknown_does_not_count_as_eligible():
    business = BusinessProfileData(
        id=uuid4(),
        owner_id=uuid4(),
        business_name="Test Manufacturing",
        owner_name="Test User",
        email="test@example.com",
        phone="9876543210",
        registration_type="Private Limited",
        industry="Engineering",
        category="Manufacturing",
        business_size="Micro",
        location="Pune",
        state="Maharashtra",
        district="Pune",
        capabilities=BusinessCapabilitiesOut(products=["Fabricated components"]),
    )
    tender = ExtractedTender(
        requirements=[
            TenderCriterion(
                requirement_type="turnover",
                label="Minimum turnover",
                condition="Minimum INR 50 lakh",
                mandatory=True,
            )
        ]
    )

    assessment = assess_tender_eligibility(business, tender)

    assert assessment.eligibility_status == "eligibility_gap_identified"
    assert assessment.criteria[0].status == "unknown"
    assert assessment.criteria[0].business_value is None
    assert assessment.match_score < 100


def test_gemini_pdf_request_uses_inline_pdf_and_json_mode(monkeypatch):
    client = GeminiClient(api_key="test-key", model="test-model")
    captured = {}

    def fake_post(_url, headers, json_body):
        assert headers["Content-Type"] == "application/json"
        captured.update(json_body)
        return {
            "candidates": [{"content": {"parts": [{"text": '{"tender_title":"Test"}'}]}}],
            "usageMetadata": {"promptTokenCount": 3},
        }

    monkeypatch.setattr(client, "_post_with_retry", fake_post)

    result = client.generate_pdf_json(b"%PDF-test", "extract", "system")

    assert result.structured_data == {"tender_title": "Test"}
    assert captured["generationConfig"]["responseMimeType"] == "application/json"
    inline_data = captured["contents"][0]["parts"][1]["inlineData"]
    assert inline_data["mimeType"] == "application/pdf"
    assert base64.b64decode(inline_data["data"]) == b"%PDF-test"


def test_text_extraction_validates_nested_fields(monkeypatch):
    class FakeGemini:
        is_configured = True

        def generate(self, _request):
            return SimpleNamespace(
                structured_data={
                    "tender_title": "Tender A",
                    "minimum_turnover": {"value": "INR 50 lakh", "source_page": 2},
                    "requirements": [{"requirement_type": "unsupported", "label": "Turnover", "condition": "INR 50 lakh", "mandatory": True}],
                },
                provider="gemini",
                model="test-model",
                latency_ms=3,
                usage={},
            )

    monkeypatch.setattr(tenderpilot_extraction, "GeminiClient", FakeGemini)

    with pytest.raises(tenderpilot_extraction.TenderDocumentExtractionError):
        tenderpilot_extraction.extract_tender_text("A" * 80)


def test_llm_client_rejects_non_json_success_response(monkeypatch):
    from app.integrations.llm.groq_client import GroqClient

    class FakeResponse:
        status_code = 200
        text = "not-json"

        def json(self):
            raise ValueError("bad JSON")

    class FakeHttpClient:
        def __init__(self, **_kwargs):
            pass

        def __enter__(self):
            return self

        def __exit__(self, *_args):
            return False

        def post(self, *_args, **_kwargs):
            return FakeResponse()

    monkeypatch.setattr(httpx, "Client", FakeHttpClient)
    llm_client = GroqClient(api_key="test-key", model="test-model")
    llm_client.max_retries = 0

    with pytest.raises(LLMProviderError, match="non-JSON success response"):
        llm_client._post_with_retry("https://example.invalid", {}, {})
