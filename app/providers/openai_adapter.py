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


class OpenAIAdapter(ProviderAdapter):
    name = "openai"

    def __init__(self, client: httpx.AsyncClient | None = None) -> None:
        self.settings = get_settings()
        if not self.settings.openai_api_key:
            raise ProviderConfigurationError("OPENAI_API_KEY is required for provider=openai")
        self.api_key = self.settings.openai_api_key
        self.client = client or httpx.AsyncClient(
            base_url=self.settings.openai_base_url,
            timeout=self.settings.provider_timeout_seconds,
        )

    async def chat_completions(
        self, request: InternalChatRequest, tenant_ctx: TenantContext
    ) -> InternalChatResponse:
        payload = {
            "model": request.model,
            "messages": [{"role": m.role, "content": m.content} for m in request.messages],
            "temperature": request.temperature,
            "max_tokens": request.max_tokens,
        }
        response = await self.client.post(
            "/v1/chat/completions",
            headers={
                "Authorization": f"Bearer {self.api_key}",
                "X-Gateway-Tenant": tenant_ctx.tenant_id,
            },
            json=payload,
        )
        response.raise_for_status()
        data = response.json()

        usage_data = data.get("usage") or {}
        message_content = data.get("choices", [{}])[0].get("message", {}).get("content", "")

        return InternalChatResponse(
            content=message_content,
            model=str(data.get("model", request.model)),
            usage=InternalUsage(
                prompt_tokens=int(usage_data.get("prompt_tokens", 0)),
                completion_tokens=int(usage_data.get("completion_tokens", 0)),
            ),
            provider_response_id=str(data.get("id", f"openai-{uuid.uuid4()}")),
        )
