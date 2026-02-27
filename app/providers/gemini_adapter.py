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


class GeminiAdapter(ProviderAdapter):
    name = "gemini"

    def __init__(self, client: httpx.AsyncClient | None = None) -> None:
        self.settings = get_settings()
        if not self.settings.gemini_api_key:
            raise ProviderConfigurationError("GEMINI_API_KEY is required for provider=gemini")
        self.api_key = self.settings.gemini_api_key
        self.client = client or httpx.AsyncClient(
            base_url=self.settings.gemini_base_url,
            timeout=self.settings.provider_timeout_seconds,
        )

    async def chat_completions(
        self, request: InternalChatRequest, tenant_ctx: TenantContext
    ) -> InternalChatResponse:
        text = "\n".join(m.content for m in request.messages)
        payload = {
            "contents": [{"parts": [{"text": text}]}],
            "generationConfig": {
                "temperature": request.temperature,
                "maxOutputTokens": request.max_tokens,
            },
        }
        response = await self.client.post(
            f"/v1beta/models/{request.model}:generateContent",
            params={"key": self.api_key},
            headers={"X-Gateway-Tenant": tenant_ctx.tenant_id},
            json=payload,
        )
        response.raise_for_status()
        data = response.json()

        candidates = data.get("candidates") or []
        response_text = ""
        if candidates:
            parts = candidates[0].get("content", {}).get("parts", [])
            if parts:
                response_text = str(parts[0].get("text", ""))

        usage = data.get("usageMetadata") or {}
        return InternalChatResponse(
            content=response_text,
            model=request.model,
            usage=InternalUsage(
                prompt_tokens=int(usage.get("promptTokenCount", 0)),
                completion_tokens=int(usage.get("candidatesTokenCount", 0)),
            ),
            provider_response_id=f"gemini-{uuid.uuid4()}",
        )
