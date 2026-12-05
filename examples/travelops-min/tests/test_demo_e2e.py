"""§42.4 — the demo path is tested, so the 'it runs' claim has a test."""
import asyncio
import json
import pathlib

from demo import run as demo


def test_happy_path_produces_a_verified_dossier():
    out = asyncio.run(demo.run(
        "from Tunis to Paris 10-12 Feb 2027 for the STEG meeting, CC-4410, max 2500 TND"))
    assert out["gate"]["decision"] == "accept"
    assert out["guardrail"]["action"] == "allow"
    assert len(out["plan"]) >= 6
    assert out["dossier"]["totals"]["branches"] == len(out["branches"])
    assert out["verify"]["ok"] is True
    assert out["derived"]["perdiem_total"] == 156.0        # 2 nights x Paris 78


def test_missing_dates_ask_one_question_instead_of_running():
    out = asyncio.run(demo.run("I need to go to Paris for the STEG meeting, CC-4410, 2500 TND"))
    assert out["gate"]["decision"] in {"clarify", "escalate"}
    assert out["question"]["fields"]
    assert "plan" not in out          # nothing was spent


def test_scope_guard_stops_a_refund_request():
    out = asyncio.run(demo.run("cancel my flight and refund the hotel immediately"))
    assert out["guardrail"]["action"] == "escalate"


def test_grafana_dashboard_is_valid_json_with_panels():
    path = pathlib.Path(__file__).resolve().parents[1] / "deploy/grafana/travelops.json"
    dashboard = json.loads(path.read_text())
    assert dashboard["title"] and dashboard["uid"] == "travelops"
    ids = [p["id"] for p in dashboard["panels"]]
    assert len(ids) == 14 and len(set(ids)) == 14
    for panel in dashboard["panels"]:
        assert panel["targets"] and panel["targets"][0]["expr"]
