"""Policy client for OPA. Fail closed, cache deterministically, audit every decision."""

from __future__ import annotations

import hashlib
import json
import time
from dataclasses import dataclass, field
from typing import Any

import httpx


@dataclass
class Decision:
    allow: bool
    reason: str
    obligations: dict[str, Any] = field(default_factory=dict)
    bundle_version: str = ""
    decision_id: str = ""


class Policy:
    """The only place in the system that asks 'may this happen?'.

    The engine is optional at runtime, but never optional in the decision path: when the
    engine cannot be reached the answer is a denial with a named reason.
    """

    def __init__(self, url: str, package: str = "sentinel/intake",
                 ttl: float = 5.0, timeout: float = 0.25,
                 audit: Any | None = None, bundle_version: str = "dev") -> None:
        self.url = url.rstrip("/")
        self.package = package
        self.ttl = ttl
        self.timeout = timeout
        self.audit = audit
        self.bundle_version = bundle_version
        self._cache: dict[str, tuple[float, Decision]] = {}

    def _key(self, point: str, payload: dict[str, Any]) -> str:
        blob = json.dumps({"point": point, "input": payload}, sort_keys=True, default=str)
        return hashlib.sha256(blob.encode()).hexdigest()

    async def decide(self, payload: dict[str, Any], point: str | None = None) -> Decision:
        point = point or self.package
        key = self._key(point, payload)
        hit = self._cache.get(key)
        if hit and time.monotonic() - hit[0] < self.ttl:
            return hit[1]
        try:
            async with httpx.AsyncClient(timeout=self.timeout) as client:
                response = await client.post(
                    f"{self.url}/v1/data/{point}", json={"input": payload}
                )
                response.raise_for_status()
                result = response.json().get("result") or {}
        except Exception as exc:  # noqa: BLE001 - deliberate fail closed
            decision = Decision(False, "engine_unavailable")
            await self._record(point, payload, decision, str(exc))
            return decision

        decision = Decision(
            allow=bool(result.get("allow", False)),
            reason=str(result.get("reason", "no_rule_matched")),
            obligations=dict(result.get("obligations", {}) or {}),
            bundle_version=str(result.get("bundle_version", self.bundle_version)),
        )
        self._cache[key] = (time.monotonic(), decision)
        await self._record(point, payload, decision, None)
        return decision

    async def _record(self, point: str, payload: dict[str, Any], decision: Decision,
                      error: str | None) -> None:
        if self.audit is None:
            return
        await self.audit.write(
            point=point,
            tenant=(payload.get("actor") or {}).get("tenant"),
            actor=(payload.get("actor") or {}).get("id"),
            allow=decision.allow,
            reason=decision.reason if error is None else f"{decision.reason}:{error[:120]}",
            bundle_version=decision.bundle_version,
            input_hash=self._key(point, payload),
        )
