"""Clarification loop, escalation packet and the admin text-command interface."""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from enum import Enum
from typing import Any

from app.intake.contract import QUESTION_TEMPLATES, RequestEnvelope, ValidationResult


class ClarificationState(str, Enum):
    awaiting_user = "awaiting_user"
    awaiting_admin = "awaiting_admin"
    ready = "ready"
    rejected = "rejected"
    expired = "expired"


@dataclass
class Clarification:
    request_id: str
    state: ClarificationState = ClarificationState.awaiting_user
    round: int = 0
    questions: list[str] = field(default_factory=list)
    answers: dict[str, str] = field(default_factory=dict)
    assumptions: list[str] = field(default_factory=list)
    packet: dict[str, Any] | None = None
    expires_at: datetime | None = None

    def to_row(self, request_id: str) -> dict[str, Any]:
        return {
            "request_id": request_id,
            "round": self.round,
            "question": self.questions[-1] if self.questions else "",
            "answer": json.dumps(self.answers),
            "state": self.state.value,
            "expires_at": self.expires_at,
        }


def next_question(result: ValidationResult, clarification: Clarification,
                  max_rounds: int = 2) -> str | None:
    """One grouped question per round. Never ask for an answered field."""
    if clarification.round >= max_rounds:
        return None
    missing = [m for m in result.missing if m not in clarification.answers]
    if not missing:
        return None
    head = missing[0]
    template = QUESTION_TEMPLATES.get(head)
    if template is None:
        return f"Please provide: {', '.join(missing)}."
    others = [m for m in missing[1:]]
    extra = f" (also useful: {', '.join(others)})" if others else ""
    return (
        f"{template['question']}{extra}\n"
        f"  example: {template['example']}\n"
        f"  reply \"use defaults\" to accept the default, or \"I don't know\" to hand this to an admin."
    )


def record_answer(clarification: Clarification, answer: str,
                  result: ValidationResult) -> ValidationResult:
    """Apply a user answer. 'use defaults' accepts the disclosed default and records it."""
    answer = (answer or "").strip()
    if answer.lower() in {"use defaults", "default", "use default"}:
        for name in result.missing:
            if name in clarification.answers:
                continue
            default = {"budget_usd": "5", "deadline": "24h"}.get(name, "")
            if default:
                clarification.answers[name] = default
                clarification.assumptions.append(f"{name}=default:{default}")
    elif answer.lower() in {"i don't know", "idk", "unknown", "ask admin"}:
        clarification.state = ClarificationState.awaiting_admin
        return result
    else:
        head = result.missing[0] if result.missing else "goal"
        clarification.answers[head] = answer
    clarification.round += 1
    still_missing = [m for m in result.missing if m not in clarification.answers]
    result.missing = still_missing
    result.completeness = 1.0 - len(still_missing) / max(1, len(result.missing) + len(still_missing))
    if not still_missing:
        clarification.state = ClarificationState.ready
        result.decision = result.decision.__class__.accept
        result.reasons = list(result.reasons) + ["clarified"]
    return result


def escalation_packet(request_id: str, env: RequestEnvelope, result: ValidationResult,
                      clarification: Clarification) -> dict[str, Any]:
    """The compact packet an admin receives when the user cannot answer."""
    return {
        "request_id": request_id,
        "text": env.safe_text()[:2000],
        "understood": {k: v.value for k, v in result.slots.items() if v.value is not None},
        "missing": result.missing,
        "questions_asked": clarification.questions,
        "answers": clarification.answers,
        "risks": [f.code for f in result.findings] + result.reasons,
        "suggested_action": "supply the missing fields, approve the defaults, or reject with a reason",
        "created_at": datetime.utcnow().isoformat(),
    }


# ---------------------------------------------------------------- admin commands

ALLOWED_INTENTS = (
    "kpi.query",
    "inspect",
    "change_validation_scope",
    "approve",
    "reject",
    "assign",
)

INTENT_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("kpi.query", re.compile(r"\b(how many|how much|what is the|kpi|cost by|sla|queue)\b", re.I)),
    ("inspect", re.compile(r"\b(what is blocking|why is|status of|show request)\b", re.I)),
    ("change_validation_scope", re.compile(r"\b(validate only|only validate|change validation)\b", re.I)),
    ("approve", re.compile(r"\b(approve|accept|resume)\b", re.I)),
    ("reject", re.compile(r"\b(reject|close|deny)\b", re.I)),
    ("assign", re.compile(r"\b(assign|route|escalate to)\b", re.I)),
)

DESTRUCTIVE = {"approve", "reject", "change_validation_scope", "assign"}


def parse_intent(text: str) -> str | None:
    for intent, pattern in INTENT_PATTERNS:
        if pattern.search(text or ""):
            return intent
    return None


def extract_target(text: str) -> str | None:
    match = re.search(r"\b(?:req|request)[-_ ]?([0-9a-f]{8,36})\b", text or "", re.I)
    return match.group(1) if match else None


def needs_confirmation(intent: str, text: str) -> bool:
    return intent in DESTRUCTIVE and not (text or "").strip().lower().endswith("confirm")


@dataclass
class AdminCommandResult:
    intent: str | None
    outcome: str
    detail: dict[str, Any] = field(default_factory=dict)


async def handle_admin_command(text: str, ctx: Any, deps: dict[str, Any]) -> AdminCommandResult:
    """Map an admin's words to an allowlisted action. Unknown intents get a menu."""
    intent = parse_intent(text)
    if intent is None:
        return AdminCommandResult(None, "unknown_intent", {"allowed": list(ALLOWED_INTENTS)})
    if needs_confirmation(intent, text):
        return AdminCommandResult(intent, "confirm_required",
                                  {"prompt": f"type '{text.strip()} confirm' to apply"})
    if intent == "kpi.query":
        answer = await deps["kpis"].answer(text, ctx)
        return AdminCommandResult(intent, "ok", {"answer": answer})
    if intent == "inspect":
        target = extract_target(text)
        packet = await deps["intake"].inspect(target, ctx)
        return AdminCommandResult(intent, "ok", {"packet": packet})
    if intent == "change_validation_scope":
        scope = re.search(r"only\s+([a-z_,\s]+)", text, re.I)
        fields = [f.strip() for f in scope.group(1).split(",")] if scope else []
        await deps["intake"].change_scope(ctx, fields, expires_hours=24)
        return AdminCommandResult(intent, "ok", {"scope": fields, "expires_hours": 24})
    if intent == "approve":
        target = extract_target(text)
        await deps["intake"].approve(target, ctx)
        return AdminCommandResult(intent, "ok", {"approved": target})
    if intent == "reject":
        target = extract_target(text)
        reason = re.search(r"because\s+(.+)$", text, re.I)
        await deps["intake"].reject(target, ctx, reason.group(1) if reason else "unspecified")
        return AdminCommandResult(intent, "ok", {"rejected": target})
    await deps["intake"].assign(extract_target(text), ctx)
    return AdminCommandResult(intent, "ok", {"assigned": extract_target(text)})
