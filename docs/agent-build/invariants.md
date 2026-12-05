# The seven invariants, with failure stories and tests

Each invariant exists because a real system skipped it and produced a wrong decision. The test column
is the acceptance criterion — if you cannot run it, you do not have the invariant.

## 1. No slot without an evidence span

**Mechanism.** The extractor returns `{field, value, confidence, evidence}`. A slot is kept only if
`evidence` overlaps the source text (exact substring → score 1.0, otherwise token-share ≥ 0.6).
Confidence is then dampened by that score. Dropped slots are re-added to `missing_required`.

**Failure story.** A traveller wrote "meeting in Tunis". The model returned `destination: "Paris"`
because the previous request was Paris. Without the evidence rule the dossier quoted a Paris
per-diem (78 TND/night instead of 45) and a visa requirement that did not exist. The gate accepted,
finance approved, the mission order was wrong.

**Tests.**
- remove the quote from the text → the slot disappears and the decision becomes `CLARIFY`
- evidence present but from the *memory* tier → still validated, against memory + text
- a value the model "inferred" (no evidence) → dropped even at confidence 0.99

**Do not:** ask the model to repair a dropped slot, or fall back to "the model seems sure".

## 2. Deterministic facts are computed, never generated

**Mechanism.** Rates, eligibility, SLA classes, entitlement matrices and limits are pure functions over
slots + context. Injected `today`. No network, no model, no hidden state. Data lives in tables
(`rates.py`, `policy data`) so a customer can change it without a release.

**Failure story.** Per-diem taken from the model: same request, two departments, 1 940 vs 2 260 TND,
both "correct" per the model. An auditor cannot reconcile it, so the whole number loses credibility.

**Tests.** same input twice → identical derived dict; property test over 1 000 random slot sets →
no exception, no negative nights, no NaN; changing the rate table changes the output with no code change.

## 3. Nothing executes before the gate accepts (or defaults are disclosed)

**Mechanism.** `validate_request` returns `ACCEPT | CLARIFY | ESCALATE | REJECT` plus `derived` and
`defaults_disclosed`. The orchestrator is only invoked on `ACCEPT`. Defaults are shown to the user, not
silently applied.

**Failure story.** A request missing the cost centre still ran the fleet: 8 branches, 4 supplier calls,
a held flight, then `CLARIFY`. Cost spent on a question, and a supplier hold nobody asked for.

**Tests.** incomplete request → `mcp.calls == []` and `ledger` empty; a disclosed default appears in
the dossier with `source: "default"`.

## 4. Every tool call is schema-pinned, policy-checked, budgeted

**Mechanism.** Server allow-list, pinned schema hash, argument policy, budget reservation *before* the
call, ledger write after, cache only for non-destructive reads keyed by args + tenant + policy hash.

**Failure story.** A model added an unrequested `refund` argument. The supplier API accepted it. The
gateway had no schema pin, so the drift was invisible until reconciliation.

**Tests.** unknown tool → `ToolRefused`; mutated schema → `ToolRefused("schema_drift")`; destructive
tool called twice → two real calls (never cached); budget exhausted mid-fleet → remaining branches
return `budget_exhausted` as a value, not an exception.

## 5. Approval is durable state

**Mechanism.** LangGraph `interrupt()` + a checkpointer; approval row with approver, role, decision,
reason, timestamp, packet hash, expiry and SLA; resume by `thread_id`; delegation bounded by a mandate.

**Failure story.** An approval modal lived in the browser tab. The user closed it. The execution stayed
`waiting` forever, no row existed, and the audit could not say whether a human ever saw it.

**Tests.** pause → kill the process → resume → approve → execution completes; expired approval →
`ESCALATE`; delegated approver beyond the mandate → `REJECT(delegation_exceeded)`.

## 6. Cost and CO₂ are measured per request

**Mechanism.** Ledger rows per model call and per tool call: tokens in/out, USD, gCO₂e, latency, tenant,
execution id. Per-request totals exposed in the dossier and the KPI layer.

**Failure story.** "Our agents are cheap" with no ledger. The first real month showed 4× the estimate
because of retries on a flaky supplier. Nobody could attribute the spend to a team.

**Tests.** every execution has ≥ 1 ledger row; a synthetic run prints cost and CO₂e; chargeback per
tenant sums to the platform total (no double counting).

## 7. Failure directions are chosen and fail-closed

| Dependency down | Chosen behaviour | Never |
|---|---|---|
| Policy engine (OPA) | deny + `upstream_down` reason | allow by default |
| Cache (Redis) | slower, compute again | serve stale authorisation |
| Model provider | deterministic path or `ESCALATE` | invent values |
| Supplier / MCP | branch returns `error`, dossier marks it degraded | empty success |
| Database (write) | 503, request retained in client queue | accept and drop |
| Checkpointer | refuse to start the run | run without resumability |

**Tests.** one test per row: stop the dependency (env flag or stub), assert the documented behaviour.

---

## The invariants as a review script

```bash
# each line must print a verdict, not a stack trace
pytest -q tests/test_evidence.py tests/test_gate.py tests/test_planner.py \
         tests/test_attack_corpus.py tests/test_sql_guard.py
python -m demo.run "from Tunis to Paris 10-12 Feb 2027 for the STEG meeting, CC-4410, max 2500 TND"
OPA_DOWN=1 python -m demo.run "..."            # must deny, not allow
```
