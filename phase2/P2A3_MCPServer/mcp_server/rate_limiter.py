"""Per-client, cost-weighted token bucket.

Each client gets a bucket sized by its tier. A read tool costs 1 token, a write
tool costs 5 (the tool's ``cost_weight``). Tokens refill over time. When a bucket
runs dry the call is rejected with RATE_LIMITED instead of being served.
"""
from __future__ import annotations

import math
import time
from dataclasses import dataclass

from . import protocol as p


@dataclass(frozen=True)
class Tier:
    capacity: int
    refill_per_second: float


TIERS: dict[str, Tier] = {
    "free": Tier(capacity=10, refill_per_second=1.0),
    "pro": Tier(capacity=100, refill_per_second=20.0),
}


class _Bucket:
    __slots__ = ("tokens", "last", "tier")

    def __init__(self, tier: Tier):
        self.tier = tier
        self.tokens = float(tier.capacity)
        self.last = time.monotonic()


class RateLimiter:
    def __init__(self) -> None:
        self._buckets: dict[str, _Bucket] = {}

    def check(self, client_id: str, tier_name: str, cost: int) -> None:
        tier = TIERS.get(tier_name, TIERS["free"])
        bucket = self._buckets.get(client_id)
        if bucket is None:
            bucket = _Bucket(tier)
            self._buckets[client_id] = bucket

        now = time.monotonic()
        elapsed = now - bucket.last
        bucket.tokens = min(
            bucket.tier.capacity, bucket.tokens + elapsed * bucket.tier.refill_per_second
        )
        bucket.last = now

        if bucket.tokens < cost:
            retry_after = math.ceil((cost - bucket.tokens) / bucket.tier.refill_per_second)
            raise p.McpError(
                p.RATE_LIMITED,
                f"rate limit exceeded for client '{client_id}'",
                {"retryAfterSeconds": retry_after},
            )
        bucket.tokens -= cost
