from __future__ import annotations

import asyncio
import hashlib

from app.core.settings import get_settings
from app.providers.base import (
    InternalChatRequest,
    InternalChatResponse,
    InternalUsage,
    ProviderAdapter,
    TenantContext,
)


class MockProviderAdapter(ProviderAdapter):
    name = "mock"

    async def chat_completions(
        self, request: InternalChatRequest, tenant_ctx: TenantContext
    ) -> InternalChatResponse:
        settings = get_settings()
        if settings.mock_provider_latency_ms > 0:
            await asyncio.sleep(settings.mock_provider_latency_ms / 1000)

        last_user = next((m.content for m in reversed(request.messages) if m.role == "user"), "")
        digest = hashlib.sha256(last_user.encode("utf-8")).hexdigest()[:8]
        content = f"mock:{digest}:{last_user[:80]}"
        prompt_tokens = max(1, sum(len(m.content.split()) for m in request.messages))
        completion_tokens = max(1, len(content.split()))

        return InternalChatResponse(
            content=content,
            model=request.model,
            usage=InternalUsage(prompt_tokens=prompt_tokens, completion_tokens=completion_tokens),
            provider_response_id=f"mock-{tenant_ctx.request_id}",
        )
