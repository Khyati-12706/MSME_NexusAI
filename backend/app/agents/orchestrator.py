"""Central AI Orchestrator routing MSME queries to the appropriate module and LLM."""

from dataclasses import dataclass
from typing import Any, Optional

from app.api.deps import AuthenticatedUser
from app.core.exceptions import AppException
from app.core.logging import get_logger
from app.integrations.llm.base import (
    LLMMessage,
    LLMProviderError,
    LLMRequest,
)
from app.integrations.llm.factory import get_llm_client, log_ai_execution
from app.schemas.orchestrator import (
    ModuleName,
    OrchestratorExecuteRequest,
    OrchestratorExecuteResponse,
    ProviderName,
)
from app.services.business_service import get_business_profile

logger = get_logger(__name__)


@dataclass(frozen=True)
class ModuleRouteConfig:
    """Routing metadata for a platform module or central assistant."""

    module: ModuleName
    display_name: str
    assigned_provider: ProviderName
    expected_endpoint: Optional[str]
    connected: bool
    keywords: tuple[str, ...]


MODULE_REGISTRY: dict[ModuleName, ModuleRouteConfig] = {
    "supplyguard": ModuleRouteConfig(
        module="supplyguard",
        display_name="SupplyGuard",
        assigned_provider="groq",
        expected_endpoint="POST /api/supplyguard/analyze",
        connected=False,
        keywords=(
            "supplier",
            "supply",
            "inventory",
            "stock",
            "raw material",
            "procurement",
            "delay",
            "vendor",
            "lead time",
            "logistics",
        ),
    ),
    "tenderpilot": ModuleRouteConfig(
        module="tenderpilot",
        display_name="TenderPilot",
        assigned_provider="gemini",
        expected_endpoint="POST /api/tenders/analyze",
        connected=False,
        keywords=(
            "tender",
            "tenders",
            "bid",
            "bidding",
            "rfp",
            "gem",
            "eprocure",
            "procurement notice",
            "boq",
        ),
    ),
    "msme_connect": ModuleRouteConfig(
        module="msme_connect",
        display_name="MSME Connect",
        assigned_provider="groq",
        expected_endpoint="POST /api/msme/match",
        connected=False,
        keywords=(
            "collaborat",
            "partner",
            "network",
            "buyer",
            "match",
            "b2b",
            "subcontract",
            "joint venture",
            "other business",
        ),
    ),
    "schemesense": ModuleRouteConfig(
        module="schemesense",
        display_name="SchemeSense",
        assigned_provider="gemini",
        expected_endpoint="POST /api/schemes/match",
        connected=False,
        keywords=(
            "scheme",
            "schemes",
            "subsidy",
            "subsidies",
            "grant",
            "mudra",
            "cgtmse",
            "pmegp",
            "udyam benefit",
            "government support",
            "incentive",
        ),
    ),
    "general_platform": ModuleRouteConfig(
        module="general_platform",
        display_name="MSME Nexus Central Assistant",
        assigned_provider="openrouter",
        expected_endpoint=None,
        connected=True,
        keywords=(),
    ),
}


def classify_query_with_keywords(
    user_query: str,
    task_type: Optional[str] = None,
) -> tuple[ModuleName, str, str]:
    """Deterministically route a query using task_type or keyword matching.

    Returns (module_name, routing_method, routing_reason).
    """
    if task_type and task_type.strip().lower() not in ("", "auto"):
        normalized_task = task_type.strip().lower().replace("-", "_")
        if normalized_task in MODULE_REGISTRY:
            route = MODULE_REGISTRY[normalized_task]  # type: ignore[index]
            return (
                route.module,
                "explicit_task_type",
                f"Matched explicit task_type '{task_type}'.",
            )

    query_lower = user_query.lower()
    scores: list[tuple[int, ModuleName, list[str]]] = []
    for mod_name, config in MODULE_REGISTRY.items():
        if not config.keywords:
            continue
        matched = [kw for kw in config.keywords if kw in query_lower]
        if matched:
            scores.append((len(matched), mod_name, matched))

    if scores:
        scores.sort(key=lambda item: item[0], reverse=True)
        _count, best_module, matched_terms = scores[0]
        return (
            best_module,
            "keyword_router",
            f"Matched keywords: {', '.join(matched_terms)}.",
        )

    return (
        "general_platform",
        "keyword_router",
        "No module-specific keywords matched; routed to Central Assistant.",
    )


def _classify_query_with_openrouter(user_query: str) -> tuple[ModuleName, str]:
    """Use OpenRouter to classify business intent into a target platform module."""
    client = get_llm_client("openrouter")
    system_prompt = (
        "You are the central router for MSME Nexus AI. Classify the user query into "
        "exactly one module: 'supplyguard' (inventory, supplier risk, raw material delays, "
        "alternative suppliers), 'tenderpilot' (government tenders, bids, tender PDFs), "
        "'msme_connect' (business collaboration, B2B partner/buyer/manufacturer matching), "
        "'schemesense' (government schemes, subsidies, grants, eligibility checklists), or "
        "'general_platform' (general business advice or platform questions). "
        'Reply strictly as a JSON object: {"module": "<name>", "reason": "<one sentence>"}.'
    )
    result = client.generate(
        LLMRequest(
            messages=[
                LLMMessage(role="system", content=system_prompt),
                LLMMessage(role="user", content=user_query),
            ],
            temperature=0.0,
            max_tokens=160,
            expect_json=True,
            required_json_keys=["module", "reason"],
        )
    )
    assert result.structured_data is not None
    selected = str(result.structured_data["module"]).strip().lower()
    if selected not in MODULE_REGISTRY:
        raise LLMProviderError(
            provider="openrouter",
            message=f"Router returned unknown module '{selected}'.",
            status_code=502,
        )
    return selected, str(result.structured_data["reason"])  # type: ignore[return-value]


