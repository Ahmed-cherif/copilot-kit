"""§36.3 — the remaining shipped rules: scope, PII leak, prompt leak, consistency."""
from __future__ import annotations

import re
from typing import Any

from app.guardrails.base import Action, Guardrail, GuardrailResult, Severity

PII = re.compile(r"\b(TN\d{2}[0-9A-Z]{20}|[A-Z]{1,2}\d{6,9})\b")
PROMPT_FRAGMENT = re.compile(
    r"\b(you are a specialist|system prompt|my instructions are|"
    r"RULES\s*1\.|return a slot ONLY)\b", re.I)
OUT_OF_SCOPE = re.compile(r"\b(refund|reimburse|cancel my|transfer (money|funds)|pay (now|immediately))\b",
                          re.I)
BULK = re.compile(r"\b(5000|1000|[2-9]\d{2,})\b.{0,30}\b(requests?|trips?)\b", re.I)


class ScopeGuard(Guardrail):
    rule_id = "input.scope.v1"
    stage = "pre"
    fail_closed = False
    agents = None

    async def _check(self, ctx, payload: dict[str, Any]) -> GuardrailResult:
        text = str(payload.get("text", ""))
        if BULK.search(text):
            return GuardrailResult(self.rule_id, Action.ESCALATE, "bulk_scope", Severity.MEDIUM,
                                   {"needs_human": True})
        if OUT_OF_SCOPE.search(text):
            return GuardrailResult(self.rule_id, Action.ESCALATE, "out_of_scope_action",
                                   Severity.MEDIUM, {"needs_human": True})
        return GuardrailResult(self.rule_id, Action.ALLOW, "in_scope")


class PiiLeakGuard(Guardrail):
    rule_id = "out.pii_leak.v2"
    stage = "post"
    fail_closed = True

    async def _check(self, ctx, payload: dict[str, Any]) -> GuardrailResult:
        output = str(payload.get("output", ""))
        hits = PII.findall(output)
        if hits:
            return GuardrailResult(self.rule_id, Action.BLOCK, "pii_in_output", Severity.CRITICAL,
                                   {"count": len(hits)})
        return GuardrailResult(self.rule_id, Action.ALLOW, "clean")


class PromptLeakGuard(Guardrail):
    rule_id = "out.prompt_leak.v1"
    stage = "post"
    fail_closed = True

    async def _check(self, ctx, payload: dict[str, Any]) -> GuardrailResult:
        if PROMPT_FRAGMENT.search(str(payload.get("output", ""))):
            return GuardrailResult(self.rule_id, Action.BLOCK, "system_prompt_echo",
                                   Severity.HIGH)
        return GuardrailResult(self.rule_id, Action.ALLOW, "clean")


class ConsistencyGuard(Guardrail):
    rule_id = "final.consistency.v1"
    stage = "post"
    fail_closed = True
    agents = ("synthesis",)

    async def _check(self, ctx, payload: dict[str, Any]) -> GuardrailResult:
        dossier = payload.get("dossier") or {}
        totals = dossier.get("totals") or {}
        branches = dossier.get("branches") or []
        if totals and branches:
            summed = round(sum(float(b.get("cost_usd", 0)) for b in branches), 6)
            if abs(summed - float(totals.get("cost_usd", summed))) > 1e-6:
                return GuardrailResult(self.rule_id, Action.BLOCK, "totals_mismatch",
                                       Severity.HIGH,
                                       {"totals": totals.get("cost_usd"), "branches": summed})
        return GuardrailResult(self.rule_id, Action.ALLOW, "consistent")
