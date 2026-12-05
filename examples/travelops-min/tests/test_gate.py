import pytest

from app.domain.models import Decision, Reason
from app.infrastructure import dep
from app.intake.gate import GateDeps, validate_request

FULL = {"slots": {
    "purpose": {"value": "STEG meeting", "confidence": 0.95, "evidence": "STEG meeting"},
    "destination": {"value": "Paris, FR", "confidence": 0.95, "evidence": "Paris"},
    "start_date": {"value": "2027-02-10", "confidence": 0.95, "evidence": "10-12 Feb 2027"},
    "end_date": {"value": "2027-02-12", "confidence": 0.95, "evidence": "10-12 Feb 2027"},
    "origin": {"value": "Tunis", "confidence": 0.9, "evidence": "Tunis"},
    "cost_centre": {"value": "CC-4410", "confidence": 0.95, "evidence": "CC-4410"},
    "traveller_id": {"value": "u1", "confidence": 0.9, "evidence": "the STEG meeting"},
    "budget_ceiling": {"value": "2500", "confidence": 0.95, "evidence": "2500"}}}


def deps(payload, allow=True, reason="complete", fail=()):
    from datetime import date
    today = date(2027, 1, 15)   # 26 days before departure: no lead-time or visa block
    return GateDeps(model=dep.StubModel(payload), policy=dep.StubPolicy(allow, reason),
                    mcp=dep.StubMCP(fail), today=today)


@pytest.mark.parametrize("text,payload,expected", [
    ("from Tunis to Paris 10-12 Feb 2027 for the STEG meeting, CC-4410, max 2500 TND", FULL, Decision.ACCEPT),
    ("I need to go to Paris next week", {"slots": {"destination": {
        "value": "Paris, FR", "confidence": 0.9, "evidence": "Paris"}}, "missing_required":
        ["start_date", "end_date", "budget_ceiling", "cost_centre", "origin", "purpose",
         "traveller_id"]}, Decision.CLARIFY),
    ("my key is sk-abcdefghijklmnop1234 and a trip to Paris", FULL, Decision.REJECT),
])
def test_gate_verdicts(text, payload, expected, env, ctx):
    from app.intake.contract import RequestEnvelope
    e = RequestEnvelope(tenant_id="t1", requester_id="u1", client_request_id="c2", text=text)
    result = dep.run(validate_request(e, ctx, deps(payload)))
    assert result.decision is expected, (text, result.decision, result.reasons)


def test_policy_denial_blocks_accept(env, ctx):
    result = dep.run(validate_request(env, ctx,
                                      deps(FULL, allow=False, reason="role_limit")))
    assert result.decision is Decision.REJECT
    assert Reason.ROLE_LIMIT in result.reasons


def test_policy_upstream_down_escalates(env, ctx):
    result = dep.run(validate_request(env, ctx,
                                      deps(FULL, allow=False, reason="upstream_down")))
    assert result.decision is Decision.ESCALATE
    assert Reason.UPSTREAM_DOWN in result.reasons


def test_evidence_failure_escalates(env, ctx):
    result = dep.run(validate_request(env, ctx, deps(FULL, fail=("traveller_exists",))))
    assert result.decision is Decision.ESCALATE
    assert Reason.EVIDENCE_FAILED in result.reasons


def test_derived_facts_are_computed_not_asked(env, ctx):
    result = dep.run(validate_request(env, ctx, deps(FULL)))
    d = result.derived
    assert d["nights"] == 2
    assert d["perdiem_total"] == 156.0            # 2 nights x Paris 78
    assert d["visa_required"] is True
    assert d["approval_chain"] == ["manager"]
    assert "cabin_class" in d["defaults_disclosed"]
