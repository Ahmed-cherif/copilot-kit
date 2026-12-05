"""§6.2 — planning is deterministic; the model may propose, never remove."""
from __future__ import annotations

MAX_BRANCHES = 8
MANDATORY = ("policy", "budget", "flights", "hotel")
WEIGHTS = {"policy": 1.0, "budget": 0.8, "flights": 1.4, "hotel": 1.2, "risk": 0.6,
           "itinerary": 0.9, "expense": 0.7, "visa": 0.6, "compliance_docs": 0.5}
TIMEOUT_S = {"policy": 8, "budget": 6, "flights": 12, "hotel": 12, "risk": 6,
             "itinerary": 10, "expense": 6, "visa": 6, "compliance_docs": 8}


def _conditional(slots: dict, derived: dict) -> list[str]:
    out = []
    if derived.get("risk_level") in {"medium", "high", "extreme"} or derived.get("visa_required"):
        out.append("risk")
    if derived.get("nights", 0) >= 1:
        out.append("itinerary")
    if float(slots.get("budget_ceiling") or 0) > 0:
        out.append("expense")
    if derived.get("visa_required"):
        out.append("visa")
    out.append("compliance_docs")
    return out


def plan_tasks(slots: dict, derived: dict, total_budget: float) -> list[dict]:
    chosen = list(MANDATORY)
    for agent in _conditional(slots, derived):
        if agent not in chosen:
            chosen.append(agent)
    chosen = chosen[:MAX_BRANCHES]
    weight_sum = sum(WEIGHTS.get(a, 1.0) for a in chosen) or 1.0
    tasks = []
    for i, agent in enumerate(chosen):
        share = WEIGHTS.get(agent, 1.0) / weight_sum
        tasks.append({"id": f"t{i+1}-{agent}", "agent": agent,
                      "budget_usd": round(max(0.005, total_budget * share), 4),
                      "timeout_s": TIMEOUT_S.get(agent, 10),
                      "objective": f"{agent} for {slots.get('destination', '?')}"})
    return tasks
