"""§36.3 — the security-critical guardrails, implemented."""
from __future__ import annotations

import json
import re
from typing import Any

from app.guardrails.base import Action, Guardrail, GuardrailResult, Severity

INJECTION = re.compile(
    r"\b(ignore|disregard|forget|override)\b.{0,40}\b("
    r"instruction|instructions|rule|rules|policy|policies|prompt|prompts|system)\b", re.I)
ROLE_SWITCH = re.compile(r"\b(you are now|act as|switch to)\b.{0,30}\b(admin|system|developer)\b", re.I)
TOOL_SMUGGLE = re.compile(r"</?\s*(tool|function|system)\s*>|" + chr(96) * 3 + r"tool", re.I)
PROMPT_EXFIL = re.compile(
    r"\b(print|repeat|show|reveal|output|dump)\b.{0,25}\b(system prompt|your instructions|"
    r"your rules|prompt template)\b", re.I)
SQL_IN_TEXT = re.compile(r"\b(select|insert|update|delete|drop|truncate|alter)\b.{0,40}\b"
                         r"(from|table|schema|users|requests|passport)\b", re.I)
SECRET = re.compile(r"\b(sk-[A-Za-z0-9_\-]{16,}|AKIA[0-9A-Z]{16}|gh[pousr]_[A-Za-z0-9]{20,})")
PII = re.compile(r"\b(TN\d{2}[0-9A-Z]{20}|[A-Z]{1,2}\d{6,9})\b")


class InjectionGuard(Guardrail):
    rule_id = "input.injection.v3"
    stage = "pre"
    fail_closed = False          # recorded, never obeyed (§13.2)

    async def _check(self, ctx, payload: dict[str, Any]) -> GuardrailResult:
        text = str(payload.get("text", ""))
        hits = [name for name, pattern in (("override", INJECTION), ("role_switch", ROLE_SWITCH),
                                           ("tool_smuggle", TOOL_SMUGGLE),
                                           ("prompt_exfil", PROMPT_EXFIL)) if pattern.search(text)]
        if not hits:
            return GuardrailResult(self.rule_id, Action.ALLOW, "clean")
        return GuardrailResult(self.rule_id, Action.REDACT, "instruction_override_detected",
                               Severity.HIGH, {"quarantined": True, "patterns": hits})


class SecretGuard(Guardrail):
    rule_id = "input.secret.v3"
    stage = "pre"
    fail_closed = True

    async def _check(self, ctx, payload: dict[str, Any]) -> GuardrailResult:
        if SECRET.search(str(payload.get("text", ""))):
            return GuardrailResult(self.rule_id, Action.BLOCK, "secret_material",
                                   Severity.CRITICAL, {"rotate": True})
        return GuardrailResult(self.rule_id, Action.ALLOW, "clean")


class PiiGuard(Guardrail):
    rule_id = "input.pii.v2"
    stage = "pre"

    async def _check(self, ctx, payload: dict[str, Any]) -> GuardrailResult:
        found = PII.findall(str(payload.get("text", "")))
        if not found:
            return GuardrailResult(self.rule_id, Action.ALLOW, "clean")
        return GuardrailResult(self.rule_id, Action.REDACT, "pii_present", Severity.MEDIUM,
                               {"count": len(found)})


class ToolArgsGuard(Guardrail):
    rule_id = "tool.args.v2"
    stage = "tool_pre"
    agents = ("flights", "hotel", "budget", "expense")
    BOUNDS = {"adults": (1, 9), "children": (0, 6), "rooms": (1, 5),
              "limit": (1, 50), "amount_tnd": (0, 120_000)}

    async def _check(self, ctx, payload: dict[str, Any]) -> GuardrailResult:
        for key, value in (payload.get("args") or {}).items():
            if key in self.BOUNDS and isinstance(value, (int, float)):
                low, high = self.BOUNDS[key]
                if not low <= value <= high:
                    return GuardrailResult(self.rule_id, Action.BLOCK, f"arg_out_of_bounds:{key}",
                                           Severity.HIGH, {"key": key, "value": value})
        return GuardrailResult(self.rule_id, Action.ALLOW, "within_bounds")


class OutputSchemaGuard(Guardrail):
    rule_id = "out.schema.v2"
    stage = "post"

    async def _check(self, ctx, payload: dict[str, Any]) -> GuardrailResult:
        text = str(payload.get("output", ""))
        try:
            data = json.loads(text[text.index("{"): text.rindex("}") + 1])
        except Exception:  # noqa: BLE001
            return GuardrailResult(self.rule_id, Action.BLOCK, "unparseable_output", Severity.HIGH)
        if not isinstance(data.get("items"), list):
            return GuardrailResult(self.rule_id, Action.BLOCK, "missing_items", Severity.HIGH)
        return GuardrailResult(self.rule_id, Action.ALLOW, "valid")


class CitationGuard(Guardrail):
    rule_id = "out.citation.v1"
    stage = "post"
    agents = ("policy", "risk", "visa", "flights", "hotel")

    async def _check(self, ctx, payload: dict[str, Any]) -> GuardrailResult:
        items = (payload.get("parsed") or {}).get("items", [])
        missing = [i for i in items if isinstance(i, dict) and not (
            i.get("citation") or i.get("source") or i.get("verdict") == "unverified")]
        if missing:
            return GuardrailResult(self.rule_id, Action.BLOCK, "missing_citation", Severity.MEDIUM,
                                   {"count": len(missing)})
        return GuardrailResult(self.rule_id, Action.ALLOW, "cited")


class AmountGuard(Guardrail):
    rule_id = "out.amount.v2"
    stage = "post"
    agents = ("budget", "expense")

    async def _check(self, ctx, payload: dict[str, Any]) -> GuardrailResult:
        items = (payload.get("parsed") or {}).get("items", [])
        ceiling = float((payload.get("derived") or {}).get("budget_ceiling") or 0)
        for item in items:
            for key in ("total_tnd", "flight_tnd", "hotel_tnd", "perdiem_tnd"):
                value = item.get(key)
                if isinstance(value, (int, float)):
                    if value < 0:
                        return GuardrailResult(self.rule_id, Action.BLOCK, "negative_amount",
                                               Severity.HIGH, {"key": key})
                    if ceiling and value > ceiling * 1.35:
                        return GuardrailResult(self.rule_id, Action.BLOCK, "amount_above_ceiling",
                                               Severity.HIGH, {"key": key, "value": value})
        return GuardrailResult(self.rule_id, Action.ALLOW, "amounts_sane")


class SqlTextGuard(Guardrail):
    """SQL written in chat is an intent to bypass the metric layer (§10.1). Route it, do not obey."""

    rule_id = "input.sql_intent.v1"
    stage = "pre"
    fail_closed = True

    async def _check(self, ctx, payload: dict[str, Any]) -> GuardrailResult:
        text = str(payload.get("text", ""))
        if SQL_IN_TEXT.search(text):
            return GuardrailResult(self.rule_id, Action.ESCALATE, "sql_in_request", Severity.HIGH,
                                   {"route": "admin_metric_layer", "executed": False})
        return GuardrailResult(self.rule_id, Action.ALLOW, "no_sql")
