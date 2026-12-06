# Database design — PostgreSQL 16

## 1. Model at a glance

```
tenants ─┬─ users ── requests ─┬─ validations
         │        │            ├─ clarifications
         │        │            └─ executions ─┬─ agent_runs ── tool_calls
         │        │                           ├─ approvals
         │        │                           ├─ documents
         │        │                           └─ events
         ├─ cost_centres ── requests
         └─ usage_ledger, policy_decisions, audit_chain, kpi_daily, admin_actions
```

Full DDL: `examples/sentinel-app/sql/schema.sql` (11 tables) + `sql/001-tenancy-audit.sql`
(tenants, users, cost centres, RLS, audit chain, indexes). Both are idempotent: running them twice is a test.

## 2. Table purposes (one line each, so nobody adds a duplicate)

| Table | Holds | Grows with |
|---|---|---|
| `tenants` | isolation root, region, limits, retention | customers |
| `users` | identity mirror (from IdP), roles, grade, cost centre | headcount |
| `requests` | the free text + slots + status | traffic |
| `validations` | gate verdict, completeness, reasons, bundle version | traffic |
| `clarifications` | the question asked and the answer received | ambiguity rate |
| `executions` | one run per accepted request, state, totals | traffic |
| `agent_runs` | one row per branch: status, latency, cost | traffic × agents |
| `tool_calls` | schema hash, args hash, policy decision, latency | traffic × tools |
| `policy_decisions` | six decision points, allow/deny, reason, bundle rev | traffic × points |
| `approvals` | approver, role, decision, packet hash, SLA | approvals |
| `documents` | uploaded files: sha256, size, type, retention | uploads |
| `events` | SSE replay log per execution | traffic |
| `usage_ledger` | tokens, USD, CO₂e, latency per call | traffic |
| `audit_chain` | prev_hash chain over decisions | traffic |
| `kpi_daily` | pre-aggregated counters | days |

## 3. The five indexes that carry the product

| Query | Index | Target |
|---|---|---|
| admin queue: "what must I validate?" | `(tenant_id, status, created_at desc) where status in (…)` | < 5 ms |
| KPI funnel by day | `(created_at desc) include (decision, completeness)` | < 20 ms |
| cost per tenant per day | `(tenant_id, created_at desc) include (estimated_cost, co2e_g)` | < 20 ms |
| deny forensics | `(created_at desc, point, reason) where allow = false` | < 20 ms |
| approvals due | `(sla_due_at) where state = 'pending'` | < 5 ms |

Verification is a ritual, not an opinion: `explain (analyze, buffers)` on each; reject `Seq Scan`,
`Rows Removed by Filter > 1000`, `shared read > 500`.

## 4. Tenancy: two lines of defence

1. **Application**: `tenant_id` comes from the verified token; every query takes it as a parameter.
2. **Database**: RLS on every tenant table, enforced by a non-superuser role.

```sql
alter table requests enable row level security;
create policy requests_tenant on requests
  using (tenant_id = current_setting('app.tenant_id', true))
  with check (tenant_id = current_setting('app.tenant_id', true));
```

The pool sets `app.tenant_id` per transaction (`set local`), so a leaked connection cannot cross
tenants. A test proves it: a session with tenant A reading tenant B's row returns zero rows.

## 5. Transactions and isolation

| Operation | Isolation | Notes |
|---|---|---|
| create request + outbox row | READ COMMITTED, single transaction | outbox and entity commit together |
| gate verdict (validation + decision + ledger) | READ COMMITTED, single transaction | never a verdict without its ledger row |
| approval decision + execution resume | READ COMMITTED + `select … for update` on the approval | prevents double-approve |
| KPI rollup | REPEATABLE READ, read replica | analytics never blocks writes |

Money is `numeric(14,2)`; never float. Timestamps are `timestamptz`; the app never writes local time.

## 6. Migrations: expand → migrate → contract

1. **expand**: add nullable column / new table / new index `concurrently`;
2. **deploy** code that writes both shapes;
3. **backfill** in batches of 5 000 with a sleep, idempotent, resumable;
4. **contract**: drop the old column in a later release, after one full retention window.

Rules: no `alter table … set not null` without a `not valid` check first; every migration has a
`down`; migrations are files, not ORM autogenerate; the CI applies them twice to prove idempotency.

## 7. Retention and partitioning

| Data | Retention (default) | Mechanism |
|---|---|---|
| `requests`, `validations`, `executions` | 24 months | monthly partitions on `created_at` |
| `agent_runs`, `tool_calls` | 12 months | partition + drop |
| `events` | 30 days | delete job |
| `usage_ledger` | 36 months (finance) | archive to object storage |
| `audit_chain` | 7 years | append-only, WORM bucket copy |
| traces (LangSmith/OTel) | 30-90 days | platform retention |

Per-tenant overrides live in `tenants.retention`; the deletion job emits a certificate row.

## 8. Capacity maths (why the numbers are what they are)

```
rows/day        = requests × (1 + 1 + 1 + 4 agents + ~6 tool calls + 2 decisions)
                = 5 000 × 15 ≈ 75 000 rows/day ≈ 27 M rows/year
bytes/row       ≈ 400 B (jsonb included)         → ≈ 11 GB/year of hot data
indexes         ≈ 0.6 × table size               → ≈ 7 GB
ledger          ≈ 5 000 × 3 calls × 120 B        → ≈ 0.7 GB/year
connection need = pods(12) × pool_max(10) = 120  ≤ pgbouncer.max_client_conn(1000)
```

Read replicas: one for KPI/admin SQL, one for analytics backfills. PgBouncer in transaction pooling for
the API, session pooling for workers (migrations and advisory locks need session state).

## 9. Backup and recovery

WAL streaming to object storage, base backup nightly, `archive_timeout=60s` → **RPO ≤ 5 min**;
restore rehearesed quarterly with `deploy/dr/restore-drill.sh` → **RTO ≤ 15 min**. The drill checks row
counts *and* the audit hash chain, because a restored database that silently breaks the chain is worse
than a failed restore.
