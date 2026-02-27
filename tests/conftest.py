from __future__ import annotations

import os
from collections.abc import AsyncGenerator

import pytest
import pytest_asyncio
from asgi_lifespan import LifespanManager
from httpx import ASGITransport, AsyncClient
from sqlalchemy import delete

os.environ.setdefault("APP_ENV", "test")
os.environ.setdefault("DATABASE_URL", "sqlite+aiosqlite:///./test_gateway.db")
os.environ.setdefault("REDIS_URL", "fakeredis://")
os.environ.setdefault("OPA_URL", "http://opa.test")
os.environ.setdefault("AUDIT_SIGNING_SECRET", "test-signing-secret")
os.environ.setdefault("PROVIDER", "mock")
os.environ.setdefault("PRICING_TABLE_JSON", '{"gpt-4o-mini": 0.000001}')
os.environ.setdefault("POLICY_FAIL_CLOSED", "true")
os.environ.setdefault("OPENAI_API_KEY", "openai-test")
os.environ.setdefault("ANTHROPIC_API_KEY", "anthropic-test")
os.environ.setdefault("GEMINI_API_KEY", "gemini-test")

from app.core.settings import get_settings
from app.db.base import Base
from app.db.models import APIKey, AuditEvent, Tenant
from app.db.session import get_engine, get_session_maker, reset_engine
from app.main import app
from app.services.auth import generate_api_key, hash_api_key


@pytest_asyncio.fixture(scope="session", autouse=True)
async def prepare_database() -> AsyncGenerator[None, None]:
    get_settings.cache_clear()
    await reset_engine()
    engine = get_engine()

    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)
        await conn.run_sync(Base.metadata.create_all)

    yield

    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)
    await reset_engine()


@pytest_asyncio.fixture(autouse=True)
async def clean_db() -> AsyncGenerator[None, None]:
    yield
    session_maker = get_session_maker()
    async with session_maker() as session:
        await session.execute(delete(AuditEvent))
        await session.execute(delete(APIKey))
        await session.execute(delete(Tenant))
        await session.commit()
    if hasattr(app.state, "redis"):
        await app.state.redis.flushall()


@pytest_asyncio.fixture
async def client() -> AsyncGenerator[AsyncClient, None]:
    async with LifespanManager(app):
        transport = ASGITransport(app=app)
        async with AsyncClient(
            transport=transport, base_url="http://testserver"
        ) as async_client:
            yield async_client


@pytest_asyncio.fixture
async def tenant_api_key() -> tuple[str, str]:
    session_maker = get_session_maker()
    async with session_maker() as session:
        tenant = Tenant(name="tenant-a", status="active")
        session.add(tenant)
        await session.flush()

        prefix, raw_key = generate_api_key()
        key = APIKey(
            tenant_id=tenant.id,
            key_prefix=prefix,
            key_hash=hash_api_key(raw_key),
            label="test-key",
        )
        session.add(key)
        await session.commit()
        return tenant.id, raw_key


@pytest.fixture
def chat_payload() -> dict[str, object]:
    return {
        "model": "gpt-4o-mini",
        "messages": [{"role": "user", "content": "hello"}],
        "temperature": 0.2,
        "max_tokens": 64,
    }
