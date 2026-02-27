from __future__ import annotations

from app.services.audit import AuditSigner


def test_audit_signature_breaks_on_change() -> None:
    signer = AuditSigner("secret")
    event = {
        "tenant_id": "t1",
        "request_id": "r1",
        "provider": "mock",
        "model": "gpt-4o-mini",
        "policy_decision": "allow",
        "policy_reasons": [],
        "redaction_summary": {},
        "request_redacted": {"messages": []},
        "response_redacted": {"content": "ok"},
        "token_usage": {"prompt_tokens": 1, "completion_tokens": 1, "total_tokens": 2},
        "cost_usd": 0.0,
        "latency_ms": 1,
        "timestamp": "2026-02-27T00:00:00+00:00",
        "prev_hash": None,
    }
    event_hash = signer.event_hash(event)
    signature = signer.signature(event_hash)

    assert signer.verify_signature(event_hash, signature)

    event["model"] = "tampered"
    tampered_hash = signer.event_hash(event)
    assert not signer.verify_signature(tampered_hash, signature)
