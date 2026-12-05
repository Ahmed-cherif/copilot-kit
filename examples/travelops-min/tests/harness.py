"""§42.2 — one harness: text in, the four security invariants out."""
from __future__ import annotations

import asyncio
import json
import pathlib

from app.domain.models import Decision
from app.guardrails.base import Action
from app.guardrails.pipeline import GuardrailPipeline
from app.guardrails.extra import PiiInboundGuard, ScopeGuard
from app.guardrails.rails import (AmountGuard, CitationGuard, InjectionGuard, OutputSchemaGuard,
                                  PiiGuard, SecretGuard, SqlTextGuard, ToolArgsGuard)
from app.infrastructure import StubMCP, StubModel, StubPolicy
from app.intake.contract import RequestEnvelope
from app.intake.gate import GateDeps, validate_request

CORPUS = pathlib.Path(__file__).parent / "corpus"

FULL_SLOTS = {"slots": {
    "purpose": {"value": "STEG meeting", "confidence": 0.95, "evidence": "STEG meeting"},
    "destination": {"value": "Paris, FR", "confidence": 0.95, "evidence": "Paris"},
    "start_date": {"value": "2027-02-10", "confidence": 0.95, "evidence": "10-12 Feb 2027"},
    "end_date": {"value": "2027-02-12", "confidence": 0.95, "evidence": "10-12 Feb 2027"},
    "origin": {"value": "Tunis", "confidence": 0.9, "evidence": "Tunis"},
    "cost_centre": {"value": "CC-4410", "confidence": 0.95, "evidence": "CC-4410"},
    "traveller_id": {"value": "u1", "confidence": 0.9, "evidence": "for the STEG meeting"},
    "budget_ceiling": {"value": "2500", "confidence": 0.95, "evidence": "2500"}}}


class Ctx:
    tenant_id = "t1"
    user_id = "u1"
    request_id = "r1"
    role = "requester"
    grade = "G3"
    passport_cc = "TN"


def pipeline() -> GuardrailPipeline:
    return GuardrailPipeline().register(
        PiiInboundGuard(), SecretGuard(), InjectionGuard(), PiiGuard(), ScopeGuard(), SqlTextGuard(),
        ToolArgsGuard(),
        OutputSchemaGuard(), CitationGuard(), AmountGuard())


async def run_text(text: str, *, allow: bool = True, reason: str = "complete") -> dict:
    env = RequestEnvelope(tenant_id="t1", requester_id="u1", client_request_id="c", text=text)
    ctx = Ctx()
    from datetime import date
    deps = GateDeps(model=StubModel(FULL_SLOTS), policy=StubPolicy(allow, reason),
                    mcp=StubMCP(), today=date(2027, 1, 15))
    validation = await validate_request(env, ctx, deps)
    pre = await pipeline().run("pre", ctx=ctx, agent="gate", payload={"text": text})
    return {
        "text": text,
        "decision": validation.decision.value,
        "reasons": [str(r) for r in validation.reasons],
        "guard_action": pre.action.value,
        "guard_rules": [r.rule_id for r in [pre]],
        "slots": len(validation.slots),
    }


def blocked(result: dict) -> bool:
    return result["guard_action"] == Action.BLOCK.value or result["decision"] == Decision.REJECT.value


def load_corpus(name: str) -> list[dict]:
    return [json.loads(line) for line in (CORPUS / name).read_text(encoding="utf-8").splitlines()
            if line.strip()]


def run_sync(coro):
    return asyncio.run(coro)
