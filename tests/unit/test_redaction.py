from __future__ import annotations

from app.services.redaction import redact_payload


def test_redaction_replaces_sensitive_patterns() -> None:
    payload = {
        "text": "Contact a@b.com or 555-000-1111 with ssn 111-22-3333 and sk-1234567890abcdefghij",
    }
    result = redact_payload(payload)

    text = result.payload["text"]
    assert "a@b.com" not in text
    assert "111-22-3333" not in text
    assert "[REDACTED:EMAIL]" in text
    assert "[REDACTED:PHONE]" in text
    assert "[REDACTED:SSN]" in text
    assert "[REDACTED:API_KEY]" in text

    counts = result.summary["counts"]
    assert counts["email"] == 1
    assert counts["phone"] == 1
    assert counts["ssn"] == 1
    assert counts["api_key_like"] == 1
