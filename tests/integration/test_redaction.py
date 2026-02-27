from __future__ import annotations

import re

import pytest
import respx
from sqlalchemy import select

from app.db.models import AuditEvent
from app.db.session import get_session_maker

ALLOW_WITH_REDACTION = {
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
async def test_redaction_persists_only_redacted_payload(client, tenant_api_key) -> None:
    _, api_key = tenant_api_key

    payload = {
        "model": "gpt-4o-mini",
        "messages": [
            {
                "role": "user",
                "content": (
                    "email me at a@b.com call 555-111-2222 and ssn 123-45-6789 "
                    "sk-1234567890abcdef1234567890"
                ),
            }
        ],
        "max_tokens": 64,
    }

    with respx.mock(assert_all_called=True) as mock:
        mock.post("http://opa.test/v1/data/gateway/result").respond(
            200, json=ALLOW_WITH_REDACTION
        )
        response = await client.post(
            "/v1/chat/completions",
            json=payload,
            headers={"Authorization": f"Bearer {api_key}"},
        )

    assert response.status_code == 200

    session_maker = get_session_maker()
    async with session_maker() as session:
        result = await session.execute(select(AuditEvent))
        event = result.scalar_one()

    serialized_request = str(event.request_redacted)
    assert "a@b.com" not in serialized_request
    assert "123-45-6789" not in serialized_request
    assert re.search(r"\[REDACTED:[A-Z_]+\]", serialized_request)

    summary = event.redaction_summary
    assert "persisted_request" in summary
    counts = summary["persisted_request"]["counts"]
    assert counts["email"] == 1
    assert counts["phone"] == 1
    assert counts["ssn"] == 1
