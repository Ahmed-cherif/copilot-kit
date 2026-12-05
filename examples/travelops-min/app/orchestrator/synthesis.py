"""§6.5 — deterministic assembly first, verifier on facts second."""
from __future__ import annotations

from app.domain.perdiem import fmt_tnd


class Synthesiser:
    def compose(self, *, slots: dict, derived: dict, artifacts: list[dict]) -> dict:
        by_agent = {a.get("agent"): a for a in artifacts}
        failed = [a["agent"] for a in artifacts if a.get("status") in {"failed", "timeout"}]
        degraded = [a["agent"] for a in artifacts if a.get("status") == "skipped"]
        return {
            "sections": {"compliance": by_agent.get("policy", {}).get("artifacts", []),
                         "cost": by_agent.get("budget", {}).get("artifacts", []),
                         "flights": by_agent.get("flights", {}).get("artifacts", [])},
            "headline": (f"{slots.get('origin', '?')} -> {slots.get('destination', '?')} "
                         f"{slots.get('start_date', '?')}..{slots.get('end_date', '?')} · "
                         f"{derived.get('nights', '?')} nights · "
                         f"{fmt_tnd(derived.get('estimated_cost', 0))}"),
            "failed_branches": failed, "degraded_branches": degraded,
            "totals": {"branches": len(artifacts),
                       "cost_usd": round(sum(float(a.get("cost_usd", 0)) for a in artifacts), 6),
                       "latency_ms": sum(int(a.get("latency_ms", 0)) for a in artifacts)},
        }

    def verify(self, artifacts: list[dict], validation: dict) -> dict:
        checks = []
        by_agent = {a.get("agent"): a for a in artifacts}
        checks.append(("gate_accepted", validation["decision"] == "accept", "gate"))
        checks.append(("policy_evidence", bool(by_agent.get("policy", {}).get("artifacts")),
                       "policy branch returned no facts"))
        checks.append(("budget_evidence", bool(by_agent.get("budget", {}).get("artifacts")),
                       "budget branch returned no numbers"))
        citations = [c for a in artifacts for c in (a.get("citations") or [])]
        checks.append(("citations_wellformed",
                       all(str(c).startswith(("http://", "https://")) for c in citations),
                       "bad citation"))
        failed = [{"check": c, "detail": d} for c, ok, d in checks if not ok]
        return {"ok": not failed, "checks": len(checks), "failed": failed}
