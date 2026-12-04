"""Google Gemini LLM client for TenderPilot and SchemeSense document intelligence."""

import base64
import time
from typing import Any, Optional

from app.core.config import get_settings
from app.integrations.llm.base import (
    BaseLLMClient,
    LLMProviderError,
    LLMRequest,
    LLMResult,
    extract_json_object,
)


class GeminiClient(BaseLLMClient):
    """Google Gemini API client assigned to TenderPilot and SchemeSense."""

    provider_name = "gemini"
    env_var_name = "GEMINI_API_KEY"

    def __init__(
        self,
        api_key: Optional[str] = None,
        model: Optional[str] = None,
        timeout_seconds: float = 45.0,
        max_retries: int = 3,
        backoff_base_seconds: float = 2.0,
    ) -> None:
        settings = get_settings()
        super().__init__(
            api_key=api_key if api_key is not None else settings.gemini_api_key,
            model=model if model is not None else settings.gemini_model,
            timeout_seconds=timeout_seconds,
            max_retries=max_retries,
            backoff_base_seconds=backoff_base_seconds,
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
        if request.expect_json:
            body["generationConfig"]["responseMimeType"] = "application/json"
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

    def generate_pdf_json(
        self,
        pdf_bytes: bytes,
        prompt: str,
        system_instruction: str,
    ) -> LLMResult:
        """Send PDF bytes to Gemini and parse the JSON-only response."""
        self._ensure_configured()
        if not pdf_bytes:
            raise LLMProviderError(
                provider=self.provider_name,
                message="PDF input is empty.",
                status_code=400,
            )

        url = (
            f"https://generativelanguage.googleapis.com/v1beta/models/"
            f"{self.model}:generateContent?key={self.api_key}"
        )
        body = {
            "systemInstruction": {"parts": [{"text": system_instruction}]},
            "contents": [
                {
                    "role": "user",
                    "parts": [
                        {"text": prompt},
                        {
                            "inlineData": {
                                "mimeType": "application/pdf",
                                "data": base64.b64encode(pdf_bytes).decode("ascii"),
                            }
                        },
                    ],
                }
            ],
            "generationConfig": {
                "temperature": 0.0,
                "maxOutputTokens": 8192,
                "responseMimeType": "application/json",
            },
        }
        started = time.perf_counter()
        data = self._post_with_retry(
            url,
            headers={"Content-Type": "application/json"},
            json_body=body,
        )
        candidates = data.get("candidates") or []
        if not candidates:
            raise LLMProviderError(
                provider=self.provider_name,
                message="Gemini response contained no candidates.",
                status_code=502,
            )
        parts = (candidates[0].get("content") or {}).get("parts") or []
        content = "\n".join(
            str(part.get("text", "")) for part in parts if part.get("text")
        ).strip()
        if not content:
            raise LLMProviderError(
                provider=self.provider_name,
                message="Gemini returned an empty PDF extraction response.",
                status_code=502,
            )
        structured = extract_json_object(content, provider=self.provider_name)
        return LLMResult(
            provider="gemini",
            model=self.model,
            content=content,
            structured_data=structured,
            usage=dict(data.get("usageMetadata") or {}),
            latency_ms=round((time.perf_counter() - started) * 1000),
            raw_response_id=None,
        )

