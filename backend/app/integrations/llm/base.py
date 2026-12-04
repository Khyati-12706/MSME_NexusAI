"""Base interfaces, standardized models, retry logic, and JSON validation for LLMs."""

from abc import ABC, abstractmethod
import json
import re
import time
from typing import Any, Literal, Optional
import httpx
from pydantic import BaseModel, Field

from app.core.logging import get_logger

logger = get_logger(__name__)

ProviderLiteral = Literal["openrouter", "groq", "gemini"]

TRANSIENT_HTTP_STATUSES = {429, 500, 502, 503, 504}


class LLMProviderError(RuntimeError):
    """Raised when an LLM provider call fails."""

    def __init__(
        self,
        provider: str,
        message: str,
        status_code: Optional[int] = None,
        retryable: bool = False,
    ) -> None:
        self.provider = provider
        self.status_code = status_code
        self.retryable = retryable
        super().__init__(f"[{provider}] {message}")


class LLMNotConfiguredError(LLMProviderError):
    """Raised when the provider's API key is missing from configuration."""

    def __init__(self, provider: str, env_var: str) -> None:
        super().__init__(
            provider=provider,
            message=f"{env_var} is not configured in backend/.env.",
            status_code=503,
            retryable=False,
        )


class LLMResponseValidationError(LLMProviderError):
    """Raised when a provider returns invalid or incomplete structured output."""

    def __init__(self, provider: str, message: str) -> None:
        super().__init__(
            provider=provider,
            message=message,
            status_code=502,
            retryable=False,
        )


class LLMMessage(BaseModel):
    """Single chat message passed to an LLM provider."""

    role: Literal["system", "user", "assistant"]
    content: str


class LLMRequest(BaseModel):
    """Standardized request payload across all LLM providers."""

    messages: list[LLMMessage] = Field(..., min_length=1)
    temperature: float = Field(default=0.2, ge=0.0, le=1.5)
    max_tokens: int = Field(default=800, ge=1, le=8192)
    expect_json: bool = False
    required_json_keys: list[str] = Field(default_factory=list)


class LLMResult(BaseModel):
    """Standardized response returned by every LLM provider client."""

    provider: ProviderLiteral
    model: str
    content: str
    structured_data: Optional[dict[str, Any]] = None
    usage: dict[str, Any] = Field(default_factory=dict)
    latency_ms: int
    raw_response_id: Optional[str] = None


def extract_json_object(
    raw_text: str,
    provider: str,
    required_keys: Optional[list[str]] = None,
) -> dict[str, Any]:
    """Parse and validate a JSON object from LLM text (handling markdown fences)."""
    cleaned = raw_text.strip()
    fence_match = re.search(r"```(?:json)?\s*([\s\S]*?)\s*```", cleaned, re.IGNORECASE)
    if fence_match:
        cleaned = fence_match.group(1).strip()

    try:
        parsed = json.loads(cleaned)
    except json.JSONDecodeError as exc:
        # Attempt to locate the outermost JSON object if extra prose surrounded it
        start = cleaned.find("{")
        end = cleaned.rfind("}")
        if start != -1 and end > start:
            try:
                parsed = json.loads(cleaned[start : end + 1])
            except json.JSONDecodeError as inner_exc:
                raise LLMResponseValidationError(
                    provider=provider,
                    message=f"Model output is not valid JSON: {inner_exc}",
                ) from inner_exc
        else:
            raise LLMResponseValidationError(
                provider=provider,
                message=f"Model output is not valid JSON: {exc}",
            ) from exc

    if not isinstance(parsed, dict):
        raise LLMResponseValidationError(
            provider=provider,
            message="Expected a JSON object from model output.",
        )

    if required_keys:
        missing = [key for key in required_keys if key not in parsed]
        if missing:
            raise LLMResponseValidationError(
                provider=provider,
                message=f"JSON output missing required keys: {', '.join(missing)}",
            )

    return parsed


