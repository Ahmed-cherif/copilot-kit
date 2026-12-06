"""Redis-backed limits, idempotency and caching."""

from __future__ import annotations

import time
from typing import Any

TOKEN_BUCKET = """
local tokens = tonumber(redis.call('GET', KEYS[1]) or ARGV[1])
local now = tonumber(redis.call('TIME')[1])
local refill = math.floor((now - tonumber(redis.call('GET', KEYS[2]) or now))
                         * tonumber(ARGV[1]) / tonumber(ARGV[2]))
tokens = math.min(tonumber(ARGV[1]), tokens + refill)
if tokens < 1 then
  redis.call('SET', KEYS[1], tokens, 'EX', ARGV[2])
  redis.call('SET', KEYS[2], now, 'EX', ARGV[2])
  return 0
end
redis.call('SET', KEYS[1], tokens - 1, 'EX', ARGV[2])
redis.call('SET', KEYS[2], now, 'EX', ARGV[2])
return 1
"""


class Limits:
    """Rate limiting, idempotency and the semantic cache, all in Redis."""

    def __init__(self, redis: Any | None = None, ttl_s: int = 86_400) -> None:
        self.redis = redis
        self.ttl_s = ttl_s
        self._memory: dict[str, float] = {}

    async def allow(self, key: str, limit: int, window_s: int) -> bool:
        if self.redis is None:
            now = time.monotonic()
            bucket = self._memory.setdefault(key, float(limit))
            if bucket < 1:
                return False
            self._memory[key] = bucket - 1
            return True
        result = await self.redis.eval(
            TOKEN_BUCKET, 2, f"rl:{key}", f"rl:{key}:ts", limit, window_s
        )
        return int(result) == 1

    async def claim_idempotency(self, tenant: str, client_request_id: str) -> bool:
        """True when this request is new, False when it is a duplicate."""
        if self.redis is None:
            return True
        key = f"idem:{tenant}:{client_request_id}"
        created = await self.redis.set(key, "1", nx=True, ex=self.ttl_s)
        return bool(created)

    async def cache_get(self, key: str) -> Any | None:
        if self.redis is None:
            return None
        raw = await self.redis.get(key)
        return raw.decode() if isinstance(raw, bytes) else raw

    async def cache_put(self, key: str, value: str, ttl_s: int = 3600) -> None:
        if self.redis is None:
            return
        await self.redis.set(key, value, ex=ttl_s)

    async def cache_get_semantic(self, key: str, threshold: float = 0.93) -> tuple[str | None, float]:
        """Semantic cache lookup. Returns (value, similarity)."""
        if self.redis is None:
            return None, 0.0
        raw = await self.redis.hgetall(f"sem:{key}")
        if not raw:
            return None, 0.0
        best_value, best_score = None, 0.0
        for candidate, blob in raw.items():
            try:
                candidate = candidate.decode() if isinstance(candidate, bytes) else candidate
                import json

                entry = json.loads(blob.decode() if isinstance(blob, bytes) else blob)
            except Exception:  # noqa: BLE001
                continue
            score = float(entry.get("similarity", 0.0))
            if score > best_score:
                best_score, best_value = score, entry.get("value")
        if best_score < threshold:
            return None, best_score
        return best_value, best_score
