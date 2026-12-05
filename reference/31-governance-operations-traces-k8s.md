# 31 — Governance operations: policy lifecycle, trace and log pipeline, Kubernetes

The document an operator keeps open. It answers three questions in order: **how policy
changes safely**, **where every decision is recorded and how to read it back**, and **how
this runs as containers with probes, quotas and network rules**.

---

## 1. The policy lifecycle

```
author  → policies/gatecheck.rego (reviewed like code)
        → POST /admin/policy/push   (token required; writes the file FIRST)
        → OPA engine updated        (no restart; parity recomputed)
        → GET /admin/opa            (in_sync = file == engine)
        → audit row: policy.push
```

**Four rules that make this safe**

| Rule | Why |
|---|---|
| **File first, then engine** | the repository is the source of truth; a running engine that diverges from git is a bug, not a deployment |
| **No fail-open** | engine unreachable ⇒ embedded parser ⇒ code defaults, in that order, and the third is a *drift oracle* that is compared in CI, never trusted at runtime |
| **Parity is reported, not assumed** | `/admin/opa` answers `in_sync: true/false`; a mismatch is the first thing to check after a push |
| **A grant that does not reach the file is not a grant** | otherwise the next restart silently revokes what the admin just approved |

### Rollback

```
git revert the policy commit  → POST /admin/policy/push  → verify in_sync → audit row
```

Rollback is a normal push. There is no "engine-only" edit path on purpose: an emergency edit
that bypasses git is how an incident becomes an unauditable one.

### Grant / revoke without a restart

`POST /admin/access/grant` → validates → writes `gatecheck.rego` → pushes to OPA → audits.
The next `decide()` sees it. **Proof to show a reviewer:** grant a tool, call it (200),
revoke it, call again (403) — same process, same second, no restart.

---

## 2. The trace and log pipeline

Three records of the same event, with different lifetimes and different readers:

| Store | Lifetime | Reader | Purpose |
|---|---|---|---|
| **Audit ring** (`gateway.AUDIT_LOG`) | process | `/audit`, console | fast path, newest first, bounded (`GATECHECK_AUDIT_MAX`) |
| **Audit table** (SQLite/Postgres) | durable | `/admin/logs`, CSV export, SQL | the record; rehydrated into the ring at boot |
| **LangSmith run** (`@traceable decide`) | per retention policy | trace tree, experiments | the causal view: inputs, outputs, latency, metadata, feedback |

### What a decision record contains

```json
{"ts": 1795692311.42, "tenant_id": "tenant-a", "role": "viewer",
 "tool": "delete_records", "allowed": false,
 "reason": "role 'viewer' lacks 'delete_records'", "rule": "tenant-a.viewer.deny",
 "flags": ["destructive"]}
```

`rule` is the join key between the three stores: it is the same string in the audit row, in
the LangSmith run's `process_outputs`, and in the scorecard's per-class breakdown.

### Reading it back

```bash
GET  /audit?n=50                     # newest decisions (ring)
GET  /admin/logs?limit=200           # durable rows          (token)
GET  /admin/logs.csv                 # export for evidence   (token, formula-safe)
GET  /scorecard.json                 # block-rate / false-denial over the corpus
GET  /provenance                     # is tracing actually on, and is the collector alive
```

### Failure modes and what the operator does

| Symptom | Cause | Action |
|---|---|---|
| `/readyz` → `collector_reachable: false` | LangSmith endpoint down | traces are dropped, decisions unaffected; check the collector/agent, then `/provenance` |
| `/audit` empty right after a restart | ring not hydrated | should not happen — `hydrate_audit()` runs in lifespan; check the boot log line |
| `in_sync: false` | engine edited out of band | `POST /admin/policy/push` to restore, then find who edited it |
| `503` on `/feedback` | LangSmith not configured | expected without a key; the decision path is unaffected |
| Decision latency spike | OPA hop degraded | `/metrics` p95; co-locate OPA or enable the embedded mode deliberately, never silently |

### Retention and compliance

- Audit rows: unbounded growth today → set a retention job (partition by month, keep 13,
  archive to object storage). Not implemented; named.
- Trace retention: set on the LangSmith **project** (shorter for ticket-bearing sessions).
- PII: `PIIMiddleware` redacts in and out before the audit row is written; the row keeps the
  rule and the refusal, not the payload.
- Evidence pack for an auditor: `logs.csv` + `/scorecard.json` + the Rego files at the
  audited commit + LangSmith experiment results.

---

## 3. Kubernetes

