from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from typing import Any


@dataclass(slots=True)
class CacheLookup:
    hit: bool
    payload: dict[str, Any] | None
    key: str


def build_cache_key(tenant_id: str, request_payload: dict[str, Any], model: str) -> str:
    normalized = json.dumps(request_payload, sort_keys=True, separators=(",", ":"))
    digest = hashlib.sha256(f"{tenant_id}:{model}:{normalized}".encode()).hexdigest()
    return f"cache:{tenant_id}:{digest}"


async def cache_get(redis: Any, key: str) -> CacheLookup:
    value = await redis.get(key)
    if value is None:
        return CacheLookup(hit=False, payload=None, key=key)
    payload = json.loads(value)
    if isinstance(payload, dict):
        return CacheLookup(hit=True, payload=payload, key=key)
    return CacheLookup(hit=False, payload=None, key=key)


async def cache_set(redis: Any, key: str, payload: dict[str, Any], ttl_seconds: int) -> None:
    await redis.set(key, json.dumps(payload, separators=(",", ":")), ex=ttl_seconds)
