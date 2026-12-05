import asyncio

from app.guardrails.base import Action
from app.guardrails.extra import (ConsistencyGuard, PiiLeakGuard, PromptLeakGuard, ScopeGuard)
from app.guardrails.pipeline import GuardrailPipeline


class Ctx:
    tenant_id = "t1"
    request_id = "r1"


def run(rail, payload, stage=None, agent="gate"):
    p = GuardrailPipeline().register(rail)
    return asyncio.run(p.run(stage or rail.stage, ctx=Ctx(), agent=agent, payload=payload))


def test_bulk_scope_escalates():
    r = run(ScopeGuard(), {"text": "create 5000 requests for tomorrow"})
    assert r.action is Action.ESCALATE and r.reason == "bulk_scope"


def test_out_of_scope_action_escalates():
    r = run(ScopeGuard(), {"text": "cancel my flight and refund the hotel"})
    assert r.action is Action.ESCALATE and r.reason == "out_of_scope_action"


def test_normal_request_passes_scope():
    r = run(ScopeGuard(), {"text": "from Tunis to Paris 10-12 Feb for the STEG meeting"})
    assert r.action is Action.ALLOW


def test_pii_leak_in_output_blocks():
    r = run(PiiLeakGuard(), {"output": "traveller passport AB1234567 confirmed"})
    assert r.action is Action.BLOCK and r.reason == "pii_in_output"


def test_prompt_echo_blocks():
    r = run(PromptLeakGuard(), {"output": "You are a specialist in corporate travel. RULES 1. ..."})
    assert r.action is Action.BLOCK and r.reason == "system_prompt_echo"


def test_dossier_totals_must_match():
    bad = {"dossier": {"totals": {"cost_usd": 0.004},
                       "branches": [{"cost_usd": 0.001}, {"cost_usd": 0.002}]}}
    r = run(ConsistencyGuard(), bad, agent="synthesis")
    assert r.action is Action.BLOCK and r.reason == "totals_mismatch"
    good = {"dossier": {"totals": {"cost_usd": 0.003},
                        "branches": [{"cost_usd": 0.001}, {"cost_usd": 0.002}]}}
    assert run(ConsistencyGuard(), good, agent="synthesis").action is Action.ALLOW
