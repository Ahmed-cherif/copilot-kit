"""Travel and mission domain: contract, derived facts, and the planning fan-out.

The general gate in app/intake stays untouched. This module supplies the travel slot
vocabulary, the derived facts (risk level, approval chain, per-diem eligibility), and
the mission plan that the orchestrator fans out to the travel specialists.
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass, field
from datetime import date, datetime
from enum import Enum
from typing import Any

# Illustrative policy data. Every number here is a placeholder that the travel manager
# owns: the live tables live in `travel_policies` and are versioned.
PER_DIEM_CAPS = {
    "TN": 45, "FR": 65, "IT": 60, "DE": 60, "TR": 40, "GB": 60,
}
HOTEL_NIGHT_CAPS = {
    "TUN": 180, "SFX": 140, "DJE": 160, "TOE": 120,
    "PAR": 240, "IST": 200, "FRA": 230, "MIL": 220,
}
FINANCE_APPROVAL_CAP = 3000
DESK_APPROVAL_CAP = 800
CABIN_RULES = {
    ("short", "staff"): "economy",
    ("short", "manager"): "economy",
    ("short", "executive"): "premium_economy",
    ("long", "staff"): "economy",
    ("long", "manager"): "premium_economy",
    ("long", "executive"): "business",
}
HIGH_RISK_ADVISORY = {"high"}
LONG_HAUL_HOURS = 6


class ApprovalChain(str, Enum):
    desk = "travel_desk"
    manager = "travel_manager"
    finance = "finance"
    security = "security"


@dataclass
class Mission:
    request_id: str
    purpose: str = ""
    destination_country: str = ""
    destination_city: str = ""
    departure_date: date | None = None
    return_date: date | None = None
    travellers: int = 1
    cost_centre: str = ""
    budget_amount: float = 0.0
    currency: str = "TND"
    role: str = "staff"
    risk_level: str = "low"
    passport_expiry: date | None = None
    nationality: str = "TN"
    per_diem: bool = True
    evidence: dict[str, str] = field(default_factory=dict)

    @property
    def in_tunisia(self) -> bool:
        return self.destination_country.upper() == "TN"

    @property
    def nights(self) -> int:
        if not self.departure_date or not self.return_date:
            return 0
        return max(0, (self.return_date - self.departure_date).days)

    @property
    def flight_kind(self) -> str:
        return "long" if self.nights >= 1 else "short"

    @property
    def per_diem_cap(self) -> float:
        return PER_DIEM_CAPS.get(self.destination_country.upper(), 0.0)

    @property
    def hotel_night_cap(self) -> float:
        return HOTEL_NIGHT_CAPS.get(self.destination_city.upper(), 0.0)

    @property
    def class_of_service(self) -> str:
        return CABIN_RULES.get((self.flight_kind, self.role), "economy")

    @property
    def approval_chain(self) -> list[ApprovalChain]:
        chain: list[ApprovalChain] = []
        if self.budget_amount > DESK_APPROVAL_CAP:
            chain.append(ApprovalChain.manager)
        if self.budget_amount > FINANCE_APPROVAL_CAP:
            chain.append(ApprovalChain.finance)
        if self.risk_level in HIGH_RISK_ADVISORY:
            chain.append(ApprovalChain.security)
        if not chain:
            chain.append(ApprovalChain.desk)
        return chain


REQUIRED_SLOTS = (
    "purpose", "destination_country", "destination_city", "departure_date",
    "return_date", "travellers", "cost_centre", "budget_amount", "nationality",
)


def validate_mission(mission: Mission) -> tuple[bool, list[str]]:
    """Deterministic checks for a mission contract. No model involved."""
    problems: list[str] = []
    missing = [name for name in REQUIRED_SLOTS if not getattr(mission, name, None)]
    if missing:
        problems.append(f"missing:{','.join(missing)}")
    if mission.departure_date and mission.departure_date < date.today():
        problems.append("departure_in_past")
    if mission.departure_date and mission.return_date:
        if mission.return_date < mission.departure_date:
            problems.append("invalid_date_range")
    if mission.travellers < 1:
        problems.append("no_travellers")
    if mission.budget_amount <= 0:
        problems.append("no_budget")
    if mission.budget_amount > FINANCE_APPROVAL_CAP * 5:
        problems.append("budget_out_of_range")
    if mission.passport_expiry and mission.return_date:
        if (mission.passport_expiry - mission.return_date).days < 90:
            problems.append("passport_validity_short")
    if mission.in_tunisia and mission.currency.upper() != "TND":
        problems.append("currency_mismatch")
    return (not problems), problems


def mission_plan(mission: Mission) -> list[dict[str, Any]]:
    """The parallel specialist tasks for one mission."""
    tasks = [
        {"id": str(uuid.uuid4()), "agent": "policy", "goal": mission.purpose,
         "sensitivity": "travel"},
        {"id": str(uuid.uuid4()), "agent": "visa", "goal": mission.purpose,
         "nationality": mission.nationality, "destination": mission.destination_country,
         "passport_expiry": mission.passport_expiry.isoformat() if mission.passport_expiry else None},
        {"id": str(uuid.uuid4()), "agent": "risk", "goal": mission.purpose,
         "destination": mission.destination_country, "transit": []},
        {"id": str(uuid.uuid4()), "agent": "search", "goal": mission.purpose,
         "city": mission.destination_city, "country": mission.destination_country,
         "departure": mission.departure_date.isoformat() if mission.departure_date else None,
         "return": mission.return_date.isoformat() if mission.return_date else None,
         "travellers": mission.travellers, "class": mission.class_of_service,
         "hotel_cap": mission.hotel_night_cap},
        {"id": str(uuid.uuid4()), "agent": "budget", "goal": mission.purpose,
         "budget": mission.budget_amount, "currency": mission.currency,
         "per_diem_cap": mission.per_diem_cap, "nights": mission.nights},
    ]
    tasks.append({"id": str(uuid.uuid4()), "agent": "writer", "goal": mission.purpose,
                  "citations": [], "findings": []})
    return tasks


def mission_cost(mission: Mission, flights: float, hotels: float, ground: float,
                 per_diem_rate: float | None = None) -> dict[str, Any]:
    rate = mission.per_diem_cap if per_diem_rate is None else per_diem_rate
    per_diem_total = rate * mission.nights * mission.travellers if mission.per_diem else 0.0
    total = flights + hotels + ground + per_diem_total
    return {
        "flights": flights, "hotels": hotels, "ground": ground,
        "per_diem": per_diem_total, "total": total,
        "budget": mission.budget_amount, "currency": mission.currency,
        "variance": mission.budget_amount - total,
        "within_budget": total <= mission.budget_amount,
    }
