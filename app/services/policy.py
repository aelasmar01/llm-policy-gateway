from __future__ import annotations

import json
import logging
from typing import Any

import httpx

from app.core.settings import Settings
from app.schemas.policy import PolicyDecision

logger = logging.getLogger(__name__)


class PolicyEngine:
    def __init__(self, settings: Settings, client: httpx.AsyncClient | None = None) -> None:
        self.settings = settings
        self.client = client or httpx.AsyncClient(timeout=settings.opa_timeout_seconds)

    async def evaluate(self, policy_input: dict[str, Any]) -> PolicyDecision:
        url = f"{self.settings.opa_url.rstrip('/')}{self.settings.opa_policy_path}"
        payload = {"input": policy_input}
        try:
            resp = await self.client.post(url, json=payload)
            resp.raise_for_status()
            data = resp.json()
            result = data.get("result") or {}
            return PolicyDecision.model_validate(result)
        except Exception as exc:  # noqa: BLE001
            logger.warning(
                "policy_unavailable",
                extra={"error": str(exc), "policy_input_keys": sorted(policy_input.keys())},
            )
            if self.settings.policy_fail_closed:
                return PolicyDecision(
                    allow=False,
                    reasons=["policy_unavailable"],
                    mutations={"cache_allowed": False, "redact_request": False},
                )
            return PolicyDecision(
                allow=True,
                reasons=["policy_unavailable"],
                mutations={"cache_allowed": False, "redact_request": False},
            )


def build_policy_input(
    tenant_id: str,
    endpoint: str,
    model: str,
    message_count: int,
    max_tokens: int,
    temperature: float,
    redaction_signals: dict[str, int],
    banned_term_hits: int,
) -> dict[str, Any]:
    return {
        "tenant_id": tenant_id,
        "endpoint": endpoint,
        "model": model,
        "prompt_metadata": {
            "message_count": message_count,
            "banned_term_hits": banned_term_hits,
        },
        "requested_params": {
            "max_tokens": max_tokens,
            "temperature": temperature,
        },
        "redaction_signals": redaction_signals,
    }


def pretty_policy_decision(decision: PolicyDecision) -> str:
    return json.dumps(decision.model_dump(mode="json", by_alias=True), sort_keys=True)
