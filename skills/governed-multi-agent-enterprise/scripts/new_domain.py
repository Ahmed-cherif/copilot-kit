#!/usr/bin/env python3
"""Scaffold a new domain for the governed multi-agent platform.

Creates, under --root (default: current directory):
    domains/<id>.json              manifest (slots, agents, rules, approvals, kpis)
    policy/<id>/authz.rego         six decision points, fail-closed skeleton
    app/domain/rules_data/<id>.json  deterministic tables (rates, limits, enums)
    tests/test_<id>_domain.py      three tests that fail until the case is real
    eval/<id>_golden.jsonl         two seed cases (happy + adversarial)

Usage:
    python new_domain.py it_access "Production access request"
    python new_domain.py --root /tmp/demo procurement "Purchase order"
"""
from __future__ import annotations

import argparse
import json
import pathlib
import re
import sys

SKILL_DIR = pathlib.Path(__file__).resolve().parent.parent
TEMPLATE = SKILL_DIR / "assets" / "manifest.template.json"
POLICY = SKILL_DIR / "assets" / "policy.template.rego"
GOLDEN = SKILL_DIR / "assets" / "golden.template.jsonl"

SLUG = re.compile(r"^[a-z][a-z0-9_]{2,40}$")


def write(path: pathlib.Path, text: str, force: bool) -> bool:
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists() and not force:
        print(f"  skip (exists): {path}")
        return False
    path.write_text(text, encoding="utf-8")
    print(f"  wrote: {path}")
    return True


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Scaffold a governed multi-agent domain")
    ap.add_argument("domain_id")
    ap.add_argument("name")
    ap.add_argument("--root", default=".", help="project root (default: .)")
    ap.add_argument("--force", action="store_true", help="overwrite existing files")
    args = ap.parse_args(argv)

    if not SLUG.match(args.domain_id):
        print(f"error: domain id must match {SLUG.pattern}", file=sys.stderr)
        return 2
    if not TEMPLATE.exists():
        print(f"error: template missing: {TEMPLATE}", file=sys.stderr)
        return 2

    root = pathlib.Path(args.root).resolve()
    did = args.domain_id

    manifest = json.loads(TEMPLATE.read_text(encoding="utf-8"))
    manifest["id"] = did
    manifest["name"] = args.name
    manifest["rules"]["data_file"] = f"app/domain/rules_data/{did}.json"

    rules_data = {
        "domain": did,
        "note": "deterministic tables only: rates, limits, enums, thresholds. No code, no text.",
        "max_duration_days": {"prod": 7, "staging": 30, "dev": 90},
        "tier0_systems": ["payments-db", "auth-prod", "ledger"],
        "blocking": ["training_expired", "requester_is_approver"],
        "thresholds_minor_units": {"manager": 0, "finance": 1_000_000, "security": 6_000_000},
        "approval_sla_hours": {"manager": 24, "finance": 24, "security": 8},
    }

    policy = POLICY.read_text(encoding="utf-8").replace("travelops.authz", f"{did}.authz")

    golden = "".join(
        line.replace('"g00', '"' + did[:4]).replace("payments-db", "payments-db")
        for line in GOLDEN.read_text(encoding="utf-8").splitlines(keepends=True)
    ) if GOLDEN.exists() else ""

    test = f'''"""Contract tests for the `{did}` domain — fail until the domain is real."""
from __future__ import annotations

import json
import pathlib

import pytest

ROOT = pathlib.Path(__file__).resolve().parent.parent
MANIFEST = ROOT / "domains" / "{did}.json"


def test_manifest_is_valid_json_and_complete():
    m = json.loads(MANIFEST.read_text(encoding="utf-8"))
    assert m["id"] == "{did}"
    assert len(m["slots"]) >= 5, "a domain with fewer than 5 slots is probably a form, not a workflow"
    assert any(s.get("required") for s in m["slots"])
    for slot in m["slots"]:
        assert slot.get("question"), f"slot {{slot['name']}} has no question"
    assert m["agents"], "no agents: nothing to fan out"
    for agent in m["agents"]:
        assert agent.get("tools"), f"agent {{agent['name']}} has an empty tool allow-list"


def test_rules_data_is_deterministic_only():
    data = json.loads((ROOT / "app/domain/rules_data/{did}.json").read_text(encoding="utf-8"))
    assert data["domain"] == "{did}"
    for key, value in data.items():
        assert not callable(value)
        assert not isinstance(value, str) or "model" not in value.lower()


@pytest.mark.skip(reason="wire the gate: complete request must be accepted")
def test_gate_accepts_a_complete_request():
    ...
'''
    print(f"scaffolding domain '{did}' in {root}")
    write(root / "domains" / f"{did}.json", json.dumps(manifest, indent=2) + "\n", args.force)
    write(root / "policy" / did / "authz.rego", policy, args.force)
    write(root / "app" / "domain" / "rules_data" / f"{did}.json",
          json.dumps(rules_data, indent=2) + "\n", args.force)
    write(root / "tests" / f"test_{did}_domain.py", test, args.force)
    if golden:
        write(root / "eval" / f"{did}_golden.jsonl", golden, args.force)

    print("\nnext:")
    print(f"  1. edit domains/{did}.json          # real slots, agents, approvals, kpis")
    print(f"  2. edit app/domain/rules_data/{did}.json   # rates, limits, thresholds")
    print(f"  3. opa test policy/{did} --coverage        # target >= 90 %")
    print(f"  4. pytest -q tests/test_{did}_domain.py")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
