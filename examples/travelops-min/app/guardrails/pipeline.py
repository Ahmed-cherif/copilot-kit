"""§36.2 — ordered, budgeted, traced, fail-safe pipeline."""
from __future__ import annotations

import asyncio
from typing import Any

from app.guardrails.base import Action, Guardrail, GuardrailResult, Severity

STAGE_TIMEOUT_MS = 400


class NullTracer:
    class _Span:
        def __enter__(self):
            return self

        def __exit__(self, *exc):
            return False

        def set_attribute(self, *a, **k):
            return None

    def start_as_current_span(self, name):
        return self._Span()


class NullMetrics:
    class _C:
        def labels(self, **k):
            return self

        def inc(self):
            return None

        def observe(self, v):
            return None

    def __getattr__(self, name):
        return self._C()


class MemoryDecisions:
    def __init__(self):
        self.rows: list[dict[str, Any]] = []

    async def append(self, ctx, *, stage, agent, result, payload_hash):
        self.rows.append({"tenant": getattr(ctx, "tenant_id", ""), "stage": stage,
                          "agent": agent, "rule": result.rule_id, "action": result.action.value,
                          "reason": result.reason, "hash": payload_hash})


class GuardrailPipeline:
    def __init__(self, *, tracer=None, metrics=None, decisions=None,
                 budget_ms: int = STAGE_TIMEOUT_MS) -> None:
        self.tracer = tracer or NullTracer()
        self.metrics = metrics or NullMetrics()
        self.decisions = decisions or MemoryDecisions()
        self.budget_ms = budget_ms
        self._chains: dict[str, list[Guardrail]] = {}

    def register(self, *rails: Guardrail) -> "GuardrailPipeline":
        """Fluent: `GuardrailPipeline().register(A(), B())`. Returns self on purpose."""
        for rail in rails:
            self._chains.setdefault(rail.stage, []).append(rail)
        return self

    async def run(self, stage, *, ctx, agent, payload) -> GuardrailResult:
        rails = [r for r in self._chains.get(stage, []) if r.applies_to(agent)]
        if not rails:
            return GuardrailResult("pipeline.empty", Action.ALLOW, "no_rules", Severity.INFO)
        loop = asyncio.get_running_loop()
        deadline = loop.time() + self.budget_ms / 1000
        results: list[GuardrailResult] = []
        with self.tracer.start_as_current_span(f"guardrails.{stage}"):
            for rail in rails:
                remaining = deadline - loop.time()
                if remaining <= 0:
                    results.append(GuardrailResult(rail.rule_id, Action.BLOCK, "guardrail_budget",
                                                   Severity.HIGH))
                    break
                results.append(await self._run_one(rail, ctx, payload, remaining))
        verdict = self._combine(results)
        await self.decisions.append(ctx, stage=stage, agent=agent, result=verdict,
                                    payload_hash=verdict.input_hash)
        return verdict

    async def _run_one(self, rail, ctx, payload, remaining) -> GuardrailResult:
        try:
            return await asyncio.wait_for(rail.check(ctx, payload), timeout=remaining)
        except asyncio.TimeoutError:
            action = Action.BLOCK if rail.fail_closed else Action.ALLOW
            return GuardrailResult(rail.rule_id, action, "timeout", Severity.HIGH)
        except Exception as exc:  # noqa: BLE001
            action = Action.BLOCK if rail.fail_closed else Action.ALLOW
            return GuardrailResult(rail.rule_id, action, f"error:{type(exc).__name__}", Severity.HIGH)

    @staticmethod
    def _combine(results):
        rank = {Action.ALLOW: 0, Action.REDACT: 1, Action.ESCALATE: 2, Action.BLOCK: 3}
        worst = max(results, key=lambda r: rank[r.action])
        if worst.action is Action.ALLOW:
            return worst
        merged = dict(worst.payload)
        merged["all"] = [{"rule": r.rule_id, "action": r.action.value, "reason": r.reason}
                         for r in results]
        return GuardrailResult(worst.rule_id, worst.action, worst.reason, worst.severity, merged,
                               latency_ms=sum(r.latency_ms for r in results))
