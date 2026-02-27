from __future__ import annotations

from unittest.mock import AsyncMock

import httpx
import pytest
import respx

from app.main import app


@pytest.mark.asyncio
async def test_invalid_payload_returns_400(client, tenant_api_key) -> None:
    _, api_key = tenant_api_key
    payload = {"model": "gpt-4o-mini", "messages": "bad"}

    response = await client.post(
        "/v1/chat/completions",
        json=payload,
        headers={"Authorization": f"Bearer {api_key}"},
    )
    assert response.status_code == 400
    assert response.json()["error"]["code"] == "invalid_request"


@pytest.mark.asyncio
async def test_policy_deny_never_reaches_provider(client, tenant_api_key, chat_payload) -> None:
    _, api_key = tenant_api_key
    provider_mock = AsyncMock()
    app.state.gateway_service.provider.chat_completions = provider_mock

    deny_result = {
        "result": {
            "allow": False,
            "reasons": ["model_blocked"],
            "mutations": {"cache_allowed": False, "redact_request": False},
        }
    }

    with respx.mock(assert_all_called=True) as mock:
        mock.post("http://opa.test/v1/data/gateway/result").respond(200, json=deny_result)
        response = await client.post(
            "/v1/chat/completions",
            json=chat_payload,
            headers={"Authorization": f"Bearer {api_key}"},
        )

    assert response.status_code == 403
    provider_mock.assert_not_called()


@pytest.mark.asyncio
async def test_opa_unavailable_fail_closed(
    client, tenant_api_key, chat_payload, monkeypatch
) -> None:
    _, api_key = tenant_api_key

    async def explode(*args, **kwargs):
        raise httpx.ConnectError("opa down")

    monkeypatch.setattr(app.state.gateway_service.policy_engine.client, "post", explode)
    app.state.gateway_service.policy_engine.settings.policy_fail_closed = True

    response = await client.post(
        "/v1/chat/completions",
        json=chat_payload,
        headers={"Authorization": f"Bearer {api_key}"},
    )
    assert response.status_code == 403
    assert "policy_unavailable" in response.json()["error"]["details"]["reasons"]


@pytest.mark.asyncio
async def test_opa_unavailable_fail_open(client, tenant_api_key, chat_payload, monkeypatch) -> None:
    _, api_key = tenant_api_key

    async def explode(*args, **kwargs):
        raise httpx.ConnectError("opa down")

    monkeypatch.setattr(app.state.gateway_service.policy_engine.client, "post", explode)
    app.state.gateway_service.policy_engine.settings.policy_fail_closed = False

    response = await client.post(
        "/v1/chat/completions",
        json=chat_payload,
        headers={"Authorization": f"Bearer {api_key}"},
    )

    app.state.gateway_service.policy_engine.settings.policy_fail_closed = True
    assert response.status_code == 200
