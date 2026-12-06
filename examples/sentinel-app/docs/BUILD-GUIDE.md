# Build Guide — how to build and extend Sentinel (written for an LLM with limited context)

This file is the operating manual for the codebase. If you are an AI assistant asked to
extend Sentinel, read this file first, then the file you must change, then the chapter it
maps to. Do not invent APIs: every signature used here was verified against the vendors'
own documentation.

## 0. The one-paragraph summary

Sentinel is a FastAPI web application. A requester submits **free text**. The intake gate
(`app/intake/extractor.py`) extracts an execution contract, runs deterministic checks and
decides `accept | clarify | reject | escalate`. When information is missing, the
clarification loop (`app/intake/clarify.py`) asks one grouped question, offers disclosed
defaults, and escalates to an admin when the user cannot answer. Accepted requests run in
a durable LangGraph session (`app/orchestrator/graph.py`) that fans out to four specialist
agents in parallel. Tools are reached only through the MCP gateway
(`app/gateway/mcp_gateway.py`), which asks OPA (`app/gateway/opa.py`, `policy/`) for a
decision, sandboxes the call and ledgers the cost. Analytics uses a metric layer plus an
AST guard (`app/analytics/text_to_sql.py`). Admins read KPIs (`app/analytics/kpis.py`) and
can act by typing (`handle_admin_command`). Every decision is auditable.

## 1. Non-negotiable invariants

1. **The model never authorises anything.** OPA decides; the model only proposes.
2. **Nothing runs before the gate.** `accept` is the only decision that leads to execution.
3. **The tenant comes from the token**, never from the request body.
4. **Every denial has a named reason** (`tenant_scope`, `budget_exceeded`, `missing_required`,
   `role_capability`, `write_attempt`, `approval_required`, `engine_unavailable`).
5. **Every side effect is idempotent** — keyed by request id — because LangGraph replays
   interrupted branches.
6. **The policy engine fails closed.** If OPA is unreachable the answer is `engine_unavailable`.
7. **Tool results are untrusted.** They are capped, redacted and never authorise a local call.
8. **Free-text slots carry evidence.** A slot without an evidence span is an inference and
   may not authorise anything.
9. **Defaults are disclosed.** Every assumed value appears in the execution record.
10. **SQL is read-only, single-statement, tenant-scoped and row-capped** before execution.

## 2. Verified API reference (do not guess)

```python
# LangChain 1.x — agent creation
from langchain.agents import create_agent
agent = create_agent(
    model="openai:gpt-5.4-mini",
    tools=[...],
    system_prompt="...",                  # not "prompt="
    middleware=[...],
    checkpointer=checkpointer,
)
# structured output: either response_format on the agent (the result lands in the
# agent state under "structured_response"), or model.with_structured_output(MyModel)

# LangGraph
from langgraph.graph import StateGraph, START, END
from langgraph.types import Send, interrupt, Command
builder = StateGraph(State)
builder.add_node("specialist", fn)
builder.add_conditional_edges("plan", fan_out)     # fan_out returns [Send(...), ...]
graph = builder.compile(checkpointer=PostgresSaver.from_conn_string(DB_URL))
graph.invoke(state, config={"configurable": {"thread_id": session_id}})
graph.invoke(Command(resume=value), config={"configurable": {"thread_id": session_id}})

# LangSmith
os.environ["LANGSMITH_TRACING"] = "true"
os.environ["LANGSMITH_API_KEY"] = "..."
os.environ["LANGSMITH_PROJECT"] = "sentinel-prod"
from langsmith import traceable, evaluate, Client

# MCP (the book's 1.x line; current deployments expose the same operations through
# MultiServerMCPClient in langchain-mcp-adapters)
from langchain.mcp import MCPAdapter

# A2A (latest released specification is 1.0.0; earlier: 0.3.0, 0.2.6, 0.1.0)
# JSON-RPC over HTTPS: message/send, tasks/get, tasks/cancel
# task states: submitted, working, input-required, completed, failed, canceled
# results are artifacts, not conversation text

# OPA
import rego.v1                 # Rego v1 syntax: `if`, `contains`
default allow := false
POST /v1/data/sentinel/intake   body: {"input": {...}}
opa check --strict policy/ && opa test policy/ --coverage --threshold=90
```

Official documentation index files (fetch before you rely on any link):
`https://docs.langchain.com/llms.txt`, `https://modelcontextprotocol.io/llms.txt`,
`https://pydantic.dev/llms.txt`, plus `https://a2a-protocol.org/latest/specification/`
and `https://www.openpolicyagent.org/docs/latest/`.

## 3. File map with the rule that governs each file

