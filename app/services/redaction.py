from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any


@dataclass(slots=True)
class RedactionRule:
    name: str
    label: str
    pattern: re.Pattern[str]


@dataclass(slots=True)
class RedactionResult:
    payload: Any
    summary: dict[str, Any]


RULES: tuple[RedactionRule, ...] = (
    RedactionRule(
        name="api_key_like",
        label="API_KEY",
        pattern=re.compile(r"(?:sk-[A-Za-z0-9]{16,}|AIza[0-9A-Za-z\-_]{20,})"),
    ),
    RedactionRule(
        name="email",
        label="EMAIL",
        pattern=re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}"),
    ),
    RedactionRule(
        name="phone",
        label="PHONE",
        pattern=re.compile(r"\b(?:\+?1[-.\s]?)?\(?\d{3}\)?[-.\s]?\d{3}[-.\s]?\d{4}\b"),
    ),
    RedactionRule(
        name="ssn",
        label="SSN",
        pattern=re.compile(r"\b\d{3}-\d{2}-\d{4}\b"),
    ),
)


def _redact_text(value: str) -> tuple[str, dict[str, int], list[str]]:
    counts: dict[str, int] = {}
    applied: list[str] = []
    redacted = value

    for rule in RULES:
        matches = list(rule.pattern.finditer(redacted))
        if not matches:
            continue
        counts[rule.name] = counts.get(rule.name, 0) + len(matches)
        applied.append(rule.name)
        redacted = rule.pattern.sub(f"[REDACTED:{rule.label}]", redacted)

    return redacted, counts, applied


def _merge_counts(target: dict[str, int], source: dict[str, int]) -> None:
    for key, value in source.items():
        target[key] = target.get(key, 0) + value


def redact_payload(payload: Any) -> RedactionResult:
    total_counts: dict[str, int] = {}
    applied_rules: set[str] = set()

    def walk(node: Any) -> Any:
        if isinstance(node, str):
            redacted, counts, applied = _redact_text(node)
            _merge_counts(total_counts, counts)
            for name in applied:
                applied_rules.add(name)
            return redacted

        if isinstance(node, list):
            return [walk(item) for item in node]

        if isinstance(node, dict):
            return {key: walk(value) for key, value in node.items()}

        return node

    output = walk(payload)
    summary: dict[str, Any] = {
        "counts": total_counts,
        "applied_rules": sorted(applied_rules),
    }
    return RedactionResult(payload=output, summary=summary)


def scan_payload(payload: Any) -> dict[str, int]:
    result = redact_payload(payload)
    counts = result.summary.get("counts")
    return counts if isinstance(counts, dict) else {}


def count_banned_terms(messages: list[dict[str, str]], terms: set[str] | None = None) -> int:
    dictionary = terms or {"password", "credit card", "social security"}
    all_text = " ".join(message.get("content", "") for message in messages).lower()
    return sum(1 for term in dictionary if term in all_text)
