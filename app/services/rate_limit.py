from __future__ import annotations

from dataclasses import dataclass
from time import time
from typing import Any


@dataclass(slots=True)
class RateLimitResult:
    allowed: bool
    limit: int
    remaining: int
    reset_epoch: int


async def enforce_rate_limit(
    redis: Any, tenant_id: str, limit_per_minute: int
) -> RateLimitResult:
    now = int(time())
    window = now // 60
    reset_epoch = (window + 1) * 60
    key = f"ratelimit:{tenant_id}:{window}"

    count = await redis.incr(key)
    if count == 1:
        await redis.expire(key, 70)

    remaining = max(0, limit_per_minute - int(count))
    allowed = int(count) <= limit_per_minute

    return RateLimitResult(
        allowed=allowed,
        limit=limit_per_minute,
        remaining=remaining,
        reset_epoch=reset_epoch,
    )
