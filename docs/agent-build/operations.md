# Operations: SLO, DR, runbooks, performance budgets, incident comms

## 1. Service levels

| Commitment | Target | Measurement | Remedy |
|---|---|---|---|
| API availability | 99.9 % monthly (Business), 99.95 % (Enterprise) | successful non-5xx per 5-min bucket | 10 % of monthly fee per 0.1 % below, cap 30 % |
| Intake latency | p95 ≤ 1.5 s | server histogram | informational |
| Dossier completion | p95 ≤ 30 s | `executions` timestamps | informational |
| Support first response | P1 30 min, P2 4 h business, P3 1 business day | ticket timestamps | escalation matrix |
| Recovery | RPO ≤ 5 min, RTO ≤ 15 min | quarterly restore drill | — |
| Deletion | ≤ 30 days after contract end + certificate | offboarding runbook | certificate |

Exclusions stated up front: model-provider outages we fail over from within 30 min, customer network,
customer-supplied MCP servers we did not certify, force majeure.

## 2. Severity and incident comms

| Sev | Definition | Response | Updates |
|---|---|---|---|
| P1 | nobody can request/approve/book, or policy decisions are wrong | 30 min 24×7 | every 30 min |
| P2 | major function degraded for many users | 4 h business | every 2 h |
| P3 | single user or cosmetic | 1 business day | daily |
| P4 | question / change | 3 business days | on resolution |

```
[P1] TravelOps — approvals not resuming            started 14:02 UTC
Impact: approvals on tenant acme-bank are not resuming after decision; no data loss.
Cause (current): checkpointer connection pool exhausted; mitigation in progress.
Workaround: none required — decisions are queued and will apply automatically.
Next update: 14:32 UTC.  Commander: @oncall.  Status page: status.example
```

Also: a public status page with per-component state (API, orchestrator, approvals, policy, integrations)
and 90 days of history. Buyers check it before signing.

## 3. Runbooks (each ≤ 2 pages, each with a copy-paste command block)

| # | Runbook | Trigger | First action |
|---|---|---|---|
| R1 | API down | 5xx rate > 2 % for 2 min | `kubectl rollout status`; check OPA + DB connectivity |
| R2 | Approvals not resuming | pending approvals > 50 for 10 min | check checkpointer pool; drain restart; replay queue |
| R3 | Policy deny storm | deny rate > 10× baseline | check bundle version; roll back policy; confirm fail-closed |
| R4 | Supplier outage | branch error rate > 30 % | enable circuit breaker; dossier marks degraded; notify |
| R5 | Budget/quota exhausted | 429 for one tenant | raise quota or throttle; confirm no cross-tenant impact |
| R6 | Restore drill | quarterly | restore to clean namespace, run the smoke trip, record RTO |
| R7 | Prompt/model regression | eval delta > 2 pts | roll back canary; freeze promotion; open incident |

## 4. Performance budgets (opened as issues, not slides)

```python
LIMITS = {
    "gate_p95_ms": 1500, "gate_p99_ms": 2500,
    "dossier_p95_s": 30, "branch_p95_s": 12,
    "db_query_p95_ms": 25, "policy_decision_p95_ms": 40,
    "cache_hit_ratio_min": 0.55, "queue_age_p95_s": 60,
}
```

| Load | p95 intake | p95 dossier | Error rate | Pods | Verdict |
|---|---|---|---|---|---|
| 10 req/s + 5 dossiers | 0.6 s | 14 s | 0.0 % | 3/3 | pass |
| 40 req/s + 15 dossiers | 1.0 s | 20 s | 0.2 % | 4/6 | pass |
| 40 req/s + 25 dossiers | 1.3 s | 25 s | 0.7 % | 6/9 | pass (knee) |
| 60 req/s + 25 dossiers | 2.9 s | 41 s | 3.1 % | 8/9 (max) | fail → raise HPA |

Publish the **knee** and the first mitigation; a load test that never fails has not found the limit.

Connection topology: `pods × pool_max ≤ pgbouncer.max_client_conn`; transaction pooling for the API,
session pooling for workers; read replica for KPIs; `statement_timeout` 2.5 s on the read role.

Indexes that must exist: queue (`tenant_id, status, created_at`), funnel by day, ledger per tenant/day,
partial index on denies, and pending approvals by `sla_due_at`. Verify with
`explain (analyze, buffers)` — reject Seq Scan and `Rows Removed by Filter > 1000`.

## 5. Capacity and cost

| Quantity | Value (reference) | How to re-measure |
|---|---|---|
| Accepted request cost | $0.0097 | ledger sum ÷ accepted |
| Infra at 5 000 dossiers/day | ≈ $2 000 / month | cloud bill, one month |
| CO₂e per request | from ledger (`gco2e_g`) | provider factor × tokens |
| Cache hit (tool reads) | 55–65 % | Redis counters |

## 6. Backup, DR, and the drill that proves it

- Postgres PITR with WAL to object storage, RPO ≤ 5 min; nightly base backup.
- Redis is a cache + queue: durable claims live in Postgres (`outbox`), so Redis loss ≠ data loss.
- Restore drill quarterly: restore into a clean namespace, run the smoke trip, record real RTO/RPO,
  sign the report. An untested DR plan is a claim.
- Multi-region: single-region active with warm standby by default; document per-tenant residency
  before promising active-active.

## 7. Observability minimum

14 metrics, 14 panels: request rate by decision, gate latency (p50/p95/p99), branch error rate,
tool calls by server, policy decisions and denials, approval age and SLA breach, queue depth,
DB p95, cache hit ratio, tokens/USD/CO₂e per request, guardrail blocks by rail, and eval score
per model version. Alerts on: SLO burn, deny storm, approval backlog, branch error rate, budget
anomaly, policy bundle age.
