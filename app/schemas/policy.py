from __future__ import annotations

from pydantic import BaseModel, Field


class PolicyMutation(BaseModel):
    model: str | None = None
    max_tokens: int | None = None
    cache_allowed: bool = False
    rate_limit_rpm: int | None = None
    redact_request: bool = False


class PolicyDecision(BaseModel):
    allow: bool
    reasons: list[str] = Field(default_factory=list)
    mutations: PolicyMutation = Field(default_factory=PolicyMutation)