| File | Owns | Never do |
|---|---|---|
| `app/config.py` | every environment knob | hard-code a URL or a key |
| `app/intake/contract.py` | the request contract, slot model, question templates | change a slot name without updating the templates |
| `app/intake/extractor.py` | extraction, deterministic checks, the decision | let the model set `decision` alone |
| `app/intake/clarify.py` | question policy, escalation packet, admin intents | allow an intent outside `ALLOWED_INTENTS` |
| `app/orchestrator/graph.py` | graph shape, fan-out, routing | put a side effect in a node that interrupts |
| `app/orchestrator/specialists.py` | agent contracts, planner, A2A delegator | let a peer widen your scopes |
| `app/gateway/opa.py` | the only policy caller | ever fall back to `allow=True` |
| `app/gateway/mcp_gateway.py` | tool registry, schema pinning, sandbox, ledger | let the model choose a server |
| `app/analytics/text_to_sql.py` | metric layer, AST guard, masking | execute SQL before `guard_sql` |
| `app/analytics/kpis.py` | KPI SQL and the admin answerer | interpolate admin text into SQL |
| `app/platform/db.py` | persistence | write a migration by hand at runtime |
| `app/platform/limits.py` | rate limits, idempotency, cache | key a cache without tenant and version |
| `app/platform/events.py` | the event contract | emit an event type outside `EVENT_TYPES` |
| `policy/sentinel.rego` | the four policy points | remove `default allow := false` |
| `sql/schema.sql` | tables | change a column without a migration |

## 4. How to add things (recipes)

### 4.1 A new specialist agent

1. Add its contract to `SPECIALIST_CONTRACT` in `app/orchestrator/specialists.py`.
2. Implement the class with `name`, `run(task, request, budget, gateway, ctx) -> AgentResult`.
3. Register it in `AgentRegistry`.
4. Make the planner emit a task for it in `Planner.plan`.
5. Register only the tools it needs in the MCP registry, with an OPA role mapping.
6. Add one test: the agent returns findings, artifacts and citations, and never raises.

### 4.2 A new tool

1. Add a `ToolSpec` to the registry with a **schema hash** (the gateway refuses drift).
2. Add the tool name to `role_tools` in `policy/sentinel.rego` for the roles allowed.
3. Write one Rego test: unknown role denied, allowed role allowed.
4. If the tool is destructive, set `destructive=True` and require an approval context.
5. Write one gateway test: denied before execution when the policy says no.

### 4.3 A new policy point

1. Create a package in `policy/sentinel.rego` (for example `package sentinel.billing`).
2. Use `default allow := false` and a named `reason` per denial.
3. Add positive **and** negative tests in `policy/sentinel_test.rego`.
4. Call it through `Policy.decide(payload, point="sentinel/billing")` — never a second
   HTTP client.
5. Record the decision in `policy_decisions` with `bundle_version`.

### 4.4 A new KPI

1. Add the definition to the table in `app/analytics/kpis.py` with its formula and owner.
2. Add a parameterised query to `QUESTIONS` or `KPI_*_SQL`.
3. Add the rollup column in `sql/schema.sql` (`kpi_daily`) and in `KPI_ROLLUP_SQL`.
4. Expose it through `answer()` only with a fixed query, never with user SQL.

### 4.5 A new domain (use case)

Use Appendix S of the book: write the contract fields, the ten highest-value OPA rules, the
tool allowlist, the metrics, and the arrival states. No new code is required for a new
domain; only configuration.

## 5. Commands

```bash
# dependencies
pip install -r requirements.txt

# local stack
docker compose -f deploy/docker-compose.yml up -d postgres redis opa
psql "$DATABASE_URL" -f sql/schema.sql
opa run --server --addr 0.0.0.0:8181 policy/

# run the edge
uvicorn app.main:app --reload

# tests (no network, no model required)
pytest -q tests/

# policy gate
opa check --strict policy/
opa test policy/ --verbose
opa test policy/ --coverage --threshold=90

# book
cd ../book-pro && python build/build_book.py --html && python build/check_sources.py
```

## 6. Definition of done for any change

- [ ] The change is covered by a test that runs without network or model access.
- [ ] Every new decision path has a named reason and an audit row.
- [ ] No secret, URL or model id is hard-coded outside `app/config.py`.
- [ ] Token cost and latency of the changed path are recorded in the ledger.
- [ ] The LangSmith dataset for that path is updated, and the CI gate still passes.
- [ ] The book chapter that documents the path is updated in the same commit.

## 7. Common failures and their fixes

| Symptom | Cause | Fix |
|---|---|---|
| `structured_response` missing | agent created without `response_format` | pass the schema, or use `with_structured_output` |
| Branch replays a side effect | missing idempotency key | key on request id, store the key in Redis |
| `engine_unavailable` in production | OPA sidecar not ready | readiness probe on the policy endpoint; keep the cached bundle |
| Guard rejects valid SQL | CTE not understood by the guard | extend the parser allowlist, never bypass the guard |
| Rate limit blocks the demo | default limit too low for a burst | raise the limit for the demo tenant, never disable the limiter |
| UI shows a spinner forever | event emitted but not persisted | write the event before publishing it |
| Cost number differs from the invoice | stale pricing table | bump `pricing_version` and re-run the rollup |
