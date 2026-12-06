# Backend design — Python 3.12, FastAPI, asyncpg

## 1. Layering (and what may not cross a layer)

```
app/
  api/          routers: parse, authorise, call one service, shape the response   (no SQL, no logic)
  services/     use cases: gate, execute, approve, ask, export                    (no HTTP, no SQL strings)
  domain/       pure functions: rules, states, money, slots                       (no I/O at all)
  repo/         SQL: one module per aggregate, returns typed rows                 (no business rules)
  platform/     db pool, redis, opa client, config, auth, telemetry, outbox
  workers/      outbox consumer, retention job, KPI rollup, webhook delivery
```

Rules: `api` may import `services`; `services` may import `domain` and `repo`; `repo` imports only
`platform`; `domain` imports nothing. A circular import is a design error, not a packaging problem.

## 2. Request lifecycle (`POST /api/v1/requests`)

```
1 auth        OIDC JWT → Principal(tenant, user, roles, grade)        3 ms
2 idempotency Redis SETNX (tenant, client_request_id) 24 h           <1 ms
3 validate    pydantic: text 1..4000, lang, client_request_id        <1 ms
4 persist     insert request (status=received) + outbox(request.created)  4 ms
5 gate        checks → extract (evidence) → rules → policy → verdict  300-900 ms
6 persist     insert validation + decision + ledger
7 branch      accept → enqueue execution; clarify → return question; reject/escalate → return reason
8 respond     201 with {request_id, decision, question|dossier_url}
```

Everything after step 5 is idempotent: a retry re-uses the same `request_id` and the same verdict.

## 3. Error taxonomy (one shape, always)

```json
{ "error": { "code": "policy_denied", "message": "role_capability",
             "request_id": "…", "details": {"point": "tool.invoke", "reason": "role_capability"} } }
```

| HTTP | `code` | When |
|---|---|---|
| 400 | `invalid_payload` | schema violation (pydantic) |
| 401 | `unauthenticated` | missing/expired token |
| 403 | `tenant_scope` / `role_capability` | token valid, action not allowed |
| 404 | `not_found` | unknown id **or** another tenant's id (never distinguish — no enumeration) |
| 409 | `conflict` | duplicate `client_request_id` with different body |
| 422 | `gate_rejected` | gate returned `reject` (body carries the reason code) |
| 429 | `rate_limited` | per-tenant limit; `Retry-After` set |
| 503 | `engine_unavailable` | OPA or DB down — fail closed, never "allow" |

Never return a stack trace, a SQL string, or a model prompt. Log `request_id` on every line.

## 4. Concurrency and durability

| Concern | Decision |
|---|---|
| DB access | `asyncpg` pool (`min 2`, `max 10` per pod), `statement_timeout` 5 s, `lock_timeout` 1.5 s |
| Long work | never in the request path: `executions` are dispatched by the outbox worker |
| Fan-out | LangGraph `Send`, one branch per agent, per-branch budget and timeout |
| Failure | a branch returns `{status: "error", reason}` — an exception is a bug, not a design |
| Approvals | `interrupt()` + checkpointer; resume by `thread_id` after any restart |
| Outbox | `select … for update skip locked` with `attempts < 8`, exponential backoff |
| Retries | idempotency key on writes; `Idempotency-Key` honoured on POST |
| Shutdown | SIGTERM → stop accepting → drain 25 s → close pool |

## 5. Configuration

`BaseSettings` from env only, `ENV ∈ {dev, staging, prod}`, no config file secrets. Production requires
`DATABASE_URL`, `REDIS_URL`, `OPA_URL`, `VAULT_ADDR`, `OIDC_ISSUER`, `OIDC_AUDIENCE`. Startup fails fast
if any is missing — a half-configured service that answers is worse than one that refuses.

## 6. Caching and limits

| Data | Store | TTL | Invalidation |
|---|---|---|---|
| Tool read results | Redis | 120 s | key includes `policy_hash` + tenant |
| OPA decisions | Redis | 30 s | busted on bundle revision change |
| Tenant settings | process memo | 5 s | on `settings.updated` event |
| Rate limits | Redis token bucket | 1 min window | per tenant + per route class |
| Idempotency | Redis SETNX | 24 h | — |

Never cache: destructive tool calls, authorisation results after a policy push, anything containing PII.

## 7. Observability contract

One span per stage (`auth`, `idempotency`, `gate`, `extract`, `rules`, `policy`, `persist`), attributes
`tenant`, `request_id`, `decision`, `tokens`, `cost_usd`. Metrics: `http_requests_total{route,status}`,
`gate_decision_total{decision}`, `gate_latency_ms` histogram, `branch_errors_total{agent}`,
`tool_calls_total{server,status}`, `approvals_pending`, `ledger_cost_usd_total{tenant}`.

## 8. Testing strategy (mapped to layers)

| Layer | Test style | Example |
|---|---|---|
| domain | pure unit, table-driven | per-diem for 12 city/grade pairs |
| repo | real Postgres (docker or CI service), transaction rollback per test | RLS blocks a cross-tenant read |
| service | in-process with stub model/MCP/OPA | gate ladder branches |
| api | `httpx.ASGITransport` | 401/403/404/409/422 shapes |
| contract | golden corpus (103 core tests) | decisions, containment, false-deny |
