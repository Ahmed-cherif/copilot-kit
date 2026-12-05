"""§3.3 — deterministic travel rules. No model, no network, fully testable."""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date

from app.domain.models import Reason
from app.domain.perdiem import (fmt_tnd, lead_time_days, perdiem_total, risk_level,
                                visa_processing_days, visa_required)


@dataclass
class RulesResult:
    nights: int = 0
    perdiem_total: float = 0.0
    currency: str = "TND"
    visa_required: bool = False
    lead_time_days: int = 0
    risk_level: str = "low"
    estimated_cost: float = 0.0
    approval_chain: list[str] = field(default_factory=list)
    blocking: bool = False
    reasons: list[Reason] = field(default_factory=list)

    def as_derived(self, budget_ceiling: float) -> dict:
        return {"nights": self.nights, "perdiem_total": self.perdiem_total,
                "perdiem_currency": self.currency, "visa_required": self.visa_required,
                "lead_time_days": self.lead_time_days, "risk_level": self.risk_level,
                "estimated_cost": self.estimated_cost, "budget_ceiling": budget_ceiling,
                "approval_chain": self.approval_chain}


def _parse(value: str | None) -> date | None:
    if not value:
        return None
    try:
        return date.fromisoformat(str(value)[:10])
    except ValueError:
        return None


def _country_of(destination: str) -> str:
    if "," in destination:
        return destination.split(",")[-1].strip().upper()[:2]
    return {"paris": "FR", "tunis": "TN", "sfax": "TN", "djerba": "TN", "dubai": "AE",
            "geneva": "CH", "casablanca": "MA", "tehran": "IR"}.get(
        destination.strip().lower(), "FR")


def _approval_chain(amount: float, role: str, risk: str) -> list[str]:
    chain: list[str] = []
    if role not in {"admin", "finance"}:
        chain.append("manager")
    if amount > 10_000:
        chain.append("finance")
    if risk == "high" or amount > 60_000:
        chain.append("security")
    return chain or ["manager"]


def evaluate_rules(slots: dict, ctx, *, today: date | None = None) -> RulesResult:
    """Every input is a slot value; every output is a fact the dossier can cite."""
    today = today or date.today()
    out = RulesResult()
    get = lambda k: (slots[k].value if hasattr(slots.get(k), "value") else slots.get(k))  # noqa: E731

    destination = str(get("destination") or "")
    country = _country_of(destination)
    city = destination.split(",")[0].strip()

    start, end = _parse(get("start_date")), _parse(get("end_date"))
    if start and end:
        out.nights = max(0, (end - start).days)
        out.lead_time_days = (start - today).days
    elif start:
        out.lead_time_days = (start - today).days

    if start and end and end < start:
        out.blocking = True
        out.reasons.append(Reason.CONTRADICTION)

    out.visa_required = visa_required(country, getattr(ctx, "passport_cc", "TN"))
    out.risk_level = risk_level(country)
    out.perdiem_total = perdiem_total(out.nights, city, getattr(ctx, "grade", "G3"))

    budget = float(get("budget_ceiling") or 0)
    out.estimated_cost = round(out.perdiem_total + 0.55 * budget if budget else out.perdiem_total, 2)
    out.approval_chain = _approval_chain(out.estimated_cost, getattr(ctx, "role", "requester"),
                                         out.risk_level)

    if start and out.lead_time_days < lead_time_days("international"):
        out.reasons.append(Reason.LEAD_TIME_VIOLATION)
        if out.lead_time_days < 0:
            out.blocking = True
    if start and out.visa_required and out.lead_time_days < visa_processing_days(country):
        out.reasons.append(Reason.VISA_REQUIRED_FAST)
        out.blocking = True
    if out.risk_level == "high":
        out.reasons.append(Reason.RISK_HIGH)
    return out
