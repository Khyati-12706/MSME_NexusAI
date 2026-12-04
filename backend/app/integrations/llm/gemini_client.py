"""Google Gemini LLM client for TenderPilot and SchemeSense document intelligence."""

from typing import Any, Optional

from app.core.config import get_settings
from app.integrations.llm.base import (
    BaseLLMClient,
    LLMProviderError,
    LLMRequest,
)


class GeminiClient(BaseLLMClient):
    """Google Gemini API client assigned to TenderPilot and SchemeSense."""

    provider_name = "gemini"
    env_var_name = "GEMINI_API_KEY"

    def __init__(
        self,
        api_key: Optional[str] = None,
        model: Optional[str] = None,
    ) -> None:
        settings = get_settings()
        super().__init__(
            api_key=api_key if api_key is not None else settings.gemini_api_key,
            model=model if model is not None else settings.gemini_model,
        )

    def _send_request(self, request: LLMRequest) -> tuple[str, dict[str, Any], Optional[str]]:
        url = (
            f"https://generativelanguage.googleapis.com/v1beta/models/"
            f"{self.model}:generateContent?key={self.api_key}"
        )
        headers = {"Content-Type": "application/json"}

        system_parts: list[str] = []
        contents: list[dict[str, Any]] = []
        for msg in request.messages:
            if msg.role == "system":
                system_parts.append(msg.content)
            else:
                gemini_role = "model" if msg.role == "assistant" else "user"
                contents.append(
                    {
                        "role": gemini_role,
                        "parts": [{"text": msg.content}],
                    }
                )

        if not contents:
            contents.append({"role": "user", "parts": [{"text": "\n".join(system_parts)}]})
            system_parts = []

        body: dict[str, Any] = {
            "contents": contents,
            "generationConfig": {
                "temperature": request.temperature,
                "maxOutputTokens": request.max_tokens,
            },
        }
        if system_parts:
            body["systemInstruction"] = {
                "parts": [{"text": "\n".join(system_parts)}]
            }

        data = self._post_with_retry(url, headers=headers, json_body=body)
        candidates = data.get("candidates") or []
        if not candidates:
            raise LLMProviderError(
                provider=self.provider_name,
                message="Gemini response contained no candidates.",
                status_code=502,
            )

        parts = (candidates[0].get("content") or {}).get("parts") or []
        text_chunks = [str(part.get("text", "")) for part in parts if part.get("text")]
        content = "\n".join(text_chunks).strip()
        usage = dict(data.get("usageMetadata") or {})
        return content, usage, None

