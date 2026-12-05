---
applyTo: "deploy/**,sql/**,**/*.yaml,**/Dockerfile"
---
# Schema, deployment and operations

- `sql/schema.sql` must be idempotent: running it twice is a test, not a hope.
- Every table that holds tenant data has `tenant_id NOT NULL` and RLS enabled; the app connects with a
  role that cannot bypass RLS.
- Required indexes: queue (`tenant_id, status, created_at desc`), funnel by day, ledger per
  tenant/day, partial index on denies, pending approvals by `sla_due_at`. Any new query ships with
  `explain (analyze, buffers)` output in the PR — reject `Seq Scan` and `Rows Removed by Filter > 1000`.
- Connection maths: `pods × pool_max ≤ pgbouncer.max_client_conn`. Transaction pooling for the API,
  session pooling for workers. Read replica for KPIs and admin SQL; `statement_timeout` 2.5 s on reads.
- Deployment: health/readiness probes, `terminationGracePeriodSeconds ≥ 30`, PodDisruptionBudget,
  HPA on CPU + queue depth, secrets from the vault (never env literals), signed policy bundles.
- Failure directions are configuration, not accident: OPA unreachable = deny; checkpointer unreachable
  = refuse to start the run.
- Any manifest change includes the rollback command in the PR description.