`k8s/gatecheck.yaml` (9 manifests) + `k8s/data-tier.yaml` (7) + `kustomization.yaml`.

```
kubectl apply -k k8s/
```

### What is in the manifests

| Manifest | Purpose | Detail worth knowing |
|---|---|---|
| Namespace + ConfigMap + Secret | config by role, secrets by reference | `stringData` placeholders must be replaced before apply |
| Deployment `opa` | policy engine | started **EMPTY** — the app pushes the policy at boot; preloading causes "multiple default rules" |
| Deployment `gatecheck` | the app | `replicas: 1` — a correctness statement while the store is single-writer |
| PersistentVolumeClaim | `/data` | state + SQLite file; `strategy: Recreate` so two pods never share the file |
| Services | `opa:8181`, `gatecheck:80→8011` | cluster-internal only |
| **NetworkPolicy** | default-deny egress | allows DNS + OPA only: a future code path that forgets `netguard` still cannot reach the metadata endpoint |
| StatefulSet `postgres` | data tier | 5 Gi volume template, `pg_isready` readiness |
| Deployment `redis` | counters + cache | `--save "" --appendonly no`, `allkeys-lru` — a stale cache that survives a policy edit is a privilege escalation with a TTL |
| PodDisruptionBudget | one app pod always available | `minAvailable: 1` |
| ResourceQuota | namespace ceiling | 4 CPU / 8 Gi / 4 PVCs |

### Probes and hardening

```yaml
readinessProbe: GET /readyz     # policy loaded, model credential, verified servers, state writable,
                                # collector reachability (reported, never gating)
livenessProbe:  GET /healthz    # process alive; deliberately does NOT check dependencies,
                                # or an OPA blip would restart a healthy app
securityContext: runAsNonRoot · readOnlyRootFilesystem · drop ALL capabilities
```

### Before applying on a real cluster

1. Replace the Secret placeholders (`GATECHECK_SECRET`, admin password, provider key, LangSmith key).
2. `docker build -t <registry>/gatecheck:<tag> . && docker push` — the Deployment references
   `gatecheck:local`, which only exists on a node that built it.
3. Ingress with TLS + OIDC in front of the Service; the app trusts a `Bearer` token, so the
   ingress must forward `Authorization`.
4. **Do not raise `replicas`** until Postgres is the checkpointer and Redis holds the budget
   counters — two replicas that each believe they own the full ceiling is how a budget
   silently doubles.
5. `kubectl apply --dry-run=server -k k8s/` first. **Never applied here: no cluster and no
   Docker daemon in the build environment.** The YAML is parser-validated, not server-validated.

### The scale-out path, in order

```
1. Postgres behind GATECHECK_DB_URL   (state, audit, users, checkpointer)
2. Redis for budget counters + cache  (INCR/EXPIRE; reserve, don't observe)
3. replicas: 2 + HPA                  (now meaningful)
4. audit ring becomes a read-through cache over Postgres
```

Acceptance for step 1 is already written: **the full test suite passes with the SQLite file
deleted.**

---

## 4. Runbooks

**Deny storm** (a legitimate workflow suddenly 403s)
1. `/audit` → read the `rule` string; if `opa:*`, compare `/admin/opa` parity.
2. If `registry:*`, ask whether a server was quarantined or unverified.
3. If `argguard:*`, the arguments changed shape — that is the guard working.
4. Fix forward with a policy commit, never an engine-only edit.

**Collector down** — decisions keep working; traces are lost. Check `/readyz`, restart the
collector, confirm `/provenance` shows `available: true`. Do not restart the app for this.

**Suspected compromised agent** — `POST /admin/security/quarantine` (token). The registry
gate refuses its tools **before any policy**, even for an admin. Findings are audited as
`reviewer:<kind>` and appear in `GET /admin/security`.

**Key rotation** — `GATECHECK_SECRET` rotation invalidates every issued token (they die with
the process if unset). LangSmith keys are per workspace; rotate without redeploying the app
by updating the Secret and rolling the Deployment.

---

## 5. Compliance evidence, mapped

| Requirement | Artifact |
|---|---|
| Decision is authorized by written policy | `policies/gatecheck.rego` at the audited commit |
| Every decision is recorded | audit table + `logs.csv` |
| Refusals are tested | `evals/attack_corpus.py`, `/scorecard.json` |
| Policy changes are reviewed | git history + `policy.push` audit rows |
| Least privilege on components | `k8s/gatecheck.yaml` securityContext, NetworkPolicy |
| Data boundary | tenant scoping, `_NEVER_RETURN`, PII middleware |
| Known weaknesses are declared | `28-vulnerability-register.md`, `30` review sheet |

