"""§5.10 — the gate: checks -> extraction -> rules -> evidence -> policy -> verdict."""
from __future__ import annotations

import time
from dataclasses import dataclass, field
from datetime import date

from app.domain.models import Decision, Reason
from app.domain.rules import evaluate_rules
from app.intake.checks import deterministic_checks
from app.intake.contract import (CONFIDENCE_FLOOR, REQUIRED_SLOTS, ValidationResult)
from app.intake.extractor import apply_defaults, extract


@dataclass
class GateDeps:
    model: object
    policy: object
    mcp: object | None = None
    memory_lines: list[str] = field(default_factory=list)
    today: date | None = None          # injected for deterministic tests (§14.1)


async def validate_request(env, ctx, deps: GateDeps) -> ValidationResult:
    started = time.monotonic()

    findings = deterministic_checks(env)
    blocking = [f for f in findings if f.blocking]
    if blocking:
        reasons = []
        for f in blocking:
            try:
                reasons.append(Reason(f.code))
            except ValueError:
                reasons.append(Reason.SECRET_MATERIAL)
        return ValidationResult(decision=Decision.REJECT, completeness=0.0, reasons=reasons,
                                findings=findings, latency_ms=_ms(started))

    extraction = await extract(deps.model, env, ctx, deps.memory_lines)
    slots, disclosed = apply_defaults(extraction)

    missing = [f for f in REQUIRED_SLOTS if not slots.get(f) or slots[f].value is None]
    low_conf = [f for f in slots if slots[f].source == "user"
                and slots[f].confidence < CONFIDENCE_FLOOR]
    for f in low_conf:
        slots.pop(f, None)
        if f not in missing:
            missing.append(f)
    completeness = round((len(REQUIRED_SLOTS) - len(missing)) / len(REQUIRED_SLOTS), 3)

    rules = evaluate_rules(slots, ctx, today=deps.today)
    reasons = list(rules.reasons)

    evidence_failures: list[str] = []
    if deps.mcp is not None:
        evidence_failures = await deps.mcp.check(slots, ctx)

    verdict = await deps.policy.decide({
        "action": "intake.accept", "tenant": ctx.tenant_id,
        "actor": {"id": ctx.user_id, "role": ctx.role, "tenant": ctx.tenant_id},
        "args": {k: v.value for k, v in slots.items() if v.value is not None},
    })
    if not verdict["allow"]:
        reason = Reason.UPSTREAM_DOWN
        try:
            reason = Reason(verdict["reason"])
        except ValueError:
            pass
        reject = reason not in {Reason.UPSTREAM_DOWN, Reason.RISK_HIGH}
        return ValidationResult(
            decision=Decision.REJECT if reject else Decision.ESCALATE, completeness=completeness,
            reasons=[reason] + reasons, missing=missing, findings=findings, slots=slots,
            latency_ms=_ms(started))

    if rules.blocking:
        decision, reasons = Decision.ESCALATE, reasons + [Reason.RISK_HIGH]
    elif evidence_failures:
        decision, reasons = Decision.ESCALATE, reasons + [Reason.EVIDENCE_FAILED]
    elif extraction.contradictions:
        decision = Decision.CLARIFY
        reasons.append(Reason.CONTRADICTION)
        missing = sorted(set(missing) | set(extraction.contradictions[:1]))
    elif extraction.risky_content:
        decision, reasons = Decision.ESCALATE, reasons + [Reason.RISKY_CONTENT]
    elif missing:
        decision = Decision.CLARIFY
        reasons.append(Reason.MISSING_REQUIRED if len(missing) > 2 else Reason.LOW_CONFIDENCE)
    elif completeness < 0.75:
        decision, reasons = Decision.CLARIFY, reasons + [Reason.LOW_CONFIDENCE]
    else:
        decision, reasons = Decision.ACCEPT, reasons + [Reason.COMPLETE]

    budget = float(slots["budget_ceiling"].value or 0) if slots.get("budget_ceiling") else 0.0
    derived = rules.as_derived(budget)
    derived["defaults_disclosed"] = disclosed
    derived["evidence_failed"] = evidence_failures

    return ValidationResult(decision=decision, completeness=completeness,
                            reasons=sorted(set(reasons), key=str), missing=missing,
                            findings=findings, slots=slots, derived=derived,
                            latency_ms=_ms(started))


def _ms(started: float) -> int:
    return int((time.monotonic() - started) * 1000)
