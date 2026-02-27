from __future__ import annotations

import pytest
import respx
from sqlalchemy import select

from app.db.models import AuditEvent
from app.db.session import get_session_maker
from app.services.audit import AuditSigner, validate_chain


@pytest.mark.asyncio
async def test_audit_chain_and_signature_validation(client, tenant_api_key, chat_payload) -> None:
    tenant_id, api_key = tenant_api_key

    allow_result = {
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

    with respx.mock(assert_all_called=False) as mock:
        mock.post("http://opa.test/v1/data/gateway/result").respond(200, json=allow_result)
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
    assert second.status_code == 200

    signer = AuditSigner("test-signing-secret")
    session_maker = get_session_maker()
    async with session_maker() as session:
        result = await session.execute(
            select(AuditEvent)
            .where(AuditEvent.tenant_id == tenant_id)
            .order_by(AuditEvent.timestamp.asc())
        )
        events = list(result.scalars().all())

    assert len(events) == 2
    assert validate_chain(events, signer)

    events[0].model = "tampered"
    assert not validate_chain(events, signer)
