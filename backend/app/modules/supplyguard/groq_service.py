"""Groq AI service for SupplyGuard and MSME Connect with safe rule-based fallback."""

from typing import Any, Optional
from app.core.logging import get_logger
from app.integrations.llm.base import (
    LLMMessage,
    LLMProviderError,
    LLMRequest,
)
from app.integrations.llm.groq_client import GroqClient

logger = get_logger(__name__)


def generate_structured_explanation(
    system_prompt: str,
    user_prompt: str,
    required_keys: list[str],
    fallback_payload: dict[str, Any],
) -> tuple[dict[str, Any], str]:
    """Call Groq with JSON validation; fall back deterministically if unavailable.

    Returns (payload_dict, source) where source is 'groq' or 'deterministic_fallback'.
    """
    client = GroqClient()
    if not client.is_configured:
        return fallback_payload, "deterministic_fallback"

    try:
        result = client.generate(
            LLMRequest(
                messages=[
                    LLMMessage(role="system", content=system_prompt),
                    LLMMessage(role="user", content=user_prompt),
                ],
                temperature=0.2,
                max_tokens=700,
                expect_json=True,
                required_json_keys=required_keys,
            )
        )
        assert result.structured_data is not None
        return result.structured_data, "groq"
    except LLMProviderError as exc:
        logger.warning("Groq call failed, using deterministic fallback: %s", exc)
        return fallback_payload, "deterministic_fallback"
