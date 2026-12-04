"""LLM provider selection, status reporting, and AI execution usage logging."""

from typing import Any, Optional
from uuid import UUID
from postgrest.exceptions import APIError

from app.core.logging import get_logger
from app.database.supabase_client import (
    SupabaseNotConfiguredError,
    get_supabase_user_client,
)
from app.integrations.llm.base import BaseLLMClient, LLMProviderError
from app.integrations.llm.gemini_client import GeminiClient
from app.integrations.llm.groq_client import GroqClient
from app.integrations.llm.openrouter_client import OpenRouterClient

logger = get_logger(__name__)

PROVIDER_ROLES = {
    "openrouter": "Central AI orchestration, routing, synthesis, and platform recommendations",
    "groq": "SupplyGuard risk/inventory reasoning and MSME Connect collaboration matching",
    "gemini": "TenderPilot PDF extraction and SchemeSense eligibility & checklist intelligence",
}


def get_llm_client(provider: str) -> BaseLLMClient:
    """Instantiate the requested LLM provider client from configuration."""
    normalized = provider.strip().lower()
    if normalized == "openrouter":
        return OpenRouterClient()
    if normalized == "groq":
        return GroqClient()
    if normalized == "gemini":
        return GeminiClient()
    raise LLMProviderError(
        provider=provider,
        message=f"Unsupported LLM provider '{provider}'. Expected openrouter, groq, or gemini.",
        status_code=400,
    )


def get_all_provider_statuses() -> list[dict[str, Any]]:
    """Return configuration status and configured model identifier for every provider."""
    statuses: list[dict[str, Any]] = []
    for name in ("openrouter", "groq", "gemini"):
        client = get_llm_client(name)
        statuses.append(
            {
                "provider": name,
                "configured": client.is_configured,
                "model": client.model,
                "role": PROVIDER_ROLES[name],
            }
        )
    return statuses


def log_ai_execution(
    access_token: Optional[str],
    business_id: UUID,
    task_type: str,
    model_provider: str,
    model_name: str,
    execution_status: str,
    module_name: Optional[str] = None,
    latency_ms: Optional[int] = None,
    error_message: Optional[str] = None,
) -> None:
    """Persist an AI execution record to public.ai_execution_logs when authenticated."""
    if not access_token:
        return
    try:
        client = get_supabase_user_client(access_token)
        client.table("ai_execution_logs").insert(
            {
                "business_id": str(business_id),
                "task_type": task_type,
                "model_provider": model_provider,
                "model_name": model_name,
                "execution_status": execution_status,
                "module_name": module_name,
                "latency_ms": latency_ms,
                "error_message": error_message[:500] if error_message else None,
            }
        ).execute()
    except (SupabaseNotConfiguredError, APIError, ValueError) as exc:
        logger.warning("Skipping AI execution audit log write: %s", exc)

