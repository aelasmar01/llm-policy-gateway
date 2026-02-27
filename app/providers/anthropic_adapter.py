from __future__ import annotations

import uuid

import httpx

from app.core.settings import get_settings
from app.providers.base import (
    InternalChatRequest,
    InternalChatResponse,
    InternalUsage,
    ProviderAdapter,
    ProviderConfigurationError,
    TenantContext,
)


class AnthropicAdapter(ProviderAdapter):
    name = "anthropic"

    def __init__(self, client: httpx.AsyncClient | None = None) -> None:
        self.settings = get_settings()
        if not self.settings.anthropic_api_key:
            raise ProviderConfigurationError("ANTHROPIC_API_KEY is required for provider=anthropic")
        self.api_key = self.settings.anthropic_api_key
        self.client = client or httpx.AsyncClient(
            base_url=self.settings.anthropic_base_url,
            timeout=self.settings.provider_timeout_seconds,
        )

    async def chat_completions(
        self, request: InternalChatRequest, tenant_ctx: TenantContext
    ) -> InternalChatResponse:
        user_text = "\n".join(m.content for m in request.messages)
        payload = {
            "model": request.model,
            "max_tokens": request.max_tokens,
            "temperature": request.temperature,
            "messages": [{"role": "user", "content": user_text}],
        }
        response = await self.client.post(
            "/v1/messages",
            headers={
                "x-api-key": self.api_key,
                "anthropic-version": "2023-06-01",
                "X-Gateway-Tenant": tenant_ctx.tenant_id,
            },
            json=payload,
        )
        response.raise_for_status()
        data = response.json()

        content_blocks = data.get("content") or []
        text = ""
        for block in content_blocks:
            if block.get("type") == "text":
                text = str(block.get("text", ""))
                break

        usage = data.get("usage") or {}
        return InternalChatResponse(
            content=text,
            model=str(data.get("model", request.model)),
            usage=InternalUsage(
                prompt_tokens=int(usage.get("input_tokens", 0)),
                completion_tokens=int(usage.get("output_tokens", 0)),
            ),
            provider_response_id=str(data.get("id", f"anthropic-{uuid.uuid4()}")),
        )
