"""Central AI orchestrator and LLM provider diagnostic routes."""

from typing import Any
from fastapi import APIRouter, Depends

from app.agents.orchestrator import CentralOrchestrator
from app.api.deps import AuthenticatedUser, get_current_user
from app.core.exceptions import AppException
from app.integrations.llm.base import LLMProviderError
from app.integrations.llm.factory import get_all_provider_statuses, get_llm_client
from app.schemas.orchestrator import (
    OrchestratorExecuteRequest,
    OrchestratorExecuteResponse,
    ProviderStatusItem,
    ProviderTestRequest,
)

router = APIRouter(prefix="/orchestrator", tags=["AI Orchestrator"])
orchestrator = CentralOrchestrator()


@router.post("/execute", response_model=OrchestratorExecuteResponse)
def execute_orchestrator(
    payload: OrchestratorExecuteRequest,
    current_user: AuthenticatedUser = Depends(get_current_user),
) -> OrchestratorExecuteResponse:
    """Route a business query through the Central AI Orchestrator."""
    return orchestrator.execute(current_user=current_user, payload=payload)


@router.get("/providers", response_model=list[ProviderStatusItem])
def list_llm_providers() -> list[ProviderStatusItem]:
    """List configuration status and assigned models for OpenRouter, Groq, and Gemini."""
    return [ProviderStatusItem(**item) for item in get_all_provider_statuses()]


@router.post("/test-provider")
def test_llm_provider(
    payload: ProviderTestRequest,
    _current_user: AuthenticatedUser = Depends(get_current_user),
) -> dict[str, Any]:
    """Run a live connectivity test against a configured LLM provider."""
    client = get_llm_client(payload.provider)
    try:
        result = client.test_connection(prompt=payload.prompt)
        return {
            "success": True,
            "provider": result.provider,
            "model": result.model,
            "latency_ms": result.latency_ms,
            "content": result.content,
            "usage": result.usage,
        }
    except LLMProviderError as exc:
        raise AppException(
            message=str(exc),
            status_code=exc.status_code or 502,
            error_code="LLM_PROVIDER_ERROR",
        ) from exc

