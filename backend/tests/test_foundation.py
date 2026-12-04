"""Automated tests for MSME Nexus AI core platform foundation."""

from types import SimpleNamespace
from unittest.mock import patch
from uuid import uuid4

from fastapi.testclient import TestClient
import pytest

from app.agents.orchestrator import CentralOrchestrator, classify_query_with_keywords
from app.api.deps import AuthenticatedUser
from app.integrations.llm.base import (
    LLMMessage,
    LLMNotConfiguredError,
    LLMRequest,
    LLMResponseValidationError,
    extract_json_object,
)
from app.integrations.llm.factory import get_all_provider_statuses, get_llm_client
from app.integrations.llm.gemini_client import GeminiClient
from app.integrations.llm.groq_client import GroqClient
from app.integrations.llm.openrouter_client import OpenRouterClient
from app.main import app
from app.schemas.business import BusinessCapabilitiesOut, BusinessProfileData
from app.schemas.orchestrator import OrchestratorExecuteRequest
from app.services.business_service import calculate_profile_completion

client = TestClient(app)


def test_root_and_health_endpoints():
    root_res = client.get("/")
    assert root_res.status_code == 200
    assert root_res.json()["health"] == "/api/health"

    health_res = client.get("/api/health")
    assert health_res.status_code == 200
    data = health_res.json()
    assert data["status"] == "ok"
    assert data["service"] == "MSME Nexus AI"
    assert "supabase_configured" in data


def test_db_health_honest_when_unconfigured():
    with patch("app.database.supabase_client.get_settings") as mock_settings:
        mock_settings.return_value = SimpleNamespace(is_supabase_configured=False)
        res = client.get("/api/health/db")
        assert res.status_code == 200
        body = res.json()
        assert body["status"] == "not_configured"
        assert body["reachable"] is False


def test_protected_routes_require_bearer_token():
    for path in (
        "/api/auth/me",
        "/api/dashboard/overview",
        "/api/notifications",
        "/api/business/me",
    ):
        res = client.get(path)
        assert res.status_code == 401
        body = res.json()
        assert body["success"] is False
        assert body["error_code"] == "UNAUTHORIZED"


def test_validation_error_format():
    res = client.post(
        "/api/auth/register",
        json={"full_name": "A", "email": "not-an-email", "password": "123"},
    )
    assert res.status_code == 422
    body = res.json()
    assert body["success"] is False
    assert body["error_code"] == "VALIDATION_ERROR"
    assert isinstance(body["details"], list)


def test_profile_completion_calculation():
    partial_biz = {
        "business_name": "Apex Tools",
        "owner_name": "Ramesh",
        "email": "info@apextools.in",
        "phone": "9876543210",
        "registration_type": "Private Limited",
        "industry": "Manufacturing",
        "category": "Manufacturing",
        "business_size": "Small",
        "location": "Pune",
        "state": "Maharashtra",
        "district": "Pune",
    }
    pct, missing = calculate_profile_completion(partial_biz, None)
    assert 50 < pct < 100
    assert "Udyam Number" in missing
    assert "Products Manufactured" in missing

    full_caps = {
        "products": ["Shafts"],
        "services": ["Machining"],
        "production_capacity": "10000/mo",
        "machinery": ["CNC Lathe"],
        "raw_materials": ["Steel"],
    }
    full_biz = {
        **partial_biz,
        "udyam_number": "UDYAM-MH-01-0001111",
        "description": "Precision supplier",
    }
    full_pct, full_missing = calculate_profile_completion(full_biz, full_caps)
    assert full_pct == 100
    assert full_missing == []


def test_llm_clients_do_not_fabricate_when_unconfigured():
    for cls in (OpenRouterClient, GroqClient, GeminiClient):
        llm = cls(api_key="", model="test-model")
        assert llm.is_configured is False
        with pytest.raises(LLMNotConfiguredError):
            llm.generate(
                LLMRequest(messages=[LLMMessage(role="user", content="Hello")])
            )


def test_llm_json_validation():
    parsed = extract_json_object(
        '```json\n{"module": "supplyguard", "reason": "Supplier delay"}\n```',
        provider="openrouter",
        required_keys=["module", "reason"],
    )
    assert parsed["module"] == "supplyguard"

    with pytest.raises(LLMResponseValidationError):
        extract_json_object("not json", provider="groq")

    with pytest.raises(LLMResponseValidationError):
        extract_json_object(
            '{"module": "supplyguard"}',
            provider="openrouter",
            required_keys=["module", "reason"],
        )


def test_provider_factory_and_status_endpoint():
    assert isinstance(get_llm_client("openrouter"), OpenRouterClient)
    assert isinstance(get_llm_client("groq"), GroqClient)
    assert isinstance(get_llm_client("gemini"), GeminiClient)

    statuses = get_all_provider_statuses()
    assert len(statuses) == 3

    res = client.get("/api/orchestrator/providers")
    assert res.status_code == 200
    assert {item["provider"] for item in res.json()} == {
        "openrouter",
        "groq",
        "gemini",
    }


@pytest.mark.parametrize(
    ("query", "expected_module"),
    [
        (
            "My supplier is delaying raw material delivery. Find another supplier.",
            "supplyguard",
        ),
        ("Find tenders suitable for my manufacturing business.", "tenderpilot"),
        ("Find other businesses that can collaborate with us.", "msme_connect"),
        ("Which government schemes might suit my business?", "schemesense"),
    ],
)
def test_orchestrator_keyword_routing(query: str, expected_module: str):
    module, _method, _reason = classify_query_with_keywords(query)
    assert module == expected_module


def test_orchestrator_reports_unconnected_modules_honestly():
    biz_id = uuid4()
    user_id = uuid4()
    fake_user = AuthenticatedUser(
        id=user_id,
        email="owner@msme.in",
        full_name="Owner",
        access_token="fake-token",
    )
    fake_business = BusinessProfileData(
        id=biz_id,
        owner_id=user_id,
        business_name="Bharat Components",
        owner_name="Owner",
        email="owner@msme.in",
        phone="9876543210",
        registration_type="Private Limited",
        industry="Auto Components",
        category="Manufacturing",
        business_size="Small",
        location="Pune",
        state="Maharashtra",
        district="Pune",
        capabilities=BusinessCapabilitiesOut(),
    )

    orchestrator = CentralOrchestrator()
    with (
        patch(
            "app.agents.orchestrator.get_business_profile",
            return_value=fake_business,
        ),
        patch(
            "app.agents.orchestrator.get_llm_client",
            side_effect=lambda name: {
                "openrouter": OpenRouterClient(api_key="", model="openai/gpt-4o-mini"),
                "groq": GroqClient(api_key="", model="llama-3.3-70b-versatile"),
                "gemini": GeminiClient(api_key="", model="gemini-2.0-flash"),
            }[name],
        ),
        patch("app.agents.orchestrator.log_ai_execution"),
    ):
        response = orchestrator.execute(
            current_user=fake_user,
            payload=OrchestratorExecuteRequest(
                business_id=biz_id,
                user_query="My supplier is delaying raw material delivery. Find another supplier.",
            ),
        )

    assert response.routed_module == "supplyguard"
    assert response.assigned_provider == "groq"
    assert response.module_connected is False
    assert response.status == "module_not_connected"
    assert response.expected_endpoint == "POST /api/supplyguard/analyze"
    assert "not yet connected" in response.message.lower()

