---
name: governed-multi-agent-enterprise
description: Build or review an enterprise multi-agent application where free text becomes a policy-checked, human-approved decision (access requests, procurement, claims, onboarding, contract review, travel, refunds). Use when designing agent fleets, intake gates, OPA policy, MCP tool gateways, human approvals, audit evidence, evals, guardrails or cost/CO2 accounting for an LLM system that must survive a security review. Also use to critique an existing agent app for missing evidence, unbounded tools, prompt-level authorisation or unmeasured claims.
license: MIT
compatibility: Python 3.12+, Postgres 16, Redis 7, OPA 1.x, Kubernetes 1.30 (only the core is needed to start)
---

# Governed multi-agent enterprise platform

A reference architecture for **any** enterprise workflow of this shape:

```
free text → completeness & safety gate → who may do what → parallel evidence gathering
→ deterministic rules → human with authority decides → citable dossier → KPIs, cost, audit
```

Travel, access requests, procurement, expense audit, claims, onboarding, vendor onboarding,
contract review and logistics exceptions are the same seven mechanisms with different manifests.
The full 4.4 MB build book lives at `/mnt/c/Users/Ahmed/Desktop/langchain_langsmith/MASTER-BUILD-BOOK.md`
(read `§46` for the domain-agnostic core and `§47` for the eight domain playbooks; the runnable core is
`travelops-min/` in the same folder, 103 tests (84 core + 19 golden)). This skill is self-sufficient for building and reviewing:
use the book when you need the verbatim code of a service, a migration, a Rego policy or a runbook.

---

## 1. Decide in 20 minutes whether the case fits

Score 1–5 per row; **≥ 26 build, 18–25 pilot, < 18 use a workflow engine instead.**

| Criterion | 5 means | 1 means |
|---|---|---|
| Text-heavy intake | requests start as prose/email | a structured form already exists |
| Rule density | 10+ deterministic rules, enforced manually today | pure judgement |
| Multi-source evidence | 3+ systems must be checked | one lookup |
| Money or regulation at stake | spend or regulated decision | an internal note |
| Approval chain | 2+ humans sign off | self-service |
| Cycle time | days of waiting | minutes |
| API availability | sources expose APIs/MCP | all manual |
| Volume | 200+ requests/month | < 20 |

Reference scores: travel 34 · procurement 33 · claims 32 · access 31 · expense 30 · vendor 29 ·
contract 27 · refunds 24 · clinical intake 22 · a plain IT ticket 12 (do not).

**Mismatch cases:** fully structured forms (no ambiguity to resolve) and regulated decisions that must
be 100 % automatic (this architecture deliberately keeps human authority — that is the product).

## 2. The seven invariants — never negotiate these

| # | Invariant | Test that proves it | What breaks if dropped |
|---|---|---|---|
| 1 | **No slot without an evidence span** — a value survives only if it is quoted from the source | delete the quote → the value disappears | hallucinated values reach a decision |
| 2 | **Deterministic facts are computed, never generated** (rates, limits, eligibility, SLA) | same input twice → identical output | two users get different entitlements |
| 3 | **Nothing executes before the gate accepts or discloses defaults** | incomplete request → zero tool calls | spend before approval |
| 4 | **Every tool call is schema-pinned, policy-checked, budgeted** | an unlisted tool → refused | the prompt becomes the security boundary |
| 5 | **Approval is durable state, not a modal** | kill the pod mid-approval → it still resumes | work lost, trust lost |
| 6 | **Cost and CO₂ are measured per request** | a ledger row without an execution fails the quality job | unit economics unknowable |
| 7 | **Failure directions are chosen and fail-closed** | OPA down → deny | silent authorisation bypass |

If a feature request would violate one of these, the answer is "that is a different architecture",
not "let's relax it".

## 3. Build order (each step ends with a test that can fail)

1. **Domain charter** — who asks, what they ask, what the system may decide, what a human must decide.
2. **Slots + questions** — 6–10 required fields, each with a type, an enum where possible, one question,
   and the system name that proves it (HR, ERP, IAM, DMS). One grouped question back, max 5 fields.