class BaseLLMClient(ABC):
    """Shared HTTP retry, timeout, and validation foundation for LLM clients."""

    provider_name: ProviderLiteral
    env_var_name: str

    def __init__(
        self,
        api_key: str,
        model: str,
        timeout_seconds: float = 45.0,
        max_retries: int = 3,
        backoff_base_seconds: float = 2.0,
    ) -> None:
        self.api_key = api_key.strip()
        self.model = model.strip()
        self.timeout_seconds = timeout_seconds
        self.max_retries = max_retries
        self.backoff_base_seconds = backoff_base_seconds

    @property
    def is_configured(self) -> bool:
        """Return True when the provider API key and model identifier are present."""
        return bool(self.api_key and self.model)

    def _ensure_configured(self) -> None:
        if not self.api_key:
            raise LLMNotConfiguredError(self.provider_name, self.env_var_name)
        if not self.model:
            raise LLMProviderError(
                provider=self.provider_name,
                message="Model identifier is empty in configuration.",
                status_code=500,
            )

    def _post_with_retry(
        self,
        url: str,
        headers: dict[str, str],
        json_body: dict[str, Any],
    ) -> dict[str, Any]:
        """Execute an HTTP POST with timeout handling and transient error retries."""
        last_error: Optional[Exception] = None
        timeout = httpx.Timeout(
            connect=10.0,
            read=self.timeout_seconds,
            write=30.0,
            pool=10.0,
        )
        for attempt in range(self.max_retries + 1):
            try:
                with httpx.Client(timeout=timeout) as client:
                    response = client.post(url, headers=headers, json=json_body)

                if response.status_code in TRANSIENT_HTTP_STATUSES:
                    last_error = LLMProviderError(
                        provider=self.provider_name,
                        message=f"Transient HTTP {response.status_code}: {response.text[:300]}",
                        status_code=response.status_code,
                        retryable=True,
                    )
                    if attempt < self.max_retries:
                        backoff = self.backoff_base_seconds * (2**attempt)
                        logger.warning(
                            "%s transient error (HTTP %s). Retrying in %.2fs...",
                            self.provider_name,
                            response.status_code,
                            backoff,
                        )
                        time.sleep(backoff)
                        continue
                    raise last_error

                if response.status_code >= 400:
                    raise LLMProviderError(
                        provider=self.provider_name,
                        message=f"API error HTTP {response.status_code}: {response.text[:300]}",
                        status_code=response.status_code,
                        retryable=False,
                    )

                try:
                    return response.json()
                except ValueError as exc:
                    raise LLMProviderError(
                        provider=self.provider_name,
                        message="Provider returned a non-JSON success response.",
                        status_code=502,
                    ) from exc

            except (httpx.TimeoutException, httpx.TransportError) as exc:
                last_error = LLMProviderError(
                    provider=self.provider_name,
                    message=f"Network/timeout error: {exc}",
                    status_code=504,
                    retryable=True,
                )
                if attempt < self.max_retries:
                    backoff = self.backoff_base_seconds * (2**attempt)
                    logger.warning(
                        "%s transport error (%s). Retrying in %.2fs...",
                        self.provider_name,
                        exc,
                        backoff,
                    )
                    time.sleep(backoff)
                    continue
                raise last_error from exc

        assert last_error is not None
        raise last_error

    @abstractmethod
    def _send_request(self, request: LLMRequest) -> tuple[str, dict[str, Any], Optional[str]]:
        """Provider-specific call returning (content_text, usage_dict, response_id)."""

    def generate(self, request: LLMRequest) -> LLMResult:
        """Execute an LLM request and return a standardized LLMResult."""
        self._ensure_configured()
        start = time.perf_counter()
        content, usage, response_id = self._send_request(request)
        latency_ms = round((time.perf_counter() - start) * 1000)

        if not content.strip():
            raise LLMResponseValidationError(
                provider=self.provider_name,
                message="Provider returned an empty completion.",
            )

        structured_data: Optional[dict[str, Any]] = None
        if request.expect_json:
            structured_data = extract_json_object(
                raw_text=content,
                provider=self.provider_name,
                required_keys=request.required_json_keys,
            )

        return LLMResult(
            provider=self.provider_name,
            model=self.model,
            content=content.strip(),
            structured_data=structured_data,
            usage=usage,
            latency_ms=latency_ms,
            raw_response_id=response_id,
        )

    def test_connection(self, prompt: Optional[str] = None) -> LLMResult:
        """Perform a real minimal connectivity check against the provider."""
        test_prompt = (
            prompt
            or 'Respond strictly with a JSON object: {"status": "ok", "provider": "'
            + self.provider_name
            + '"}'
        )
        return self.generate(
            LLMRequest(
                messages=[
                    LLMMessage(
                        role="system",
                        content="You are a connectivity probe. Reply concisely.",
                    ),
                    LLMMessage(role="user", content=test_prompt),
                ],
                temperature=0.0,
                max_tokens=120,
                expect_json=False,
            )
        )

