"""A stub tool gateway for the demo: same contract as §7.1, no network, honest costs."""
from __future__ import annotations

import asyncio
import random


class StubGateway:
    COSTS = {"policy": 0.0009, "budget": 0.0011, "flights": 0.0022, "hotel": 0.0018,
             "risk": 0.0007, "visa": 0.0006, "itinerary": 0.0014, "expense": 0.0010}

    async def run_branch(self, agent: str, slots: dict, budget: float, citation: str) -> dict:
        await asyncio.sleep(0.01 + random.random() * 0.02)     # deterministic enough for a demo
        item = {"policy": {"rule": "lead_time", "verdict": "pass", "citation": citation},
                "budget": {"total_tnd": 2380, "perdiem_tnd": 156, "citation": citation},
                "flights": {"supplier": "Tunisair", "price_tnd": 1180, "refundable": "yes",
                            "citation": citation},
                "hotel": {"name": "Hotel Central", "price_tnd": 1044, "nights": 2,
                          "citation": citation},
                "risk": {"risk_level": "low", "citation": citation},
                "visa": {"visa_type": "Schengen", "processing_days": 15, "citation": citation},
                "itinerary": {"day": 1, "blocks": ["arrival", "meeting"], "citation": citation},
                "expense": {"category": "meals", "forecast_tnd": 156, "citation": citation},
                }.get(agent, {"note": agent, "citation": citation})
        return {"agent": agent, "status": "ok", "artifacts": [item], "citations": [citation],
                "cost_usd": self.COSTS.get(agent, 0.001),
                "latency_ms": int(20 + random.random() * 30)}
