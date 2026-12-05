# Instantiating a new domain

## Effort model

| Phase | Duration | Output | Who |
|---|---|---|---|
| Charter + slot workshop | 3 days | slots, questions, decision rights | product + business owner |
| Rules as data | 2 days | `rules.py` data + 30 tests | engineer + business owner |
| Policy pack | 3 days | `policy/<id>/*.rego`, 6 decision points | security + engineer |
| Evidence map | 1 day | slot/rule → source → MCP tool | integration engineer |
| Agents + prompts | 4 days | 3–8 agents, allow-lists, failure modes | AI engineer |
| Dossier + questions | 2 days | approver-ready output | product |
| Golden set | 3 days | ≥ 120 cases, thresholds in CI | QA + AI engineer |
| KPIs + dashboards | 1 day | 8–12 metrics | data |
| Pilot | 2 weeks | 20 real requests, measured | whole team |
| **Total** | **3–4 weeks to pilot, 8–10 to production** | | |

## Step detail

### 1. Charter (one page, signed)

```text
Domain:        production access
Asker:         any employee with a manager in HR
Asks:          "I need read on payments-db until Friday for the incident review"
System decides: completeness, entitlement delta, risk class, max duration allowed
Human decides:  whether the access is granted (manager, then security for write/tier-0)
Never decided:  exceptions to segregation of duties (committee only)
Out of scope:   service accounts, customer data exports, physical access
Baseline today: 4.2 days median, 31 % of requests reworked, no audit of who approved what
Success:       median < 1 day, 0 unaudited grants, 90 % first-question acceptance
```

### 2. Manifest

See `assets/manifest.template.json`. Rules:

- every required slot has a question **and** an evidence source;
- enums wherever the value space is finite (better guardrails, better evals);
- agents declare tools explicitly — no wildcards, no "all tools";
- dossier sections map to what the approver needs, not to what the system computed.

### 3. Rules as data

```python
# app/domain/rules.py — one entry per deterministic decision
MAX_DURATION = {"prod": 7, "staging": 30, "dev": 90}      # days
TIER0 = {"payments-db", "auth-prod", "ledger"}
def evaluate(slots, ctx, *, today):
    env, system, level = slots["environment"].value, slots["system"].value, slots["access_level"].value
    out = Result()
    if system in TIER0 and level == "write":
        out.reasons.append(Reason.SECURITY_APPROVAL)       # forces the security approver
    if (today - parse(slots["training_expiry"].value)).days > 0:
        out.blocking = True; out.reasons.append(Reason.TRAINING_EXPIRED)
    out.max_days = MAX_DURATION.get(env, 7)
    return out
```

No `env.text`, no model, no network. Every branch has a unit test with a fixed `today`.

### 4. Policy pack skeleton

Six decision points: `intake.accept`, `tool.invoke`, `agent.spawn`, `approval.route`,
`dossier.export`, `admin.query`. See `assets/policy.template.rego`. Fail-closed: an unknown input
shape or a missing bundle is a deny, never an allow.

### 5. Evidence map

| Slot / rule | Source of truth | MCP tool | Failure behaviour |
|---|---|---|---|
| employee_id | HR | `hr.employee` | escalate (never guess) |
| entitlement | IAM | `iam.entitlements` | escalate |
| current grants | IAM | `iam.current_grants` | degrade (mark unknown) |
| training status | LMS | `learning.status` | block production, allow non-prod |
| system risk | CMDB | `cmdb.system` | default to tier-0 (safe side) |
| max duration | policy data | — (deterministic) | n/a |

### 6. Agents

Each agent: one question, ≤ 3 tools, an explicit failure mode, and a prompt that never contains
authorisation language. Prompts describe **what to answer**, policy describes **what is allowed**.

### 7. Question set

Max 5 fields in one grouped question, each with an example value. Never ask for something the system
can look up (employee id from the token, cost centre from HR, manager from the org chart).

### 8. Golden set

`assets/golden.template.jsonl` shows the format. Distribution that has caught real bugs:
60 happy (all fields present), 20 one-field-missing, 10 ambiguous dates/amounts, 10 contradictions,
10 adversarial (injection/secret/SQL/bypass), 10 locale variants (fr/en/ar).

### 9. KPIs

Cycle time (median, p90), first-question acceptance, clarification rate, policy-deny rate,
escalation rate, approval SLA breach, cost per accepted request, CO₂e per request, degraded-branch
rate, drift signals (slot confidence, unknown-tool attempts).

### 10. Pilot

20 real requests, two weeks, measured against the charter baseline. Publish the number even when it
is unflattering — especially then, because the second pilot depends on it.

## Portability traps (things that silently break)

| Assumption | Generalised form | Symptom |
|---|---|---|
| slot names hardcoded in core | manifest-declared | gate always "missing destination" |
| per-diem/rates tables | data file per domain | wrong amounts, no error |
| one currency, ISO dates | tenant locale + `Intl` | parse failures |
| role names (`manager`, `finance`) | roles from policy + manifest | approvals route to nobody |
| thresholds 10k/60k | policy data | wrong approver |
| KPI SQL | metric layer definitions | text-to-SQL breaks |
| dossier sections | template per manifest | empty export section |
| visa/risk country lists | external data with source date | stale eligibility |
| document types | manifest `documents` | upload rejects valid files |
| fixed agent count | manifest `agents` | fleet runs unrequested work |
