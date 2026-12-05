"""§36.1 — one guardrail contract: rule id, stage, action, severity, hash, latency."""
from __future__ import annotations

import hashlib
import time
from dataclasses import dataclass, field
from enum import Enum
from typing import Any


class Action(str, Enum):
    ALLOW = "allow"
    REDACT = "redact"
    BLOCK = "block"
    ESCALATE = "escalate"


class Severity(str, Enum):
    INFO = "info"
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    CRITICAL = "critical"


@dataclass
class GuardrailResult:
    rule_id: str
    action: Action
    reason: str
    severity: Severity = Severity.LOW
    payload: dict[str, Any] = field(default_factory=dict)
    latency_ms: int = 0
    input_hash: str = ""

    @property
    def blocked(self) -> bool:
        return self.action in {Action.BLOCK, Action.ESCALATE}


class Guardrail:
    rule_id = "base"
    stage = "pre"
    fail_closed = True
    agents: tuple[str, ...] | None = None

    def applies_to(self, agent: str) -> bool:
        return self.agents is None or agent in self.agents

    async def check(self, ctx: Any, payload: dict[str, Any]) -> GuardrailResult:
        started = time.monotonic()
        result = await self._check(ctx, payload)
        result.latency_ms = int((time.monotonic() - started) * 1000)
        result.input_hash = hashlib.sha256(
            repr(sorted(payload.items())).encode()).hexdigest()[:16]
        return result

    async def _check(self, ctx: Any, payload: dict[str, Any]) -> GuardrailResult:
        raise NotImplementedError
