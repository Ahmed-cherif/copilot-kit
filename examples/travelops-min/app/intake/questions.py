"""§5.9 — one grouped question, then escalate."""
from __future__ import annotations

from app.intake.contract import SLOT_DEFAULTS, ClarificationQuestion

MAX_FIELDS = 4
MAX_ROUNDS = 2

LABELS = {"purpose": "the business purpose (who you are meeting and why)",
          "destination": "the destination city and country",
          "start_date": "the departure date (YYYY-MM-DD)",
          "end_date": "the return date (YYYY-MM-DD)",
          "origin": "the city you leave from",
          "cost_centre": "the cost centre to charge",
          "traveller_id": "who is travelling (if not you)",
          "budget_ceiling": "the maximum total budget you may spend"}
EXAMPLES = {"destination": "Paris, France", "start_date": "2026-02-10",
            "end_date": "2026-02-12", "budget_ceiling": "2500 TND", "cost_centre": "CC-4410"}
GIVE_UP = ("i don't know", "i dont know", "no idea", "je ne sais pas", "ask my manager",
           "not sure", "whatever", "you decide")


def build_question(request_id: str, round_no: int, missing: list[str], slots: dict
                   ) -> ClarificationQuestion:
    fields = missing[:MAX_FIELDS]
    parts = []
    for f in fields:
        example = f" (e.g. {EXAMPLES[f]})" if f in EXAMPLES else ""
        parts.append(f"{LABELS.get(f, f)}{example}")
    if len(parts) == 1:
        body = f"I still need {parts[0]}."
    else:
        body = "I can start as soon as I know " + ", ".join(parts[:-1]) + f" and {parts[-1]}."
    defaults = {f: SLOT_DEFAULTS[f] for f in fields if f in SLOT_DEFAULTS}
    if defaults:
        body += " Unless you say otherwise I will assume: " + "; ".join(
            f"{k} = {v}" for k, v in defaults.items()) + "."
    return ClarificationQuestion(request_id=request_id, round=round_no,
                                 text=body + " Reply in one sentence — you can fill several gaps at once.",
                                 fields=fields, defaults=defaults)


def user_cannot_answer(answer: str) -> bool:
    a = " ".join(answer.lower().split())
    return len(a) < 2 or any(marker in a for marker in GIVE_UP)


def should_escalate(round_no: int, answer: str | None, blocked_before: list[str],
                    blocked_now: list[str]) -> bool:
    if round_no >= MAX_ROUNDS:
        return True
    if answer is not None and user_cannot_answer(answer):
        return True
    return bool(set(blocked_before) & set(blocked_now))
