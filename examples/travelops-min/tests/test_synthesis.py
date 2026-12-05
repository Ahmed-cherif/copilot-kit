from app.orchestrator.synthesis import Synthesiser

OK_ARTIFACTS = [
    {"agent": "policy", "status": "ok", "artifacts": [{"rule": "lead_time", "verdict": "pass"}],
     "citations": [], "cost_usd": 0.001, "latency_ms": 700},
    {"agent": "budget", "status": "ok", "artifacts": [{"total_tnd": 2380}],
     "citations": ["https://fx.example/tnd-eur"], "cost_usd": 0.001, "latency_ms": 900},
]


def test_verifier_passes_with_evidence():
    report = Synthesiser().verify(OK_ARTIFACTS, {"decision": "accept"})
    assert report["ok"], report


def test_verifier_fails_without_policy_evidence():
    report = Synthesiser().verify([OK_ARTIFACTS[1]], {"decision": "accept"})
    assert not report["ok"]
    assert any(f["check"] == "policy_evidence" for f in report["failed"])


def test_dossier_records_degraded_branches():
    artifacts = OK_ARTIFACTS + [{"agent": "flights", "status": "skipped", "artifacts": []}]
    dossier = Synthesiser().compose(slots={"destination": "Paris, FR", "origin": "Tunis",
                                           "start_date": "2026-02-10", "end_date": "2026-02-12"},
                                    derived={"nights": 2, "estimated_cost": 2380},
                                    artifacts=artifacts)
    assert dossier["degraded_branches"] == ["flights"]
    assert "Paris" in dossier["headline"]
