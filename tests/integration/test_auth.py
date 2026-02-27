from __future__ import annotations

from datetime import datetime

import pytest
import respx
from sqlalchemy import select

from app.db.models import APIKey
from app.db.session import get_session_maker

ALLOW_RESULT = {
    "result": {
        "allow": True,
        "reasons": [],
        "mutations": {
            "cache_allowed": False,
            "redact_request": False,
            "rate_limit_rpm": 100,
        },
    }
}


@pytest.mark.asyncio
async def test_missing_api_key_returns_401(client, chat_payload) -> None:
    response = await client.post("/v1/chat/completions", json=chat_payload)
    assert response.status_code == 401
    assert response.json()["error"]["code"] == "unauthorized"


@pytest.mark.asyncio
async def test_invalid_api_key_returns_401(client, chat_payload) -> None:
    response = await client.post(
        "/v1/chat/completions",
        json=chat_payload,
        headers={"Authorization": "Bearer lpg_deadbeef.invalid"},
    )
    assert response.status_code == 401


@pytest.mark.asyncio
async def test_revoked_key_returns_401(client, tenant_api_key, chat_payload) -> None:
    _, api_key = tenant_api_key

    session_maker = get_session_maker()
    async with session_maker() as session:
        result = await session.execute(select(APIKey))
        row = result.scalar_one()
        row.revoked_at = datetime.utcnow()
        await session.commit()

    response = await client.post(
        "/v1/chat/completions",
        json=chat_payload,
        headers={"Authorization": f"Bearer {api_key}"},
    )
    assert response.status_code == 401


@pytest.mark.asyncio
async def test_valid_key_authenticates(client, tenant_api_key, chat_payload) -> None:
    _, api_key = tenant_api_key

    with respx.mock(assert_all_called=True) as mock:
        mock.post("http://opa.test/v1/data/gateway/result").respond(200, json=ALLOW_RESULT)
        response = await client.post(
            "/v1/chat/completions",
            json=chat_payload,
            headers={"Authorization": f"Bearer {api_key}"},
        )

    assert response.status_code == 200
    assert response.json()["object"] == "chat.completion"
    assert response.headers["X-RateLimit-Limit"] == "100"
