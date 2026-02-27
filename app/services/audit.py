from __future__ import annotations

import hashlib
import hmac
import json
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any

from sqlalchemy import Select, desc, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import AuditEvent


@dataclass(slots=True)
class AuditWriteResult:
    event_hash: str
    prev_hash: str | None
    signature: str


class AuditSigner:
    def __init__(self, secret: str) -> None:
        self.secret = secret.encode("utf-8")

    def canonical_event_json(self, event: dict[str, Any]) -> str:
        return json.dumps(event, sort_keys=True, separators=(",", ":"), ensure_ascii=True)

    def event_hash(self, event: dict[str, Any]) -> str:
        payload = self.canonical_event_json(event).encode("utf-8")
        return hashlib.sha256(payload).hexdigest()

    def signature(self, event_hash: str) -> str:
        return hmac.new(self.secret, event_hash.encode("utf-8"), hashlib.sha256).hexdigest()

    def verify_signature(self, event_hash: str, signature: str) -> bool:
        expected = self.signature(event_hash)
        return hmac.compare_digest(expected, signature)


class AuditService:
    def __init__(self, signer: AuditSigner) -> None:
        self.signer = signer

    async def write_event(
        self,
        session: AsyncSession,
        *,
        tenant_id: str,
        request_id: str,
        provider: str,
        model: str,
        policy_decision: str,
        policy_reasons: list[str],
        redaction_summary: dict[str, Any],
        request_redacted: dict[str, Any],
        response_redacted: dict[str, Any],
        token_usage: dict[str, int],
        cost_usd: float,
        latency_ms: int,
    ) -> AuditWriteResult:
        prev_hash = await self._get_prev_hash(session, tenant_id)
        timestamp = datetime.now(UTC)

        event_data = {
            "tenant_id": tenant_id,
            "request_id": request_id,
            "provider": provider,
            "model": model,
            "policy_decision": policy_decision,
            "policy_reasons": policy_reasons,
            "redaction_summary": redaction_summary,
            "request_redacted": request_redacted,
            "response_redacted": response_redacted,
            "token_usage": token_usage,
            "cost_usd": round(cost_usd, 8),
            "latency_ms": latency_ms,
            "timestamp": timestamp.isoformat(),
            "prev_hash": prev_hash,
        }
        event_hash = self.signer.event_hash(event_data)
        signature = self.signer.signature(event_hash)

        row = AuditEvent(
            tenant_id=tenant_id,
            request_id=request_id,
            timestamp=timestamp,
            provider=provider,
            model=model,
            policy_decision=policy_decision,
            policy_reasons={"reasons": policy_reasons},
            redaction_summary=redaction_summary,
            request_redacted=request_redacted,
            response_redacted=response_redacted,
            token_usage=token_usage,
            cost_usd=cost_usd,
            latency_ms=latency_ms,
            prev_hash=prev_hash,
            event_hash=event_hash,
            signature=signature,
        )
        session.add(row)
        await session.commit()

        return AuditWriteResult(event_hash=event_hash, prev_hash=prev_hash, signature=signature)

    async def _get_prev_hash(self, session: AsyncSession, tenant_id: str) -> str | None:
        stmt: Select[tuple[str]] = (
            select(AuditEvent.event_hash)
            .where(AuditEvent.tenant_id == tenant_id)
            .order_by(desc(AuditEvent.timestamp))
            .limit(1)
        )
        result = await session.execute(stmt)
        return result.scalar_one_or_none()


def validate_chain(events: list[AuditEvent], signer: AuditSigner) -> bool:
    if not events:
        return True

    starts = [event for event in events if event.prev_hash is None]
    if len(starts) != 1:
        return False

    remaining = {event.event_hash: event for event in events}
    previous: str | None = None
    current: AuditEvent | None = starts[0]
    visited = 0

    while current is not None:
        if current.prev_hash != previous:
            return False

        event_data = {
            "tenant_id": current.tenant_id,
            "request_id": current.request_id,
            "provider": current.provider,
            "model": current.model,
            "policy_decision": current.policy_decision,
            "policy_reasons": current.policy_reasons.get("reasons", []),
            "redaction_summary": current.redaction_summary,
            "request_redacted": current.request_redacted,
            "response_redacted": current.response_redacted,
            "token_usage": current.token_usage,
            "cost_usd": round(float(current.cost_usd), 8),
            "latency_ms": current.latency_ms,
            "timestamp": (
                current.timestamp
                if current.timestamp.tzinfo is not None
                else current.timestamp.replace(tzinfo=UTC)
            ).isoformat(),
            "prev_hash": current.prev_hash,
        }
        computed_hash = signer.event_hash(event_data)
        if computed_hash != current.event_hash:
            return False
        if not signer.verify_signature(current.event_hash, current.signature):
            return False

        remaining.pop(current.event_hash, None)
        visited += 1
        previous = current.event_hash

        next_events = [event for event in remaining.values() if event.prev_hash == previous]
        if len(next_events) > 1:
            return False
        current = next_events[0] if next_events else None

    return visited == len(events)
