from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass


@dataclass(slots=True)
class TenantContext:
    tenant_id: str
    request_id: str


@dataclass(slots=True)
class InternalChatMessage:
    role: str
    content: str


@dataclass(slots=True)
class InternalChatRequest:
    model: str
    messages: list[InternalChatMessage]
    temperature: float
    max_tokens: int


@dataclass(slots=True)
class InternalUsage:
    prompt_tokens: int
    completion_tokens: int

    @property
    def total_tokens(self) -> int:
        return self.prompt_tokens + self.completion_tokens


@dataclass(slots=True)
class InternalChatResponse:
    content: str
    model: str
    usage: InternalUsage
    provider_response_id: str | None = None


class ProviderConfigurationError(Exception):
    pass


class ProviderAdapter(ABC):
    name: str

    @abstractmethod
    async def chat_completions(
        self, request: InternalChatRequest, tenant_ctx: TenantContext
    ) -> InternalChatResponse:
        raise NotImplementedError
