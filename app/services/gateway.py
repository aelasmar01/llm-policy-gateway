from __future__ import annotations

import time
import uuid
from dataclasses import dataclass
from typing import Any

from opentelemetry import trace
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import GatewayError
from app.core.metrics import CACHE_EVENTS, POLICY_DENY_COUNT, RequestMetric, record_request_metric
from app.core.settings import Settings
from app.providers.base import (
    InternalChatMessage,
    InternalChatRequest,
    ProviderAdapter,
    TenantContext,
)
from app.schemas.chat import (
    ChatChoice,
    ChatChoiceMessage,
    ChatCompletionRequest,
    ChatCompletionResponse,
    Usage,
)
from app.services.audit import AuditService
from app.services.cache import build_cache_key, cache_get, cache_set
from app.services.langfuse import LangfuseService
from app.services.policy import PolicyEngine, build_policy_input
from app.services.pricing import calculate_cost
from app.services.rate_limit import enforce_rate_limit
from app.services.redaction import count_banned_terms, redact_payload, scan_payload


@dataclass(slots=True)
class GatewayExecutionMeta:
    decision: str
    policy_reasons: list[str]
    provider: str
    model: str
    cache_hit: bool
    latency_ms: int
    cost_usd: float
    rate_limit_headers: dict[str, str]