class CentralOrchestrator:
    """Modular orchestrator ready to be upgraded into a LangGraph workflow."""

    def execute(
        self,
        current_user: AuthenticatedUser,
        payload: OrchestratorExecuteRequest,
    ) -> OrchestratorExecuteResponse:
        """Route a business query, invoke connected logic, and log execution."""
        # Verify the business exists and belongs to the authenticated user via RLS
        business = get_business_profile(current_user, payload.business_id)

        # 1. Determine routing target
        openrouter_client = get_llm_client("openrouter")
        explicit_task = (
            payload.task_type
            and payload.task_type.strip().lower() not in ("", "auto")
        )

        if explicit_task:
            routed_module, routing_method, routing_reason = classify_query_with_keywords(
                payload.user_query, payload.task_type
            )
        elif openrouter_client.is_configured:
            try:
                routed_module, routing_reason = _classify_query_with_openrouter(
                    payload.user_query
                )
                routing_method = "openrouter_classifier"
            except LLMProviderError as exc:
                raise AppException(
                    message=f"Central orchestrator routing failed: {exc}",
                    status_code=exc.status_code or 502,
                    error_code="ORCHESTRATOR_LLM_ERROR",
                ) from exc
        else:
            routed_module, routing_method, routing_reason = classify_query_with_keywords(
                payload.user_query, payload.task_type
            )

        route = MODULE_REGISTRY[routed_module]

        # 2. If routed to an unconnected developer module, return honest status
        if not route.connected:
            log_ai_execution(
                access_token=current_user.access_token,
                business_id=business.id,
                task_type=payload.task_type or routed_module,
                model_provider=route.assigned_provider,
                model_name=get_llm_client(route.assigned_provider).model,
                execution_status="module_not_connected",
                module_name=route.module,
            )
            return OrchestratorExecuteResponse(
                business_id=business.id,
                routed_module=route.module,
                assigned_provider=route.assigned_provider,
                routing_method=routing_method,
                routing_reason=routing_reason,
                module_connected=False,
                expected_endpoint=route.expected_endpoint,
                status="module_not_connected",
                result={
                    "business_name": business.business_name,
                    "industry": business.industry,
                    "target_module": route.display_name,
                    "assigned_llm_provider": route.assigned_provider,
                    "expected_endpoint": route.expected_endpoint,
                    "context_received": payload.context,
                },
                message=(
                    f"Request routed to {route.display_name} (assigned LLM: "
                    f"{route.assigned_provider}). This module is not yet connected "
                    f"— awaiting implementation of {route.expected_endpoint}."
                ),
            )

        # 3. General platform query handled by OpenRouter
        if not openrouter_client.is_configured:
            return OrchestratorExecuteResponse(
                business_id=business.id,
                routed_module=route.module,
                assigned_provider=route.assigned_provider,
                routing_method=routing_method,
                routing_reason=routing_reason,
                module_connected=True,
                expected_endpoint=None,
                status="provider_not_configured",
                result={},
                message=(
                    "Query routed to Central Assistant (OpenRouter), but OPENROUTER_API_KEY "
                    "is not configured in backend/.env."
                ),
            )

        try:
            business_summary = (
                f"Business: {business.business_name} | Industry: {business.industry} | "
                f"Category: {business.category} | Size: {business.business_size} | "
                f"Location: {business.location}, {business.district}, {business.state} | "
                f"Products: {', '.join(business.capabilities.products) or 'N/A'} | "
                f"Services: {', '.join(business.capabilities.services) or 'N/A'}"
            )
            llm_result = openrouter_client.generate(
                LLMRequest(
                    messages=[
                        LLMMessage(
                            role="system",
                            content=(
                                "You are the MSME Nexus AI Central Assistant for Indian MSMEs. "
                                "Provide concise, actionable guidance grounded in the business profile. "
                                "Never fabricate external tenders, supplier commitments, or government grants."
                            ),
                        ),
                        LLMMessage(
                            role="user",
                            content=f"Business Profile:\n{business_summary}\n\nQuery: {payload.user_query}",
                        ),
                    ],
                    temperature=0.2,
                    max_tokens=600,
                )
            )
            log_ai_execution(
                access_token=current_user.access_token,
                business_id=business.id,
                task_type=payload.task_type or "general_platform",
                model_provider=llm_result.provider,
                model_name=llm_result.model,
                execution_status="completed",
                module_name=route.module,
                latency_ms=llm_result.latency_ms,
            )
            return OrchestratorExecuteResponse(
                business_id=business.id,
                routed_module=route.module,
                assigned_provider=llm_result.provider,
                routing_method=routing_method,
                routing_reason=routing_reason,
                module_connected=True,
                expected_endpoint=None,
                status="completed",
                result={
                    "answer": llm_result.content,
                    "model": llm_result.model,
                    "latency_ms": llm_result.latency_ms,
                    "usage": llm_result.usage,
                },
                message="Request processed by Central AI Assistant.",
            )
        except LLMProviderError as exc:
            log_ai_execution(
                access_token=current_user.access_token,
                business_id=business.id,
                task_type=payload.task_type or "general_platform",
                model_provider="openrouter",
                model_name=openrouter_client.model,
                execution_status="error",
                module_name=route.module,
                error_message=str(exc),
            )
            raise AppException(
                message=f"OpenRouter execution failed: {exc}",
                status_code=exc.status_code or 502,
                error_code="ORCHESTRATOR_LLM_ERROR",
            ) from exc

