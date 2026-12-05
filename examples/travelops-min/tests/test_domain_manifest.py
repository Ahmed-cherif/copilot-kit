import json
import pathlib

import pytest
from pydantic import ValidationError

from app.domain.manifest import Domain, load_domain, validate_all

DOMAINS = pathlib.Path(__file__).resolve().parents[1] / "domains"


def test_all_shipped_domains_validate():
    domains = validate_all(DOMAINS)
    assert set(domains) == {"travel", "it_access", "procurement"}
    for d in domains.values():
        assert d.required_slots()
        assert any(a.mandatory for a in d.agents)


def test_travel_plan_picks_conditional_agents():
    travel = load_domain(DOMAINS / "travel.json")
    present = {"purpose", "destination", "start_date", "end_date", "origin",
               "cost_centre", "traveller_id", "budget_ceiling"}
    plan = travel.plans_for(present, {"risk_level": "low"})
    names = {p["agent"] for p in plan}
    assert {"policy", "budget", "flights", "hotel", "visa", "itinerary", "expense"} <= names
    assert "risk" in names                          # requires destination, which is present
    assert abs(sum(p["share"] for p in plan) - 1.0) < 0.01


def test_optional_agent_needs_its_trigger():
    travel = load_domain(DOMAINS / "travel.json")
    plan = travel.plans_for({"purpose"}, {})
    names = {p["agent"] for p in plan}
    assert names == {"policy", "budget", "flights", "hotel"}   # mandatory only


def test_approval_chain_follows_amounts_and_flags():
    travel = load_domain(DOMAINS / "travel.json")
    assert travel.chain_for(2_500, {}) == ["manager"]
    assert travel.chain_for(25_000, {}) == ["manager", "finance"]
    assert travel.chain_for(25_000, {"risk_high": True}) == ["manager", "finance", "security"]


def test_domain_without_purpose_is_rejected():
    bad = json.loads((DOMAINS / "travel.json").read_text())
    bad["slots"] = [s for s in bad["slots"] if s["name"] != "purpose"]
    with pytest.raises(ValidationError):
        Domain(**bad)


def test_agent_requiring_unknown_slot_is_rejected():
    bad = json.loads((DOMAINS / "travel.json").read_text())
    bad["agents"][0]["requires"] = ["nonexistent_slot"]
    with pytest.raises(ValidationError):
        Domain(**bad)


def test_duplicate_slot_is_rejected():
    bad = json.loads((DOMAINS / "travel.json").read_text())
    bad["slots"].append(dict(bad["slots"][0]))
    with pytest.raises(ValidationError):
        Domain(**bad)


def test_money_threshold_without_money_slot_is_rejected():
    bad = json.loads((DOMAINS / "it_access.json").read_text())
    bad["approval_chain"] = [{"role": "finance", "above_tnd": 1000}]
    with pytest.raises(ValidationError):
        Domain(**bad)


def test_add_a_domain_is_one_file():
    """The whole claim of §37: a new use case is a JSON file, not a fork."""
    spec = {
        "id": "hr_leave", "name": "Leave request",
        "slots": [{"name": "justification", "type": "string", "question": "reason"},
                  {"name": "start_date", "type": "date", "question": "from"},
                  {"name": "end_date", "type": "date", "question": "to"},
                  {"name": "employee_id", "type": "user", "question": "who"}],
        "agents": [{"name": "policy", "purpose": "leave policy", "mandatory": True},
                   {"name": "balance", "purpose": "balance check", "mandatory": True,
                    "tools": ["hr.balance"]},
                   {"name": "coverage", "purpose": "team coverage", "requires": ["start_date"],
                    "weight": 0.7}],
        "policies": [{"package": "travelops.intake", "point": "intake"}],
        "approval_chain": [{"role": "manager"}],
    }
    d = Domain(**spec)
    assert d.plans_for({"justification", "start_date", "end_date", "employee_id"}, {})
    assert d.chain_for(0, {}) == ["manager"]
