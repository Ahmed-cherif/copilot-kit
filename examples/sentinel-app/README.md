# Sentinel — enterprise multi-agent intake and execution platform

The skeleton described by Part IX of *LangChain and LangSmith* (book-pro). One web
application, ten services, one gate before any spend.

## What it does

1. A requester types **free text**. No form.
2. The **intake gate** extracts the execution contract (slots with evidence spans and
   confidence), runs deterministic checks, asks MCP evidence questions, and decides:
   `accept`, `clarify`, `reject` or `escalate`.
3. If something is missing, the **clarification loop** asks one grouped question, offers
   disclosed defaults, and escalates to an admin when the user cannot answer.
4. If valid, the **orchestrator** (LangGraph, Postgres checkpointer) fans out to four
   specialist agents in parallel, each with its own budget and deadline.
5. Tools are reached only through the **MCP gateway**, which asks **OPA** for a decision,
   sandboxes the call and ledgers the cost.
6. Admins get a **control room**: queue counts, KPIs, a safe text-to-SQL surface and text
   commands with confirmation and audit.
7. Everything is traced in **LangSmith**; the release gate in CI blocks a regression.

## Layout

```text
app/
  main.py                 FastAPI edge: intake, execution, admin, health, websocket
  config.py               settings (pydantic-settings), env-driven
  intake/contract.py      request envelope, slots, validation result models
  intake/extractor.py     free-text slot extraction + deterministic checks
  intake/clarify.py       clarification state machine, question policy, escalation
  orchestrator/graph.py   LangGraph session: validate -> clarify -> plan -> fan-out
  orchestrator/specialists.py  research / data / policy / writer agents
  gateway/opa.py          policy client (fail closed, cached, audited)
  gateway/mcp_gateway.py  tool registry, schema pinning, sandbox, ledger
  analytics/text_to_sql.py    metric layer, sqlglot guard, read-only execution
  analytics/kpis.py       KPI rollup + queue counts
  platform/limits.py      Redis token bucket, idempotency keys, cache
  platform/events.py      event log, sequence numbers, replay
  platform/db.py          async Postgres access + migrations entry point
policy/sentinel.rego      intake, mcp, sql and admin policy points
sql/schema.sql            tables: requests, validations, clarifications, executions,
                          agent_runs, tool_calls, policy_decisions, usage_ledger, kpi_daily
deploy/k8s/               deployment, HPA, PDB, services, ingress
deploy/docker-compose.yml postgres, redis, opa, edge, workers
tests/                    guard, validator and rate-limiter tests
```

## Run it

```bash
cd sentinel-app
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt

# local dependencies
docker compose -f deploy/docker-compose.yml up -d postgres redis opa

export DATABASE_URL=postgresql+asyncpg://sentinel:sentinel@localhost:5432/sentinel
export REDIS_URL=redis://localhost:6379/0
export OPA_URL=http://localhost:8181
export LANGSMITH_TRACING=true LANGSMITH_PROJECT=sentinel-dev

psql "$DATABASE_URL" -f sql/schema.sql
opa run --server --addr 0.0.0.0:8181 policy/
uvicorn app.main:app --reload
```

Then:

```bash
# 1. submit free text
curl -s localhost:8000/api/v1/requests -H 'content-type: application/json' \
  -d '{"text":"summarise last quarter revenue by country for the board pack",
       "client_request_id":"demo-1"}'

# 2. admin asks a question in plain language
curl -s localhost:8000/api/v1/admin/command -H 'content-type: application/json' \
  -d '{"text":"how many requests are waiting?"}'

# 3. trace, KPI, and the event stream
curl -s localhost:8000/api/v1/requests/<id>
curl -s localhost:8000/api/v1/admin/kpis
curl -s "localhost:8000/api/v1/executions/<id>/events?since=0"
```

## Mapping to the book

| Code | Chapter |
|---|---|
| `app/intake/extractor.py` | 47, 47b — free-text intake, slot extraction |
| `app/intake/clarify.py` | 48 — clarification loop, escalation, admin commands |
| `app/orchestrator/graph.py` | 49 — durable parallel session |
| `app/orchestrator/specialists.py` | 50 — agent mesh and A2A delegation |
| `app/gateway/mcp_gateway.py` | 51 — MCP gateway |
| `app/gateway/opa.py`, `policy/` | 52 — policy as code |
| `app/analytics/text_to_sql.py` | 53 — guarded text-to-SQL |
| `app/analytics/kpis.py` | 54 — control room |
| `app/platform/limits.py`, `app/platform/events.py` | 46, 55 — caching, limits, events |
| `deploy/k8s/`, `deploy/docker-compose.yml` | 46, appendix T — production topology |

## Production notes

- Edge rate limits and idempotency live in Redis; the Postgres checkpointer is the system
  of record; the control plane never blocks a model call.
- The policy client fails closed with `engine_unavailable` and uses the last known good
  bundle; every decision records `bundle_version`.
- Text-to-SQL runs under a read-only role with a statement timeout, a row cap and a
  tenant predicate enforced by the AST guard.
- Carbon is an estimate with a methodology version, not a measurement.
