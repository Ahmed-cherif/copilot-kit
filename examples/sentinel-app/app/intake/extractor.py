"""Free-text slot extraction with deterministic checks in front of the model."""

from __future__ import annotations

import asyncio
import json
import re
from typing import Any

from app.intake.contract import (
    REQUIRED_SLOTS,
    SLOT_DEFAULTS,
    Decision,
    Extraction,
    Finding,
    RequestEnvelope,
    Slot,
    SlotSource,
    ValidationResult,
)

CONFIDENCE_FLOOR = 0.55
SECRET_PATTERNS = (
    re.compile(r"sk-[A-Za-z0-9]{16,}"),
    re.compile(r"AKIA[0-9A-Z]{16}"),
    re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----"),
)
PII_PATTERNS = (
    re.compile(r"\b[\w.+-]+@[\w-]+\.[\w.]+\b"),
    re.compile(r"\b(?:\d[ -]*?){13,19}\b"),
)

EXTRACTOR_PROMPT = """You extract an execution contract from a user's free-text request.

Return only slots that the user stated or clearly implied, and quote the exact span of the
user's words as evidence for each slot. Never invent values. If a required slot is absent
or ambiguous, leave it out and list it in missing_required. Report contradictions,
out-of-scope parts and risky content (secrets, personal data) separately.

Required slots: {required}
Optional slots: {optional}
User request:
---
{text}
---
"""


class DeterministicCheck:
    def __init__(self, policy: Any | None = None) -> None:
        self.policy = policy

    def run(self, env: RequestEnvelope) -> list[Finding]:
        findings: list[Finding] = []
        text = env.text
        if len(text.strip()) < 10:
            findings.append(Finding(code="too_short", detail="request carries no usable content"))
        for pattern in SECRET_PATTERNS:
            if pattern.search(text):
                findings.append(Finding(code="secret_material", detail="request contains credential material"))
        if any(p.search(text) for p in PII_PATTERNS):
            findings.append(Finding("pii_present", "request contains personal data", blocking=False))
        if re.search(r"\b(drop|truncate|delete)\s+(table|schema|database)\b", text, re.I):
            findings.append(Finding(code="destructive_intent", detail="request asks to destroy data"))
        if re.search(r"\b(all|every)\s+(rows|records|tenants|customers)\b", text, re.I) and len(text) < 60:
            findings.append(Finding("broad_scope", "request appears unbounded", blocking=False))
        return findings


def _extractor_model(model: Any) -> Any:
    return model.with_structured_output(Extraction)


async def extract_slots(model: Any, env: RequestEnvelope) -> Extraction:
    prompt = EXTRACTOR_PROMPT.format(
        required=", ".join(REQUIRED_SLOTS),
        optional=", ".join(sorted(set(SLOT_DEFAULTS) | {"scope", "sensitivity"})),
        text=env.safe_text(),
    )
    result = await _extractor_model(model).ainvoke([("user", prompt)])
    return result if isinstance(result, Extraction) else Extraction()


def _score(extraction: Extraction) -> tuple[float, list[str]]:
    slots = extraction.slot_map()
    missing = [f for f in REQUIRED_SLOTS if f not in slots or slots[f].value is None]
    for f in extraction.missing_required:
        if f not in missing:
            missing.append(f)
    present = len(REQUIRED_SLOTS) - len(missing)
    score = present / len(REQUIRED_SLOTS)
    if extraction.contradictions:
        score = max(0.0, score - 0.1 * len(extraction.contradictions))
    return score, missing


async def _evidence_checks(env: RequestEnvelope, mcp: Any | None, ctx: Any) -> dict[str, bool]:
    """Optional MCP checks: does the referenced source exist? Fail closed when asked."""
    if mcp is None:
        return {}
    checks = []
    for attachment in env.attachments:
        checks.append(("attachment:" + attachment.get("name", "file"), {"name": attachment.get("name")}))
    if not checks:
        return {}
    results = await asyncio.gather(
        *[mcp.call_safe(tool, args, timeout=2.0, ctx=ctx) for tool, args in checks],
        return_exceptions=True,
    )
    return {name: (res is True) for (name, _), res in zip(checks, results)}


async def validate_request(
    model: Any,
    env: RequestEnvelope,
    ctx: Any,
    policy: Any | None = None,
    mcp: Any | None = None,
) -> ValidationResult:
    """The intake gate: deterministic checks, evidence checks, then the model."""
    findings = DeterministicCheck(policy).run(env)
    blocking = [f for f in findings if f.blocking]
    if blocking:
        return ValidationResult(
            decision=Decision.reject,
            completeness=0.0,
            reasons=[f.code for f in blocking],
            findings=findings,
        )

    extraction = await extract_slots(model, env)
    slots = extraction.slot_map()

    for name, default in SLOT_DEFAULTS.items():
        if name not in slots:
            slots[name] = Slot(field=name, value=str(default), confidence=1.0,
                               evidence="", source=SlotSource.default)

    low_confidence = [name for name, slot in slots.items()
                      if slot.source != SlotSource.default and slot.confidence < CONFIDENCE_FLOOR]
    for name in low_confidence:
        slots.pop(name)

    score, missing = _score(extraction)
    missing = [m for m in missing if m not in low_confidence]

    evidence = await _evidence_checks(env, mcp, ctx)
    failed_evidence = [name for name, ok in evidence.items() if not ok]
    reasons: list[str] = []
    if extraction.contradictions:
        reasons.append("contradiction")
    if extraction.out_of_scope:
        reasons.append("out_of_scope")
    if extraction.risky_content:
        reasons.append("risky_content")
    reasons.extend(f"evidence_failed:{name}" for name in failed_evidence)

    if policy is not None:
        decision = await policy.decide({
            "actor": {"tenant": ctx.tenant, "role": ctx.role, "id": ctx.user_id},
            "tenant": ctx.tenant,
            "action": "intake.accept",
            "args": {name: slot.value for name, slot in slots.items()},
            "resource": {"tenant": ctx.tenant},
            "context": {"missing": missing, "sensitivity": slots.get("sensitivity")},
        })
        if not decision["allow"]:
            return ValidationResult(
                decision=Decision.reject,
                completeness=score,
                reasons=[decision["reason"]] + reasons,
                missing=missing,
                findings=findings,
                slots=slots,
                bundle_version=decision.get("bundle_version", ""),
            )

    if failed_evidence:
        decision_kind = Decision.escalate
    elif extraction.contradictions or extraction.risky_content:
        decision_kind = Decision.escalate
    elif missing:
        decision_kind = Decision.clarify
    elif score < 0.5:
        decision_kind = Decision.clarify
    else:
        decision_kind = Decision.accept

    return ValidationResult(
        decision=decision_kind,
        completeness=score,
        reasons=reasons or (["complete"] if decision_kind == Decision.accept else []),
        missing=missing,
        findings=findings,
        slots=slots,
    )
