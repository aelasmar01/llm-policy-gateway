from __future__ import annotations

import pytest

from app.db.models import APIKey, AuditEvent, Tenant
from app.db.session import get_session_maker
from app.services.auth import generate_api_key, hash_api_key


@pytest.mark.asyncio
async def test_insert_tenant_api_key_and_audit_event() -> None:
    session_maker = get_session_maker()
    async with session_maker() as session:
        tenant = Tenant(name="tenant-db-test", status="active")
        session.add(tenant)
        await session.flush()

        prefix, raw_key = generate_api_key()
        api_key = APIKey(
            tenant_id=tenant.id,
            key_prefix=prefix,
            key_hash=hash_api_key(raw_key),
            label="unit",
        )
        session.add(api_key)

        audit = AuditEvent(
            tenant_id=tenant.id,
            request_id="req-1",
            provider="mock",
            model="gpt-4o-mini",
            policy_decision="allow",
            policy_reasons={"reasons": []},
            redaction_summary={"counts": {}},
            request_redacted={"messages": []},
            response_redacted={"content": "ok"},
            token_usage={"prompt_tokens": 1, "completion_tokens": 1, "total_tokens": 2},
            cost_usd=0.0,
            latency_ms=1,
            signature="sig",
            prev_hash=None,
            event_hash="hash",
        )
        session.add(audit)
        await session.commit()

        assert tenant.id is not None
        assert api_key.id is not None
        assert audit.id is not None
