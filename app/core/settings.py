from functools import lru_cache
from typing import Literal

from pydantic import Field, ValidationError
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    app_env: Literal["dev", "test", "prod"] = "dev"
    app_name: str = "llm-policy-gateway"
    app_host: str = "0.0.0.0"
    app_port: int = 8000

    database_url: str = Field(..., alias="DATABASE_URL")
    redis_url: str = Field(..., alias="REDIS_URL")
    opa_url: str = Field(..., alias="OPA_URL")
    opa_policy_path: str = Field("/v1/data/gateway/result", alias="OPA_POLICY_PATH")
    opa_timeout_seconds: float = Field(2.0, alias="OPA_TIMEOUT_SECONDS")
    policy_fail_closed: bool = Field(True, alias="POLICY_FAIL_CLOSED")

    audit_signing_secret: str = Field(..., alias="AUDIT_SIGNING_SECRET")

    provider: Literal["mock", "openai", "anthropic", "gemini"] = Field("mock", alias="PROVIDER")
    provider_timeout_seconds: float = Field(30.0, alias="PROVIDER_TIMEOUT_SECONDS")

    openai_api_key: str | None = Field(default=None, alias="OPENAI_API_KEY")
    openai_base_url: str = Field("https://api.openai.com", alias="OPENAI_BASE_URL")

    anthropic_api_key: str | None = Field(default=None, alias="ANTHROPIC_API_KEY")
    anthropic_base_url: str = Field("https://api.anthropic.com", alias="ANTHROPIC_BASE_URL")

    gemini_api_key: str | None = Field(default=None, alias="GEMINI_API_KEY")
    gemini_base_url: str = Field(
        "https://generativelanguage.googleapis.com", alias="GEMINI_BASE_URL"
    )

    default_tokens_per_minute: int = Field(60000, alias="DEFAULT_TOKENS_PER_MINUTE")
    default_requests_per_minute: int = Field(120, alias="DEFAULT_REQUESTS_PER_MINUTE")
    cache_ttl_seconds: int = Field(60, alias="CACHE_TTL_SECONDS")

    mock_provider_latency_ms: int = Field(0, alias="MOCK_PROVIDER_LATENCY_MS")

    enable_otel: bool = Field(False, alias="ENABLE_OTEL")
    otel_service_name: str = Field("llm-policy-gateway", alias="OTEL_SERVICE_NAME")
    otel_exporter_otlp_endpoint: str = Field(
        "http://otel-collector:4317", alias="OTEL_EXPORTER_OTLP_ENDPOINT"
    )

    langfuse_enabled: bool = Field(False, alias="LANGFUSE_ENABLED")
    langfuse_host: str | None = Field(default=None, alias="LANGFUSE_HOST")
    langfuse_public_key: str | None = Field(default=None, alias="LANGFUSE_PUBLIC_KEY")
    langfuse_secret_key: str | None = Field(default=None, alias="LANGFUSE_SECRET_KEY")

    # JSON map: {"model-name": 0.000002} where value is USD/token.
    pricing_table_json: str = Field("{}", alias="PRICING_TABLE_JSON")


@lru_cache
def get_settings() -> Settings:
    try:
        return Settings()
    except ValidationError as exc:
        missing = [".".join(map(str, err["loc"])) for err in exc.errors()]
        raise RuntimeError(
            f"Invalid configuration. Missing/invalid environment variables: {', '.join(missing)}"
        ) from exc
