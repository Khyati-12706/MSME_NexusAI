"""Central AI orchestrator and LLM diagnostic schemas."""

from typing import Any, Literal, Optional
from uuid import UUID
from pydantic import BaseModel, Field


ModuleName = Literal[
    "supplyguard",
    "tenderpilot",
    "msme_connect",
    "schemesense",
    "general_platform",
]
ProviderName = Literal["openrouter", "groq", "gemini"]


class OrchestratorExecuteRequest(BaseModel):
    """Request payload for POST /api/orchestrator/execute."""

    business_id: UUID
    user_query: str = Field(..., min_length=3, max_length=4000)
    task_type: Optional[str] = Field(default="auto", max_length=100)
    context: dict[str, Any] = Field(default_factory=dict)


class OrchestratorExecuteResponse(BaseModel):
    """Standardized response from the Central AI Orchestrator."""

    success: bool = True
    business_id: UUID
    routed_module: ModuleName
    assigned_provider: ProviderName
    routing_method: str
    routing_reason: str
    module_connected: bool
    expected_endpoint: Optional[str] = None
    status: str
    result: dict[str, Any] = Field(default_factory=dict)
    message: str


class ProviderTestRequest(BaseModel):
    """Optional custom prompt to test an LLM provider's connectivity."""

    provider: ProviderName
    prompt: str = Field(
        default="Reply with a short JSON object confirming connectivity: {\"status\": \"ok\"}",
        min_length=3,
        max_length=500,
    )


class ProviderStatusItem(BaseModel):
    """Configuration status of a single LLM provider."""

    provider: ProviderName
    configured: bool
    model: str
    role: str

