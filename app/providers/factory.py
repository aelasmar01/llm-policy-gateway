from __future__ import annotations

from app.core.settings import Settings
from app.providers.anthropic_adapter import AnthropicAdapter
from app.providers.base import ProviderAdapter, ProviderConfigurationError
from app.providers.gemini_adapter import GeminiAdapter
from app.providers.mock import MockProviderAdapter
from app.providers.openai_adapter import OpenAIAdapter


def create_provider_adapter(settings: Settings) -> ProviderAdapter:
    if settings.provider == "mock":
        return MockProviderAdapter()
    if settings.provider == "openai":
        return OpenAIAdapter()
    if settings.provider == "anthropic":
        return AnthropicAdapter()
    if settings.provider == "gemini":
        return GeminiAdapter()
    raise ProviderConfigurationError(f"Unsupported provider: {settings.provider}")
