"""End-to-end demo with no services: text -> gate -> plan -> parallel branches -> dossier.

    python -m demo.run "from Tunis to Paris 10-12 Feb 2027 for the STEG meeting, CC-4410, 2500 TND"

It uses the real gate, the real planner, the real synthesiser and the real verifier. Only the model
and the outside world are stubbed — which is the honest boundary of a demo.
"""
from __future__ import annotations

import asyncio
import json
import sys

from demo.slots import extract
from app.domain.rules import evaluate_rules
from app.guardrails.extra import ScopeGuard
from app.guardrails.pipeline import GuardrailPipeline
from app.gateway_stub import StubGateway
from app.infrastructure import StubMCP, StubModel, StubPolicy
from app.intake.contract import GateContext, RequestEnvelope
from app.intake.gate import GateDeps, validate_request
from app.orchestrator.planner import plan_tasks
from app.orchestrator.synthesis import Synthesiser

SAMPLE = ("from Tunis to Paris 10-12 Feb 2027 for the STEG meeting, CC-4410, max 2500 TND")

CITATIONS = {
    "policy": "https://policy.internal/travel#R1",
    "flights": "https://supplier.example/quote/8891",
    "hotel": "https://supplier.example/hotel/441",
    "risk": "https://advisory.example/FR",
    "visa": "https://visa.example/TN-FR",
}


async def run(text: str) -> dict:
    ctx = GateContext(tenant_id="acme-bank", user_id="u-1001", role="requester",
                      grade="G4", passport_cc="TN")
    env = RequestEnvelope(tenant_id="acme-bank", requester_id="u-1001",
                          client_request_id="demo-1", text=text)
    from datetime import date
    validation = await validate_request(env, ctx, GateDeps(
        model=StubModel(extract(text)), policy=StubPolicy(), mcp=StubMCP(),
        today=date(2027, 1, 15)))

    guard = await GuardrailPipeline().register(ScopeGuard()).run(
        "pre", ctx=ctx, agent="gate", payload={"text": text})

    out: dict = {
        "input": text,
        "guardrail": {"action": guard.action.value, "reason": guard.reason},
        "gate": {"decision": validation.decision.value,
                 "completeness": validation.completeness,
                 "reasons": [str(r) for r in validation.reasons],
                 "missing": validation.missing},
        "derived": validation.derived,
    }
    if validation.decision.value != "accept":
        out["question"] = build_question(validation)
        return out

    slots = {k: s.value for k, s in validation.slots.items() if s.value is not None}
    budget = 0.08
    plan = plan_tasks(slots, validation.derived, budget)
    out["plan"] = [{"agent": t["agent"], "share": round(t["budget_usd"] / budget, 3),
                    "timeout_s": t["timeout_s"]} for t in plan]

    gateway = StubGateway()
    artifacts = await asyncio.gather(*[
        gateway.run_branch(task["agent"], slots, task["budget_usd"],
                           CITATIONS.get(task["agent"], "https://docs.example/ref"))
        for task in plan])

    dossier = Synthesiser().compose(slots=slots, derived=validation.derived,
                                   artifacts=list(artifacts))
    report = Synthesiser().verify(list(artifacts), {"decision": "accept"})
    out["branches"] = [{"agent": a["agent"], "status": a["status"], "items": len(a["artifacts"]),
                        "cost_usd": a["cost_usd"], "latency_ms": a["latency_ms"]}
                       for a in artifacts]
    out["dossier"] = {"headline": dossier["headline"],
                      "totals": dossier["totals"],
                      "degraded_branches": dossier["degraded_branches"],
                      "sections": {k: len(v) for k, v in dossier["sections"].items()}}
    out["verify"] = report
    out["usage"] = {"cost_usd": dossier["totals"]["cost_usd"],
                    "branches": len(artifacts)}
    return out


def build_question(validation) -> dict:
    from app.intake.questions import build_question as bq
    q = bq("demo-1", 1, validation.missing, validation.slots)
    return {"text": q.text, "fields": q.fields, "defaults": q.defaults}


def main() -> None:
    text = " ".join(sys.argv[1:]) or SAMPLE
    result = asyncio.run(run(text))
    print(json.dumps(result, indent=2, default=str))


if __name__ == "__main__":
    main()