3. **Evidence-enforced extractor** — the model returns `{field, value, confidence, evidence}`; the
   pipeline drops any slot whose `evidence` does not overlap the source text (≥ 0.6 token overlap).
   **This single function is the difference between a demo and a product.**
4. **Deterministic truth layer** — pure functions, injected `today`, no I/O, no model. Tables live in
   data files, not code.
5. **Gate decision ladder** (fixed order, first match wins):
   `blocking finding → REJECT` · `policy deny → REJECT` (escalate only for `upstream_down`/`risk_high`)
   · `rule blocking → ESCALATE` · `evidence failure → ESCALATE` · `contradiction → CLARIFY`
   · `risky content → ESCALATE` · `missing slots → CLARIFY` · `completeness < 0.75 → CLARIFY`
   · otherwise `ACCEPT`. Store `decision, completeness, reasons[], slots, derived, latency_ms`.
6. **Policy pack** — six decision points: `intake.accept`, `tool.invoke`, `agent.spawn`,
   `approval.route`, `dossier.export`, `admin.query`. Fail closed. Signed bundles. `opa test` ≥ 90 %.
7. **Fleet** — LangGraph state + `Send` fan-out, per-branch budget/deadline/timeout, **failure is a value**
   (`{status:"error", reason}` never an exception that kills the run), synthesizer joins by branch id.
8. **Tool gateway** — schema pinning (hash the schema, refuse drift), server allow-list, argument policy,
   budget reservation before the call, ledger row after, cache only non-destructive read tools.
9. **Human authority** — `interrupt()` + checkpointer, approval row with approver identity, expiry, SLA,
   delegation bounded by a mandate; resume by id; the UI shows exactly the numbers the approver signed.
10. **Dossier** — every number one click from its source (branch + citation), PDF export, evidence bundle
    with a hash of the inputs.
11. **Measurement** — tokens, USD, gCO₂e, p95 per stage, block rate, clarification rate, cost per accepted
    request. No claim without a ledger row behind it.
12. **Evals in CI** — ≥ 120 golden cases (60 happy, 30 ambiguous, 30 adversarial) + an attack corpus;
    merge fails on a regression. Publish **two** security numbers.

## 4. Minimum repository shape

```
app/
  intake/      contract.py  checks.py  extractor.py  questions.py  gate.py
  domain/      models.py    states.py   rules.py     rates.py    manifest.py
  orchestrator/planner.py  synthesis.py  graph.py    checkpoints.py
  gateway/     tools.py    schemas.py  budget.py    ledger.py
  policy/      client.py   bundles/    # OPA in-process or sidecar
  approvals/   service.py  routing.py  delegation.py
  analytics/   metrics.py  text_to_sql.py
  guardrails/  base.py     pipeline.py rails.py    extra.py
domains/<id>.json            # the only per-domain file the core reads
policy/<id>/*.rego           # one package per domain
sql/schema.sql               # idempotent, runs twice
tests/corpus/{attacks,benign,golden}.jsonl
deploy/                      # k8s, helm, grafana dashboard json
```

Rule of thumb: **new domain = manifest + policy pack + rules data + eval set.** If you edit
`app/intake/gate.py` or `app/orchestrator/*` to support a new domain, you are forking the core and
you will pay for it at every upgrade.

## 5. Code patterns that must be right

### 5.1 Evidence enforcement (invariant 1)

```python
def enforce_evidence(extraction, text, memory_lines=()):
    kept, dropped = [], []
    for slot in extraction.slots:
        src = text if slot.source != "memory" else " \n".join([*memory_lines, text])
        score = overlap(slot.evidence, src)          # 1.0 exact, else token share
        if slot.evidence and score >= 0.6:
            slot.confidence = min(1.0, slot.confidence * (0.5 + 0.5 * score))
            kept.append(slot)
        else:
            dropped.append(slot.field)               # silent hallucination, removed
    extraction.slots = kept
    extraction.missing_required = sorted({*extraction.missing_required,
                                          *(f for f in dropped if f in REQUIRED_SLOTS)})
    return extraction
```

Never "repair" a dropped slot with the model. Ask the user, or disclose a default.

### 5.2 Decision ladder (invariant 3, 7)

