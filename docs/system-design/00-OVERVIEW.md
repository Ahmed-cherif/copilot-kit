# System design — Python backend, PostgreSQL, web front end

One product, three layers, one contract. This folder is the design a new engineer reads in 40 minutes
and the one a reviewer challenges line by line.

```
browser (SPA / PWA)  ──HTTPS/JSON + SSE──▶  FastAPI backend  ──asyncpg──▶  PostgreSQL 16
        │                                        │  │
        │                                        │  └──OPA (policy)──Redis (limits|idempotency|cache)
        └──OIDC (PKCE)──▶ IdP                   └──workers (outbox) ──MCP servers / LLM providers
```

| Document | Answers |
|---|---|
| `01-BACKEND.md` | how the Python service is layered, how a request flows, how errors and concurrency are handled |
| `02-DATABASE.md` | the schema, the indexes and the query each one serves, tenancy + RLS, migrations, retention, capacity |
| `03-FRONTEND.md` | screens, routes, state, API client, auth, i18n/RTL, accessibility, performance budgets |
| `04-DIAGRAMS.md` | context, containers, components, sequence, ERD, state machine, deployment — all as Mermaid |
| `05-API-CONTRACT.md` + `openapi.yaml` | endpoints, payloads, status codes, error codes, pagination, idempotency |
| `06-ADRS.md` | the decisions and the alternatives that were rejected |
| `sql/001-tenancy-audit.sql` | the tables the design needs beyond `examples/sentinel-app/sql/schema.sql`, with RLS |

## The five design rules everything below obeys

1. **The model never authorises.** Policy (OPA) decides; the model proposes. No role check lives in a prompt.
2. **Tenant comes from the token**, never from the body; row-level security is the second line of defence.
3. **Nothing executes before the gate accepts.** `accept` is the only entry to the execution state machine.
4. **Writes are idempotent** on `(tenant_id, client_request_id)`; retries are safe by construction.
5. **Every number is a row.** Cost, latency, decision and approval are persisted before they are displayed.

## Non-goals

No microservice split before the monolith's p95 proves it necessary; no ORM for hot paths (explicit SQL,
typed results); no server-rendered UI in v1 (a PWA on the same JSON API); no feature flags for security
controls — those ship on or not at all.
