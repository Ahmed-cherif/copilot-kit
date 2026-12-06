"""Travel domain tests: pure functions, no network, no model."""

from __future__ import annotations

import sys
from datetime import date, timedelta
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.travel.contract import (
    ApprovalChain,
    Mission,
    mission_cost,
    mission_plan,
    validate_mission,
)


def _mission(**kwargs) -> Mission:
    defaults = dict(
        request_id="m1", purpose="customer onboarding", destination_country="TN",
        destination_city="TUN", departure_date=date.today() + timedelta(days=20),
        return_date=date.today() + timedelta(days=23), travellers=1,
        cost_centre="CC-4410", budget_amount=900.0, currency="TND", role="staff",
    )
    defaults.update(kwargs)
    return Mission(**defaults)


def test_valid_mission_passes():
    ok, problems = validate_mission(_mission())
    assert ok, problems


def test_missing_purpose_is_reported():
    ok, problems = validate_mission(_mission(purpose=""))
    assert not ok and any(p.startswith("missing:") for p in problems)


def test_invalid_date_range_is_rejected():
    ok, problems = validate_mission(
        _mission(departure_date=date.today() + timedelta(days=10),
                 return_date=date.today() + timedelta(days=2))
    )
    assert not ok and "invalid_date_range" in problems


def test_departure_in_past_is_rejected():
    ok, problems = validate_mission(
        _mission(departure_date=date.today() - timedelta(days=1),
                 return_date=date.today() + timedelta(days=2))
    )
    assert not ok and "departure_in_past" in problems


def test_short_passport_validity_is_rejected():
    ok, problems = validate_mission(
        _mission(passport_expiry=date.today() + timedelta(days=30))
    )
    assert not ok and "passport_validity_short" in problems


def test_currency_mismatch_inside_tunisia_is_rejected():
    ok, problems = validate_mission(_mission(currency="EUR"))
    assert not ok and "currency_mismatch" in problems


def test_approval_chain_escalates_with_amount():
    mission = _mission(budget_amount=4000.0)
    assert ApprovalChain.manager in mission.approval_chain
    assert ApprovalChain.finance in mission.approval_chain


def test_high_risk_requires_security():
    mission = _mission(risk_level="high", budget_amount=100.0)
    assert ApprovalChain.security in mission.approval_chain


def test_small_mission_goes_to_desk():
    mission = _mission(budget_amount=100.0)
    assert mission.approval_chain == [ApprovalChain.desk]


def test_class_of_service_follows_role_and_duration():
    assert _mission(role="staff", return_date=date.today() + timedelta(days=23)).class_of_service == "economy"
    assert _mission(role="executive", return_date=date.today() + timedelta(days=23)).class_of_service == "business"


def test_cost_breakdown_includes_per_diem():
    mission = _mission()
    cost = mission_cost(mission, flights=400.0, hotels=300.0, ground=50.0)
    assert cost["per_diem"] == mission.per_diem_cap * mission.nights
    assert cost["within_budget"] is True
    assert cost["variance"] > 0


def test_over_budget_is_detected():
    mission = _mission(budget_amount=100.0)
    cost = mission_cost(mission, flights=400.0, hotels=300.0, ground=50.0)
    assert cost["within_budget"] is False


def test_plan_fans_out_to_travel_specialists():
    agents = {task["agent"] for task in mission_plan(_mission())}
    assert {"policy", "visa", "risk", "search", "budget", "writer"} <= agents