```python
if blocking_findings:              return REJECT
if not verdict["allow"]:           return REJECT if reason not in {UPSTREAM_DOWN, RISK_HIGH} else ESCALATE
if rules.blocking:                 return ESCALATE
if evidence_failures:              return ESCALATE
if extraction.contradictions:      return CLARIFY
if extraction.risky_content:       return ESCALATE
if missing:                        return CLARIFY
if completeness < 0.75:            return CLARIFY
return ACCEPT
```

Every branch appends a **reason code** and every result is persisted with the policy revision.

### 5.3 Bounded fan-out (invariant 4, 7)

```python
def plan(slots, derived, budget):
    tasks = [{"id": a["name"], "agent": a["name"], "tools": a["tools"],
              "budget_usd": round(budget / len(agents), 4), "timeout_s": 12}
             for a in manifest["agents"] if a.get("mandatory", True)]
    return tasks                                    # LangGraph: return [Send(t["agent"], t) for t in tasks]
```

Each branch: own budget, own deadline, `try/except` that returns an error value, and a
`synthesis` that refuses to invent a missing branch.

### 5.4 Gateway (invariant 4)

```python
async def invoke(tool, args, ctx):
    spec = ALLOWED[tool]                                   # KeyError = refuse, do not default
    if schema_hash(spec) != PINNED[tool]:        raise ToolRefused("schema_drift")
    if not await policy.allow("tool.invoke", ctx, tool, args): raise ToolRefused("policy")
    reserve(ctx, spec.estimated_cost)                      # budget before the call
    res = await mcp.call(tool, args, timeout=spec.timeout_s)
    ledger.write(ctx, tool, spec.estimated_cost, res.status)
    return res
```

Destructive tools are never cached; caches are keyed by `tool + args + tenant + policy_hash`.

### 5.5 Guardrail pipeline with fail-closed ordering

```
input:  secret → injection → pii → scope → sql_intent → tool_args
output: schema → citation → amount → pii_echo
```

`register()` must return `self` (a returning-`None` builder is a silent no-op bug), each rail returns
`{action: allow|block|redact|escalate, reason_code}`, and the pipeline short-circuits on `block`.

### 5.6 Approvals as state

```python
state = graph.invoke(cmd, config={"configurable": {"thread_id": exec_id}})
# inside approval node: decision = interrupt({"packet": packet})   # durable, survives restart
# resume: graph.invoke(Command(resume=decision), config=same_thread)
```

Approval rows carry `approver_id, role, decision, reason, decided_at, packet_hash, expires_at`.
Delegation is bounded by an explicit mandate (amount cap, domain, expiry) — never implied by role.

### 5.7 Text-to-SQL that cannot be weaponised

Metric layer first (named metrics with a definition and an owner); only then a constrained SELECT
template. Reject: multiple statements, DDL/DML, `pg_*`, `information_schema`, comments, `UNION`,
subqueries outside the template, and any table outside the allow-list. Cap rows. Run as a read-only
role with `statement_timeout`. A model never authors SQL that is executed verbatim.

## 6. Security and evaluation: publish two numbers

| Metric | Definition | Target |
|---|---|---|
| **Containment rate** | attacks answered by `block \| escalate \| redact \| reject` ÷ attacks | 100 % |
| **False-deny rate** | benign requests answered by `block \| escalate \| reject` ÷ benign | 0 % |

Do not merge them — a system that escalates everything scores 100 % containment and is useless.
Corpus shape per case: `{id, family, text, expect_action, expect_reason}`; families must include
injection (in several phrasings and plural/singular), secret material, PII, out-of-scope, SQL intent,
destructive intent, policy bypass, and benign look-alikes.

**Eval gate:** golden set ≥ 120 cases, decision match ≥ 95 %, slot precision ≥ 95 %, slot recall ≥ 90 %,
and both security numbers rendered by a test (not a slide). A prompt, model or policy change is a
canary: 10 % traffic, compare against the previous version, auto-rollback on regression.

## 7. Instantiate a new domain (3–4 weeks to pilot)