**The sentence for an auditor:** *the audit table, the LangSmith run and the Rego rule that
fired are three views of one event, joined by the `rule` string — and `/scorecard.json` shows
how often that join fails to happen, which is never.*

---

## Official documentation refresh (verified 2026)

The Kubernetes and PostgreSQL documentation was re-read on 2026-12-05. Only pages that were
actually fetched are listed; each row is the source for the facts beneath it.

| Source | URL | What it settles |
|---|---|---|
| Horizontal Pod Autoscaler | https://kubernetes.io/docs/concepts/workloads/autoscaling/horizontal-pod-autoscale/ | the `autoscaling/v2` API, custom metrics, the sync period |
| HPA walkthrough | https://kubernetes.io/docs/tasks/run-application/horizontal-pod-autoscale-walkthrough/ | the manifest shape and the observed behaviour |
| Configuring a PDB | https://kubernetes.io/docs/tasks/run-application/configure-pdb/ | `minAvailable` and `maxUnavailable`, and what a budget protects |
| PDB API reference | https://kubernetes.io/docs/reference/kubernetes-api/policy/pod-disruption-budget-v1/ | the `policy/v1` fields |
| Pod disruptions | https://kubernetes.io/docs/concepts/workloads/pods/disruptions/ | voluntary against involuntary disruption |
| PostgreSQL hot standby | https://www.postgresql.org/docs/current/hot-standby.html | read-only standbys and the replication delay |
| PostgreSQL continuous archiving | https://www.postgresql.org/docs/current/continuous-archiving.html | WAL archiving, base backups and point-in-time recovery |

### Corrections and current facts

- **Scaling on custom or external metrics needs `autoscaling/v2`.** That API has been stable
  since Kubernetes v1.23, and the HPA controller polls every 15 seconds by default, so a
  metric sampled faster than that does not scale faster.
- **The controller takes the highest recommendation, not the average.** It considers all
  recommendations within the downscale stabilisation window and chooses the highest one in
  that window, so a second metric can only ever raise the target, never lower it.
- **A PodDisruptionBudget protects voluntary disruption only.** A node drain is covered; a
  crash, an eviction by the kubelet or a lost node is not, and the budget says nothing about
  availability during a failure.
- **`minAvailable` and `maxUnavailable` are mutually exclusive**, percentages round up, and
  the API server rejects overlapping budget selectors — two budgets that match the same pods
  are a configuration error, not a safety net.
- **PostgreSQL streaming replication is asynchronous by default.** There is a small delay
  between a commit on the primary and the change becoming visible on the standby, and a crash
  of the primary can lose transactions that were committed but not yet replicated.
- **A hot standby is strictly read-only.** Connections are read-only while the server is in
  standby mode, and the same query run on both servers at nearly the same time can return
  different results, so a standby is not a drop-in for the primary.
- **Point-in-time recovery needs WAL archiving and a base backup.** The documented method is to
  archive WAL continuously and keep a base backup; the database can then be restored to any
  point since that backup was taken, which is what a `pg_dump` alone cannot do.

### What to change in your implementation

- Move the HPA manifest to `autoscaling/v2` and base it on the metric actually measured — queue
  depth or in-flight requests — remembering that the controller takes the highest
  recommendation across metrics and reconciles every 15 seconds.
- Add a `policy/v1` PodDisruptionBudget for the API deployment and write in the runbook that
  it covers drains only; a crash is outside the budget, which is what the standby and the
  point-in-time recovery plan are for.
- Do not overlap budget selectors with each other or with another budget; the API server
  rejects the manifest rather than merging the two.
- If a standby is introduced, treat it as read-only and eventually consistent: read replicas
  serve reporting, not authorisation decisions that must see the last committed state.

```yaml
apiVersion: autoscaling/v2
kind: HorizontalPodAutoscaler
metadata:
  name: gatecheck-api
spec:
  scaleTargetRef:
    apiVersion: apps/v1
    kind: Deployment
    name: gatecheck-api
  minReplicas: 2
  maxReplicas: 6
  metrics:
    - type: Resource
      resource:
        name: cpu
        target:
          type: Utilization
          averageUtilization: 70
---
apiVersion: policy/v1
kind: PodDisruptionBudget
metadata:
  name: gatecheck-api
spec:
  minAvailable: 1
  selector:
    matchLabels:
      app: gatecheck-api
```
