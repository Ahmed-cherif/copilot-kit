---
mode: 'agent'
description: 'Scaffold a new governed domain (manifest, policy pack, rules data, contract tests, eval seed) on the existing core.'
tools: ['codebase', 'editFiles', 'runCommands', 'search']
---
Scaffold a new enterprise domain on this platform. Follow the seven invariants in
`.github/copilot-instructions.md` and read `docs/agent-build/instantiation.md` first.

Domain to build: **${input:domain}** — one sentence of purpose: ${input:purpose}

Steps, in this order, showing the diff for each:

1. Run `python skills/governed-multi-agent-enterprise/scripts/new_domain.py <id> "<Name>"` if the
   domain directory does not exist; otherwise adapt the existing files. Do not overwrite by default.
2. Fill `domains/<id>.json`: 6–10 required slots (type, enum where finite, one question each, evidence
   source), 3–8 agents (explicit tool allow-lists, declared failure mode), approval chain with a
   default approver per amount band, dossier sections the approver actually needs, 8–12 KPIs.
3. Fill `app/domain/rules_data/<id>.json` with **facts only** (rates, limits, thresholds, tiers,
   SLA hours). No prose, no model-derived values.
4. Author `policy/<id>/authz.rego` from `assets/policy.template.rego`: six decision points,
   fail-closed default, machine-readable reasons that map to `Reason` enum values.
5. Write `tests/test_<id>_domain.py`: manifest validity, rules determinism (same input twice →
   identical output), one test per blocking rule, one approval-routing test driven by thresholds.
6. Seed `eval/<id>_golden.jsonl` with 10 cases: 4 happy, 2 missing-field, 2 adversarial, 1
   contradiction, 1 benign look-alike.
7. Run `pytest -q` and the scaffold contract tests; report the output verbatim.

Constraints: do not edit `app/intake`, `app/orchestrator` or `app/gateway`. If the domain genuinely
needs a new core capability, stop and write the ADR first. End with the list of files changed and the
gaps still open (rules without an evidence source, agents without a failure mode, KPIs without a
formula).
