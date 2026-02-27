from __future__ import annotations

import pytest
import respx

from app.providers.anthropic_adapter import AnthropicAdapter
from app.providers.base import InternalChatMessage, InternalChatRequest, TenantContext
from app.providers.gemini_adapter import GeminiAdapter
from app.providers.openai_adapter import OpenAIAdapter


@pytest.mark.asyncio
async def test_openai_adapter_normalizes_response() -> None:
    adapter = OpenAIAdapter()
    request = InternalChatRequest(
        model="gpt-4o-mini",
        messages=[InternalChatMessage(role="user", content="hi")],
        temperature=0.2,
        max_tokens=16,
    )

    with respx.mock(assert_all_called=True) as mock:
        mock.post("https://api.openai.com/v1/chat/completions").respond(
            200,
            json={
                "id": "chatcmpl-123",
                "model": "gpt-4o-mini",
                "choices": [{"message": {"content": "hello"}}],
                "usage": {"prompt_tokens": 2, "completion_tokens": 3},
            },
        )
        result = await adapter.chat_completions(request, TenantContext("tenant-a", "req-1"))

    assert result.content == "hello"
    assert result.usage.total_tokens == 5


@pytest.mark.asyncio
async def test_anthropic_adapter_normalizes_response() -> None:
    adapter = AnthropicAdapter()
    request = InternalChatRequest(
        model="claude-3-5-sonnet-latest",
        messages=[InternalChatMessage(role="user", content="hi")],
        temperature=0.2,
        max_tokens=16,
    )

    with respx.mock(assert_all_called=True) as mock:
        mock.post("https://api.anthropic.com/v1/messages").respond(
            200,
            json={
                "id": "msg_123",
                "model": "claude-3-5-sonnet-latest",
                "content": [{"type": "text", "text": "hello from claude"}],
                "usage": {"input_tokens": 4, "output_tokens": 6},
            },
        )
        result = await adapter.chat_completions(request, TenantContext("tenant-a", "req-1"))

    assert result.content == "hello from claude"
    assert result.usage.total_tokens == 10


@pytest.mark.asyncio
async def test_gemini_adapter_normalizes_response() -> None:
    adapter = GeminiAdapter()
    request = InternalChatRequest(
        model="gemini-1.5-flash",
        messages=[InternalChatMessage(role="user", content="hi")],
        temperature=0.2,
        max_tokens=16,
    )

    with respx.mock(assert_all_called=True) as mock:
        mock.post(
            "https://generativelanguage.googleapis.com/v1beta/models/gemini-1.5-flash:generateContent"
        ).respond(
            200,
            json={
                "candidates": [
                    {
                        "content": {
                            "parts": [{"text": "hello from gemini"}],
                        }
                    }
                ],
                "usageMetadata": {"promptTokenCount": 3, "candidatesTokenCount": 5},
            },
        )
        result = await adapter.chat_completions(request, TenantContext("tenant-a", "req-1"))

    assert result.content == "hello from gemini"
    assert result.usage.total_tokens == 8
