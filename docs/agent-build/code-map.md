# Code map — what each module must contain

The runnable core is `examples/travelops-min/` — 84 core tests + 19 golden tests, ~0.5 s. The full production tree adds API, workers,
UI and deployment; this map is the minimum that makes the invariants real.

```
app/
  intake/
    contract.py     Slot, Finding, Extraction, ValidationResult, RequestEnvelope, REQUIRED_SLOTS,
                    SLOT_DEFAULTS, CONFIDENCE_FLOOR (0.55)
    checks.py       deterministic_checks: too_short, too_long, secret_material, pii_present,
                    destructive_intent, policy_bypass_attempt, prompt_injection (+ masks)
    extractor.py    ExtractionWire (model schema), enforce_evidence, to_extraction, apply_defaults, extract
    questions.py    missing → one grouped question (max 5 fields), never re-ask a known value
    gate.py         validate_request: checks → extraction → rules → evidence → policy → verdict
  domain/
    models.py       Decision, Reason (closed enum), states
    states.py       RequestState / ExecutionState machine + allowed transitions
    rates.py        per-diem / rates tables (data, not code)
    rules.py        evaluate_rules → nights, totals, visa, lead time, risk, approval chain
    manifest.py     load + validate domains/<id>.json; refuse unknown slots or tools
  orchestrator/
    planner.py      plan_tasks(slots, derived, budget) → per-branch budget/timeout/tools
    graph.py        StateGraph: init → gate → [Send × n] → synthesize → verify → approve|done
    synthesis.py    joins branches by id, refuses to invent a missing branch, cites every number
    checkpoints.py  durable interrupts, thread_id = execution id, resume by id
  gateway/
    tools.py        invoke(): allow-list → schema hash pin → policy → budget reserve → MCP → ledger
    schemas.py      pinned JSON schemas + hashes (drift = refusal)
    budget.py       reservation, exhaustion as a value (not an exception)
    ledger.py       tokens, USD, gCO2e, latency, tenant, execution id
  policy/
    client.py       OPA client, 6 decision points, cache keyed by input + policy hash, fail-closed
  approvals/
    service.py      pause/resume, packet snapshot, expiry, SLA
    routing.py      chain from amount/risk/role (policy data, not code)
    delegation.py   mandate bounds: amount cap, domain, expiry
  analytics/
    metrics.py      named metrics, each with a definition and an owner
    text_to_sql.py  SELECT template + guard (single statement, allow-listed tables, read-only role)
  guardrails/
    base.py         Rail protocol: {action, reason_code}
    pipeline.py     register() returns self; short-circuit on block
    rails.py        SecretGuard, InjectionGuard, PiiGuard, ScopeGuard, SqlTextGuard, ToolArgsGuard,
                    OutputSchemaGuard, CitationGuard, AmountGuard
domains/<id>.json   the only per-domain file the core reads
policy/<id>/*.rego  one package per domain, signed bundles
sql/schema.sql      idempotent; indexes for queue, funnel, ledger, deny, SLA
tests/
  corpus/{attacks,benign,golden}.jsonl
  harness.py        run_text(): text in → decision, guardrail actions, invariants out
  test_*.py         one file per module + corpus + e2e demo
deploy/
  k8s/, helm/, grafana/*.json
```

## Contract shapes that must not drift

```python
Decision = Literal["accept", "clarify", "escalate", "reject"]

ValidationResult = {
  "decision": Decision, "completeness": float, "reasons": list[Reason],
  "missing": list[str], "findings": list[Finding],
  "slots": dict[str, Slot], "derived": dict, "latency_ms": int,
}
```

`derived` carries: nights, perdiem_total/currency, visa_required, lead_time_days, risk_level,
estimated_cost, budget_ceiling, approval_chain, defaults_disclosed, evidence_failed.
Every one of those is a **fact with a source**, which is what makes the dossier citable.

## Module rules

| Module | May | May not |
|---|---|---|
| `intake/*` | read text, call the extractor, call policy | call suppliers, write to the ledger |
| `domain/*` | pure computation | I/O, model, clock (inject `today`) |
| `orchestrator/*` | fan-out, join, persist state | call tools directly (gateway only) |
| `gateway/*` | call MCP servers | be bypassed "just this once" |
| `approvals/*` | interrupt/resume | auto-approve on timeout |
| `analytics/*` | read replica | DDL, multi-statement, `pg_*` |
| `guardrails/*` | block/redact/escalate | reach the network |

## Test targets (prove, do not assert)

| Target | Command |
|---|---|
| Gate ladder | `pytest tests/test_gate.py` |
| Evidence rule | `pytest tests/test_evidence.py` |
| Fleet isolation | `pytest tests/test_planner.py` |
| Guardrails + corpus | `pytest tests/test_attack_corpus.py tests/test_guardrails*.py` |
| SQL containment | `pytest tests/test_sql_guard.py` |
| End-to-end | `pytest tests/test_demo_e2e.py` |
| Demo, human-readable | `python -m demo.run "from Tunis to Paris 10-12 Feb 2027 for the STEG meeting, CC-4410, max 2500 TND"` |