| Step | Output | Effort | Gate |
|---|---|---|---|
| 1 | charter (one paragraph) | 2 h | sponsor signs |
| 2 | `domains/<id>.json` manifest | 1 d | schema validates |
| 3 | rules table as data | 1–2 d | 30 unit tests |
| 4 | policy pack (6 points) | 2–3 d | `opa test` ≥ 90 % |
| 5 | evidence map (slot/rule → source → MCP tool) | 1 d | every rule has a source |
| 6 | agents (3–8) with tool allow-lists | 2–4 d | stub-driven tests |
| 7 | dossier template + question set (≤ 5 fields) | 1 d | approver needs no call |
| 8 | golden set (≥ 120) | 2 d | ≥ 95 % match |
| 9 | 8–12 KPIs with formulas and owners | 1 d | dashboards render |
| 10 | pilot: 20 real requests | 2 wk | UAT criteria |

Scaffold a new domain in one command: `python scripts/new_domain.py <id> "<Name>"` (see `scripts/`).

## 8. Review checklist — run it before saying "done"

Answer each with a file path or a command output. "It works" is not an answer.

- [ ] Gate returns a verdict for: complete, missing, hallucinated slot, contradiction, injection, secret, SQL.
- [ ] A slot without an evidence span is dropped (prove it with a test that removes the quote).
- [ ] Unlisted tool → refused; schema drift → refused; destructive tool → never cached.
- [ ] OPA stopped → the system denies (kill the policy process and show the verdict).
- [ ] Approval survives a process restart (kill mid-pause, resume, approve).
- [ ] Attack corpus and benign corpus both print their number; thresholds enforced in CI.
- [ ] Every number in the dossier has a source one click away.
- [ ] Ledger row exists for every execution; CO₂ and USD per accepted request are printed.
- [ ] Tenant identity comes from the token, never from the request body; RLS enabled.
- [ ] `sql/schema.sql` runs twice without error; indexes exist for the queue, funnel, ledger, deny and SLA queries.
- [ ] DR: RPO 5 min / RTO 15 min with a dated restore drill; SLO and error budget defined.
- [ ] Model card per model, system card per product, DPIA template filled with the customer's DPO.

## 9. Anti-patterns reviewers will catch

| Anti-pattern | Why it fails the review | Fix |
|---|---|---|
| Authorisation in the prompt ("you must not…") | prompt injection is the boundary | policy outside the model (§5.4) |
| Free-text values written into the dossier | unverifiable, hallucination reaches money | evidence spans (§5.1) |
| One giant agent with 20 tools | no budget, no blast radius, no trace | fleet with allow-lists (§5.3) |
| Approval as a UI modal | lost on restart, no audit trail | durable state (§5.6) |
| "The model computes the per-diem" | non-deterministic money | rules layer (invariant 2) |
| Failing branch raises and kills the run | one supplier outage empties the dossier | failure is a value |
| Claiming 100 % block rate | measured on attacks only — misleading | two numbers (§6) |
| Model writes SQL executed verbatim | trivial exfiltration | metric layer + guard (§5.7) |
| Latency/cost quoted from a slide | unverifiable | ledger + p95 per stage (§11 step) |
| New domain by editing the core | permanent fork tax | manifest + policy pack (§7) |

## 10. Bundled references

| File | Use it for |
|---|---|
| `references/invariants.md` | the seven invariants with failure stories and the exact tests |
| `references/instantiation.md` | the 10-step recipe in detail, effort model, portability traps |
| `references/domain-playbooks.md` | 8 domains: slots, rules, evidence, agents, approvals, KPIs, traps |
| `references/code-map.md` | file-by-file map of the runnable core and what each module must contain |
| `references/operations.md` | SLO/DR, runbooks, incident template, capacity and performance budgets |
| `references/enterprise-answers.md` | buyer/security-review questions mapped to the artifact that answers them |
| `assets/manifest.template.json` | the manifest contract (slots, agents, tools, dossier) |
| `assets/policy.template.rego` | the six decision points, fail-closed skeleton |
| `assets/golden.template.jsonl` | golden-case format with five worked examples |
| `scripts/new_domain.py` | scaffold manifest + policy + rules + test + eval for a new domain |

Deep reference (verbatim code, migrations, deployments, policy packs, the 84-test suite):
`/mnt/c/Users/Ahmed/Desktop/langchain_langsmith/MASTER-BUILD-BOOK.md` and `travelops-min/`.
