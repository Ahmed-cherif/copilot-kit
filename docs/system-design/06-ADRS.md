# Architecture decisions (ADR log)

Format: decision · why · what was rejected · the cost accepted.

**ADR-01 — Modular monolith, not microservices.** One FastAPI deployable with strict internal layers.
Rejected: 6 services from day one (network failures replace compile errors, and the team is small).
Cost: one deployment unit; mitigated by module boundaries and one queue for async work.

**ADR-02 — Explicit SQL via asyncpg, no ORM on hot paths.** Predictable queries, `explain analyze`
works on what actually runs. Rejected: SQLAlchemy ORM for everything. Cost: more boilerplate in `repo/`.

**ADR-03 — PostgreSQL as the only source of truth; Redis is a cache/limiter.** Rejected: Redis as the
queue of record. Cost: outbox pattern needed for reliable async work — implemented, tested with
`skip locked`.

**ADR-04 — Policy in OPA, never in prompts.** Six decision points, bundles signed, fail-closed.
Rejected: role checks in the system prompt. Cost: a second language (Rego) and a bundle pipeline.

**ADR-05 — Tenant from token + RLS.** Two independent lines of defence. Rejected: tenant filter as a
convention in repositories. Cost: a `set local app.tenant_id` per transaction; pool must reset it.

**ADR-06 — Human approval as durable state (`interrupt()` + checkpointer).** Rejected: an approval table
polled by a cron. Cost: state-machine complexity, paid once.

**ADR-07 — Evidence-enforced extraction.** A slot exists only with a quoted span. Rejected: confidence
thresholds alone. Cost: some legitimate inferences become questions (deliberate).

**ADR-08 — Failure is a value, not an exception.** Branch errors render as `degraded`. Rejected:
letting `gather(return_exceptions=True)` leak into the dossier. Cost: every consumer must handle the
degraded case — which is exactly the requirement.

**ADR-09 — SSE first, WebSocket as fallback.** Rejected: WebSocket-only. Cost: replay via `since` cursor;
a small `events` table.

**ADR-10 — React + Vite PWA, no SSR.** Same JSON API, static assets on a CDN, no CORS (same origin).
Rejected: Next.js SSR (a Node runtime for a form). Cost: no server-rendered first paint; mitigated by
a small bundle and a skeleton.

**ADR-11 — Idempotency on `(tenant_id, client_request_id)` + `Idempotency-Key`.** Rejected: "the client
will not retry". Cost: one unique index and a 409 path.

**ADR-12 — Read replicas for analytics only.** KPI and admin SQL never touch the primary. Rejected:
one database for everything. Cost: replica lag must be acknowledged in the UI ("as of HH:MM").

**ADR-13 — Money as `numeric`, time as `timestamptz`, ids as `uuid`.** Rejected: floats and local time.
Cost: explicit serialisation at the boundary.

**ADR-14 — Vault for secrets, dynamic database credentials, Transit for field encryption.** Rejected:
Kubernetes Secrets as the long-term store. Cost: a Vault dependency on the start path (fail closed).
