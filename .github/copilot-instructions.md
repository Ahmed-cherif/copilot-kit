# Copilot instructions — governed multi-agent enterprise platform

This repository is a **reference architecture for any governed enterprise workflow**: free text →
completeness/safety gate → parallel evidence gathering → deterministic rules → human approval →
citable dossier → KPIs/audit. Travel is the worked example; the same core serves access requests,
procurement, claims, onboarding, vendor onboarding, contract review and logistics exceptions.

**Start here:** `docs/agent-build/INDEX.md` (task → file map).
**Deep reference — only when a task needs verbatim code:** `MASTER-BUILD-BOOK.md` — §5 gate, §6 fleet,
§7 gateway, §8 approvals, §13 security, §42 evidence, §46 domain-agnostic core, §47 domain playbooks,
§48 the skill. Open the section, never the whole file (4.6 MB).
Topic docs: `docs/agent-build/*.md` — invariants, instantiation, domain-playbooks, code-map, operations,
enterprise-answers. Runnable example: `examples/travelops-min/` (103 tests (84 core + 19 golden),
`python -m demo.run "from Tunis to Paris 10-12 Feb 2027 for the STEG meeting, CC-4410, max 2500 TND"`).
Domain scaffolding: `skills/governed-multi-agent-enterprise/scripts/new_domain.py`.
Keep this file under ~6 KB: it is loaded on every request, so depth belongs in `docs/agent-build/`.

## The seven invariants — never violate, never propose relaxing

1. **No slot without an evidence span.** A value survives only if quoted from the source (token
   overlap ≥ 0.6). Dropped slots go back to `missing_required`. Never "repair" a dropped slot with
   the model — ask the user or disclose a default.
2. **Deterministic facts are computed, never generated** (rates, limits, eligibility, SLA). Pure
   functions, injected `today`, no I/O, data in tables not code.
3. **Nothing executes before the gate accepts or discloses defaults.** An incomplete request makes
   zero tool calls.
4. **Every tool call is schema-pinned, policy-checked, budgeted.** Unlisted tool → refuse. Schema
   hash drift → refuse. Destructive tools are never cached.
5. **Approval is durable state** (LangGraph `interrupt()` + checkpointer), never a UI modal.
   Approver identity, role, timestamp, packet hash, expiry and SLA are stored.
6. **Cost and CO₂ are measured per request** (ledger row per model and tool call).
7. **Failure directions are chosen and fail-closed.** OPA down → deny. Cache down → slower, not
   wrong. Model down → deterministic path or escalate. Supplier down → branch returns an error
   value, the dossier marks it degraded.

## Gate decision ladder (exact order, first match wins)

```text
blocking finding        -> REJECT          # secret material, injection, destructive intent, bypass
policy deny             -> REJECT          # ESCALATE only for upstream_down / risk_high
rule blocking           -> ESCALATE
evidence failure        -> ESCALATE
contradiction           -> CLARIFY
risky content           -> ESCALATE
missing required slots  -> CLARIFY
completeness < 0.75     -> CLARIFY
otherwise               -> ACCEPT
```

Every branch appends a **reason code** from a closed enum and persists the verdict with the policy
revision.

## Must / must not when writing code here

- **Must**: keep `app/intake/*`, `app/orchestrator/*`, `app/gateway/*` domain-agnostic; a new domain
  is `domains/<id>.json` + `policy/<id>/*.rego` + rules data + eval set.
- **Must**: route every tool call through the gateway (`invoke()`); reserve budget before the call,
  write the ledger after.
- **Must**: make branch failure a value (`{"status": "error", "reason": …}`), never an exception that
  kills the run; the synthesizer must not invent a missing branch.
- **Must**: add a test for every behaviour change; the corpus and eval thresholds live in CI.
- **Must not**: put authorisation in a prompt, execute model-written SQL verbatim, read `tenant_id`
  from the request body, auto-approve on timeout, or print a metric that has no ledger row behind it.
- **Must not**: fork the core to support a new domain; that is a permanent upgrade tax.

## Conventions

- Python 3.12, `async` I/O, pydantic v2 models, `from __future__ import annotations`.
- Money in `Decimal` or minor units; never float arithmetic on currency in new code.
- Reason codes: closed enum in `app/domain/models.py`; unknown reason → reject, never "unknown ok".
- Tests: `pytest -q` must stay green and fast (< 5 s); name tests after the invariant they protect.
- Comments cite the section of the book they implement (`# §5.8 evidence rule`).
- No secrets in code or prompts; masked traces only.

## When asked to review or critique

Do not accept "it works". Ask for: a test that proves each invariant, the two security numbers
(containment, false-deny) printed by a run, the policy coverage report, and the ledger row behind any
cost or latency claim. Report gaps as a table: invariant → evidence found → evidence missing → fix.

## Definition of done for any change

1. `pytest -q` → 103 passed core + 19 golden)) and the demo command still prints a coherent dossier.
2. New/changed decision path covered by a corpus case or golden case.
3. No invariant weakened; if a design cannot meet one, say so explicitly instead of coding around it.
4. Update `docs/agent-build/*.md` when a mechanism changes, and the corresponding book section.
