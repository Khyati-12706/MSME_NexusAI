"""Groq LLM client for SupplyGuard and MSME Connect reasoning."""

from typing import Any, Optional

from app.core.config import get_settings
from app.integrations.llm.base import (
    BaseLLMClient,
    LLMProviderError,
    LLMRequest,
)


class GroqClient(BaseLLMClient):
    """Groq API client assigned to SupplyGuard and MSME Connect reasoning."""

    provider_name = "groq"
    env_var_name = "GROQ_API_KEY"
    endpoint_url = "https://api.groq.com/openai/v1/chat/completions"

    def __init__(
        self,
        api_key: Optional[str] = None,
        model: Optional[str] = None,
    ) -> None:
        settings = get_settings()
        super().__init__(
            api_key=api_key if api_key is not None else settings.groq_api_key,
            model=model if model is not None else settings.groq_model,
        )

    def _send_request(self, request: LLMRequest) -> tuple[str, dict[str, Any], Optional[str]]:
        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
        }
        body: dict[str, Any] = {
            "model": self.model,
            "messages": [msg.model_dump() for msg in request.messages],
            "temperature": request.temperature,
            "max_tokens": request.max_tokens,
        }

        data = self._post_with_retry(self.endpoint_url, headers=headers, json_body=body)
        choices = data.get("choices") or []
        if not choices:
            raise LLMProviderError(
                provider=self.provider_name,
                message="Groq response contained no choices.",
                status_code=502,
            )
        message = choices[0].get("message") or {}
        content = str(message.get("content") or "")
        usage = dict(data.get("usage") or {})
        response_id = data.get("id")
        return content, usage, response_id

