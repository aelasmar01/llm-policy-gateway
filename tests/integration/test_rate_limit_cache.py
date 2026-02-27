from __future__ import annotations

import pytest
import respx


@pytest.mark.asyncio
async def test_rate_limit_headers_and_429(client, tenant_api_key, chat_payload) -> None:
    _, api_key = tenant_api_key

    policy_result = {
        "result": {
            "allow": True,
            "reasons": [],
            "mutations": {
                "cache_allowed": False,
                "redact_request": False,
                "rate_limit_rpm": 1,
            },
        }
    }

    with respx.mock(assert_all_called=False) as mock:
        mock.post("http://opa.test/v1/data/gateway/result").respond(200, json=policy_result)

        first = await client.post(
            "/v1/chat/completions",
            json=chat_payload,
            headers={"Authorization": f"Bearer {api_key}"},
        )
        second = await client.post(
            "/v1/chat/completions",
            json=chat_payload,
            headers={"Authorization": f"Bearer {api_key}"},
        )

    assert first.status_code == 200
    assert first.headers["X-RateLimit-Limit"] == "1"
    assert "X-RateLimit-Remaining" in first.headers
    assert "X-RateLimit-Reset" in first.headers

    assert second.status_code == 429


@pytest.mark.asyncio
async def test_cache_hit_path(client, tenant_api_key, chat_payload) -> None:
    _, api_key = tenant_api_key

    policy_result = {
        "result": {
            "allow": True,
            "reasons": [],
            "mutations": {
                "cache_allowed": True,
                "redact_request": False,
                "rate_limit_rpm": 100,
            },
        }
    }

    with respx.mock(assert_all_called=False) as mock:
        mock.post("http://opa.test/v1/data/gateway/result").respond(200, json=policy_result)

        first = await client.post(
            "/v1/chat/completions",
            json=chat_payload,
            headers={"Authorization": f"Bearer {api_key}"},
        )
        second = await client.post(
            "/v1/chat/completions",
            json=chat_payload,
            headers={"Authorization": f"Bearer {api_key}"},
        )

    assert first.status_code == 200
    assert first.headers["X-Cache"] == "MISS"
    assert second.status_code == 200
    assert second.headers["X-Cache"] == "HIT"