class GatewayService:
    def __init__(
        self,
        settings: Settings,
        provider: ProviderAdapter,
        policy_engine: PolicyEngine,
        audit_service: AuditService,
        langfuse: LangfuseService,
    ) -> None:
        self.settings = settings
        self.provider = provider
        self.policy_engine = policy_engine
        self.audit_service = audit_service
        self.langfuse = langfuse

    async def handle_chat_completion(
        self,
        request: ChatCompletionRequest,
        *,
        tenant_id: str,
        request_id: str,
        db_session: AsyncSession,
        redis: Any,
    ) -> tuple[ChatCompletionResponse, GatewayExecutionMeta]:
        started = time.perf_counter()
        span = trace.get_current_span()
        span.set_attribute("tenant_id", tenant_id)

        raw_payload = request.model_dump(mode="json")
        redaction_signals = scan_payload(raw_payload)
        banned_terms = count_banned_terms(raw_payload.get("messages", []))
        prepared_messages = [
            {"role": message.role, "content": message.content} for message in request.messages
        ]
        persisted_request = redact_payload({"messages": prepared_messages})

        policy_input = build_policy_input(
            tenant_id=tenant_id,
            endpoint="/v1/chat/completions",
            model=request.model,
            message_count=len(request.messages),
            max_tokens=int(request.max_tokens or 256),
            temperature=float(request.temperature or 1.0),
            redaction_signals=redaction_signals,
            banned_term_hits=banned_terms,
        )
        decision = await self.policy_engine.evaluate(policy_input)
        span.set_attribute("policy.decision", "allow" if decision.allow else "deny")

        if not decision.allow:
            for reason in decision.reasons:
                POLICY_DENY_COUNT.labels(reason=reason).inc()
            raise GatewayError(
                status_code=403,
                code="policy_denied",
                message="Request blocked by policy",
                details={"reasons": decision.reasons},
            )

        request_model = decision.mutations.model or request.model
        span.set_attribute("model", request_model)
        request_max_tokens = decision.mutations.max_tokens or int(request.max_tokens or 256)
        limit_per_minute = (
            decision.mutations.rate_limit_rpm or self.settings.default_requests_per_minute
        )

        rate_limit = await enforce_rate_limit(
            redis, tenant_id=tenant_id, limit_per_minute=limit_per_minute
        )
        rate_limit_headers = {
            "X-RateLimit-Limit": str(rate_limit.limit),
            "X-RateLimit-Remaining": str(rate_limit.remaining),
            "X-RateLimit-Reset": str(rate_limit.reset_epoch),
        }
        if not rate_limit.allowed:
            raise GatewayError(
                status_code=429,
                code="rate_limit_exceeded",
                message="Rate limit exceeded",
                details={"headers": rate_limit_headers},
            )

        cache_key = build_cache_key(tenant_id, raw_payload, request_model)
        if decision.mutations.cache_allowed:
            lookup = await cache_get(redis, cache_key)
            if lookup.hit and lookup.payload is not None:
                span.set_attribute("cache.hit", True)
                CACHE_EVENTS.labels(tenant=tenant_id, event="hit").inc()
                latency_ms = int((time.perf_counter() - started) * 1000)
                parsed = ChatCompletionResponse.model_validate(lookup.payload)
                await self.audit_service.write_event(
                    db_session,
                    tenant_id=tenant_id,
                    request_id=request_id,
                    provider=self.provider.name,
                    model=request_model,
                    policy_decision="allow",
                    policy_reasons=decision.reasons + ["cache_hit"],
                    redaction_summary={
                        "pre_policy_signals": redaction_signals,
                        "persisted_request": persisted_request.summary,
                        "pre_provider": {"counts": {}, "applied_rules": []},
                        "post_provider": {"counts": {}, "applied_rules": []},
                    },
                    request_redacted=persisted_request.payload,
                    response_redacted={
                        "content": parsed.choices[0].message.content if parsed.choices else ""
                    },
                    token_usage=parsed.usage.model_dump(mode="json"),
                    cost_usd=0.0,
                    latency_ms=latency_ms,
                )
                meta = GatewayExecutionMeta(
                    decision="allow",
                    policy_reasons=decision.reasons,
                    provider=self.provider.name,
                    model=request_model,
                    cache_hit=True,
                    latency_ms=latency_ms,
                    cost_usd=0.0,
                    rate_limit_headers=rate_limit_headers,
                )
                self._record_metrics(
                    tenant_id=tenant_id,
                    provider=self.provider.name,
                    model=request_model,
                    decision="allow_cached",
                    latency_ms=latency_ms,
                    cost_usd=0.0,
                )
                return parsed, meta
            CACHE_EVENTS.labels(tenant=tenant_id, event="miss").inc()
            span.set_attribute("cache.hit", False)
        else:
            span.set_attribute("cache.hit", False)

        if decision.mutations.redact_request:
            redacted_request = redact_payload({"messages": prepared_messages})
            messages_for_provider = redacted_request.payload["messages"]
            pre_provider_summary = redacted_request.summary
        else:
            messages_for_provider = prepared_messages
            pre_provider_summary = {"counts": {}, "applied_rules": []}

        internal_request = InternalChatRequest(
            model=request_model,
            messages=[
                InternalChatMessage(role=message["role"], content=message["content"])
                for message in messages_for_provider
            ],
            temperature=float(request.temperature or 1.0),
            max_tokens=request_max_tokens,
        )
        tenant_ctx = TenantContext(tenant_id=tenant_id, request_id=request_id)
        provider_response = await self.provider.chat_completions(internal_request, tenant_ctx)
        span.set_attribute("provider", self.provider.name)

        redacted_response = redact_payload({"content": provider_response.content})
        response_content = str(redacted_response.payload["content"])

        usage = Usage(
            prompt_tokens=provider_response.usage.prompt_tokens,
            completion_tokens=provider_response.usage.completion_tokens,
            total_tokens=provider_response.usage.total_tokens,
        )
        cost = calculate_cost(self.settings, provider_response.model, usage.total_tokens)

        output = ChatCompletionResponse(
            id=provider_response.provider_response_id or f"chatcmpl-{uuid.uuid4()}",
            created=int(time.time()),
            model=provider_response.model,
            choices=[
                ChatChoice(
                    index=0,
                    message=ChatChoiceMessage(content=response_content),
                    finish_reason="stop",
                )
            ],
            usage=usage,
        )

        latency_ms = int((time.perf_counter() - started) * 1000)

        combined_summary = {
            "pre_policy_signals": redaction_signals,
            "persisted_request": persisted_request.summary,
            "pre_provider": pre_provider_summary,
            "post_provider": redacted_response.summary,
        }

        await self.audit_service.write_event(
            db_session,
            tenant_id=tenant_id,
            request_id=request_id,
            provider=self.provider.name,
            model=provider_response.model,
            policy_decision="allow",
            policy_reasons=decision.reasons,
            redaction_summary=combined_summary,
            request_redacted=persisted_request.payload,
            response_redacted={"content": response_content},
            token_usage=usage.model_dump(mode="json"),
            cost_usd=cost.cost_usd,
            latency_ms=latency_ms,
        )

        if decision.mutations.cache_allowed:
            await cache_set(
                redis,
                cache_key,
                output.model_dump(mode="json"),
                ttl_seconds=self.settings.cache_ttl_seconds,
            )

        self.langfuse.log_event(
            trace_id=request_id,
            name="chat_completion",
            metadata={
                "tenant_id": tenant_id,
                "provider": self.provider.name,
                "model": provider_response.model,
                "decision": "allow",
                "latency_ms": latency_ms,
                "usage": usage.model_dump(mode="json"),
                "cost_usd": cost.cost_usd,
            },
        )

        self._record_metrics(
            tenant_id=tenant_id,
            provider=self.provider.name,
            model=provider_response.model,
            decision="allow",
            latency_ms=latency_ms,
            cost_usd=cost.cost_usd,
        )

        meta = GatewayExecutionMeta(
            decision="allow",
            policy_reasons=decision.reasons,
            provider=self.provider.name,
            model=provider_response.model,
            cache_hit=False,
            latency_ms=latency_ms,
            cost_usd=cost.cost_usd,
            rate_limit_headers=rate_limit_headers,
        )
        return output, meta

    def _record_metrics(
        self,
        *,
        tenant_id: str,
        provider: str,
        model: str,
        decision: str,
        latency_ms: int,
        cost_usd: float,
    ) -> None:
        metric = RequestMetric(
            tenant=tenant_id,
            provider=provider,
            model=model,
            decision=decision,
            latency_seconds=latency_ms / 1000,
            cost_usd=cost_usd,
        )
        record_request_metric(metric)
