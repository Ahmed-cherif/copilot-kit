# 12 — Production Observability Runbook (LangChain + LangSmith + LangGraph)

> **Service:** `support-agent` — multi-tenant RAG agent (`create_agent` + LangGraph checkpoints + LangSmith tracing).
> **Audience:** on-call engineers, SRE, AI platform owners. **Owner:** AI Observability Guild. **Review:** quarterly or after any SEV1/SEV2.
> **Verified stack:** `langchain>=1.0`, `langsmith>=0.4`, `langgraph>=1.0`, Python 3.11+.
>
> Every query, filter, and snippet here is executable. If a number disagrees with a dashboard, the
> dashboard is wrong until proven otherwise — fix the dashboard, not the runbook.

---

## 1. Service map and telemetry contract

```
Client ─HTTP─> gateway ─> agent-api (FastAPI)
                            ├─ LangGraph runtime (thread state, checkpoints)
                            ├─ create_agent ──> model provider(s)
                            │     ├─ tool: kb.search      (vector store)
                            │     ├─ tool: crm.lookup     (internal API)
                            │     └─ tool: billing.refund (write, gated)
                            └─ guardrails: PII, injection classifier, output filter

traces  ──> LangSmith (chain / llm / tool / retriever runs, feedback)
metrics ──> OTel Collector ──> Prometheus ──> Grafana / Alertmanager
logs    ──> JSON stdout ──> Loki (indexed by trace_id, tenant_id_hash)
```

| Field | Lives in | Example | Rule |
|---|---|---|---|
| `trace_id` | LangSmith trace id, logs, metric exemplars | `8f14e45f-…` | the only join key across all three signals |
| `tenant_id` | metadata, logs | `acme-corp` | hashed in **metric labels** only |
| `session_id` | metadata + `configurable.thread_id` | `sess_9f2c…` | ties trace to LangGraph state |
| `user_id` | metadata (hashed on external export) | `usr_4821` | never in tags or metric labels |
| `environment` | tags + metadata + project name | `prod` | `dev`/`staging` never page |
| `model` | metadata + LLM `ls_model_name` | `gpt-5.5` | short id, no provider prefix |
| `prompt_version` | metadata + tag | `support-v14` | immutable, bumped on every prompt change |
| `release` | metadata (`GIT_SHA`) | `2026.02.1+a1b2c3d` | joins traces to deploy markers |

> **Cardinality rule:** tags and metric labels hold bounded enums only (`env:prod`,
> `model:gpt-5.5`); identifiers go in metadata and logs. A tag with 10k values breaks the filter UI.

---

## 2. SLOs and SLIs

Window: **rolling 28 days**, evaluated every 60 s. `staging` has no SLOs.

| # | SLI | Definition | Target | Source | Error budget |
|---|-----|------------|--------|--------|--------------|
| S1 | Availability | `1 − errored-or-timed-out root runs / all root runs` | **99.9%** | LangSmith root runs + gateway 5xx | 0.10% ≈ 40 min full outage |
| S2 | p95 latency | accept → final token, successes only | **≤ 8.0 s** | root run `latency` | 1% of requests |
| S3 | Tool error rate | failed tool runs / all tool runs, excluding classified `user_error` | **≤ 2.0%** | `run_type="tool"`, `status="error"` | 2% |
| S4 | Groundedness | judge score ∈ [0,1] on a 2% stratified sample | mean **≥ 0.94**, **≥ 95%** of samples ≥ 0.90 | feedback `groundedness` | 5% of samples |
| S5 | Cost / successful request | `sum(total_cost) / successes`, hourly | p50 **≤ $0.045**, p95 **≤ $0.075** | run cost + invoice | 110% of plan |
| S6 | Token efficiency | `output_tokens / (input+output)` | **0.12 – 0.30** band | token fields on LLM runs | 5% outside band |
| S7 | Trace completeness | gateway requests whose root run has all required metadata | **≥ 99.5%** | gateway ↔ LangSmith join | 0.5% |
| S8 | Usefulness | thumbs-up / (up + down) | **≥ 82%** | feedback `user_score` | 3 pts |

**Error-budget policy.** <50%: ship freely. 50–75%: freeze prompt/model changes. 75–100%: fixes and
rollbacks only. Exhausted: feature freeze, SEV2 review within 24 h.

**Burn rate** = observed error rate ÷ budget rate (`0.001` for 99.9%). Page on 14.4× over 1 h + 5 min
(2% budget), 6× over 6 h + 30 min (5%), ticket at 1× over 3 d (10%).

---

## 3. Alert thresholds and routing

**SEV1** = customer-visible outage or data exposure → page now. **SEV2** = SLO degraded → page.
**SEV3** = ticket next business day. **SEV4** = dashboard/backlog.

| # | Metric | Condition | For | Sev | Channel | Runbook |
|---|--------|-----------|-----|-----|---------|---------|
| A1 | `slo:availability:burn_rate` | > 14.4 | 5 m + 1 h | SEV1 | PagerDuty | [P1](#p1-latency-spike) |
| A2 | `slo:availability:burn_rate` | > 6 | 30 m + 6 h | SEV2 | PagerDuty | [P1](#p1-latency-spike) |
| A3 | `http_5xx_rate` | > 1% | 5 m | SEV1 | PagerDuty | [P2](#p2-error-rate-spike) |
| A4 | `agent_p95_latency_seconds` | > 8 | 10 m | SEV2 | Slack + PD low | [P1](#p1-latency-spike) |
| A5 | `agent_p95_latency_seconds` | > 15 | 5 m | SEV1 | PagerDuty | [P1](#p1-latency-spike) |
| A6 | `llm_ttft_p95_seconds` | > 2.5 | 10 m | SEV2 | Slack | [P1](#p1-latency-spike) |
| A7 | `tool_error_rate` | > 5% | 10 m | SEV2 | Slack + PD | [P2](#p2-error-rate-spike) |
| A8 | `tool_error_rate` | > 15% | 5 m | SEV1 | PagerDuty | [P2](#p2-error-rate-spike) |
| A9 | `provider_429_ratio` | > 2% | 5 m | SEV2 | Slack | [P6](#p6-provider-outage) |
| A10 | `provider_5xx_ratio` | > 1% | 5 m | SEV1 | PagerDuty | [P6](#p6-provider-outage) |
| A11 | `cost_per_request_usd` | > 1.5× 7-day baseline | 30 m | SEV2 | Slack `#ai-cost` | [P3](#p3-cost-anomaly) |
| A12 | `cost_per_request_usd` | > 3× baseline | 15 m | SEV1 | PagerDuty | [P3](#p3-cost-anomaly) |
| A13 | `tenant_daily_spend_ratio` | > 0.80 | 1 h | SEV3 | Slack | [P3](#p3-cost-anomaly) |
| A14 | `tenant_daily_spend_ratio` | ≥ 1.00 | 5 m | SEV2 | Slack + PD | [P3](#p3-cost-anomaly) |
| A15 | `tokens_per_request_p95` | > 30k | 15 m | SEV3 | Slack | [P3](#p3-cost-anomaly) |
| A16 | `groundedness_mean_1h` | < 0.88 or −0.05 vs 7 d | 1 h | SEV2 | Slack `#ai-quality` | [P4](#p4-hallucination--quality-regression) |
| A17 | `eval_canary_pass_rate` | < 0.95 | 1 run | SEV2 | Slack + PD | [P4](#p4-hallucination--quality-regression) |
| A18 | `pii_output_hits_total` | > 0 | instant | SEV1 | PD + security | [P5](#p5-pii-leak) |
| A19 | `injection_classifier_score` p99 | > 0.80 | 15 m | SEV2 | `#ai-security` | [P7](#p7-prompt-injection-suspected) |
| A20 | `injection_blocked_total` | > 50/h per tenant | 10 m | SEV2 | `#ai-security` | [P7](#p7-prompt-injection-suspected) |
| A21 | `trace_completeness_ratio` | < 0.995 | 30 m | SEV3 | Slack | [P2](#p2-error-rate-spike) |
| A22 | `agent_queue_depth` | > 200 | 5 m | SEV2 | Slack + PD | [P1](#p1-latency-spike) |
| A23 | `context_truncation_ratio` | > 5% | 30 m | SEV3 | Slack | [P4](#p4-hallucination--quality-regression) |
| A24 | `handoff_rate` | > 25% | 30 m | SEV3 | Slack | [P4](#p4-hallucination--quality-regression) |

**Routing.** ≥3 tenants on the same alert → declare platform-wide. Deploys in the last 30 min attach
the release SHA to the page. A18 bypasses suppression and notifies security simultaneously.

---

## 4. Dashboard layout specification

One dashboard per environment, default 24 h, variables `$tenant` and `$model`. Rows are ordered by
incident diagnostic value.

**Row 1 — golden signals**

| Panel | Viz | Query / source | LangSmith fields |
|---|---|---|---|
| P1 Volume | stat + sparkline | `sum(rate(agent_requests_total[5m]))` | root run count |
| P2 Availability | stat (1 h / 24 h / 28 d) | `1 − slo:error_ratio` | `status`, `error` |
| P3 Latency p50/p95/p99 | 3-line timeseries | gateway histogram | `latency` (root), `first_token_time` (llm) |
| P4 Error budget | gauge | burn-rate recording rule | derived |
| P5 Latency by stage | stacked area (queue/retrieval/LLM/tools/post) | OTel spans | run tree + `run_type` |
| P7 Slowest tools | table top 20 | trace search `gt(latency, 5)` | `name`, `latency`, `inputs.tenant_id` |

**Row 2 — errors**

| Panel | Viz | Query | Fields |
|---|---|---|---|
| P8 Error rate by class | stacked bars | gateway `error_class` | normalized `error` string |
| P9 Tool error by tool | table + sparkline | `tool_error_rate by (tool)` | `name`, `status`, `error` |
| P10 Provider 429/5xx | timeseries | `provider_429_ratio`, `provider_5xx_ratio` | LLM `status`, `error` |
| P11 Retry / fallback | timeseries | `model_retry_total`, `model_fallback_total` | middleware events |

**Row 3 — cost and quality**

| Panel | Viz | Query | Fields |
|---|---|---|---|
| P13 Cost per request | timeseries p50/p95 | `cost_per_request_usd` | `total_cost` ÷ successes |
| P14 Spend by tenant | top-10 bars | `sum by (tenant) (agent_cost_usd)` | `metadata.tenant_id` (hashed) |
| P15 Tokens in/out | stacked area | `tokens_per_request` | `prompt_tokens`, `completion_tokens` |
| P17 Budget burn vs plan | gauge per tenant | `tenant_daily_spend_ratio` | cost rollup job |
| P18 Groundedness trend | timeseries + CI band | feedback aggregate | feedback `groundedness` |
| P19 Thumbs up/down | stacked bars | `user_feedback_total` | feedback `user_score` |
| P20 Safety blocks | timeseries | `pii_redactions_total`, `injection_blocked_total` | guardrail spans |

**Row 4 — trace health**

| Panel | Viz | Query |
|---|---|---|
| P22 Trace completeness / orphans | 2 stats | `trace_completeness_ratio`, orphan count |
| P23 Ingest lag / missing metadata | timeseries + table | `now − run.end_time`, gateway diff |

**Rules.** Every panel links to its LangSmith trace list; every red threshold mirrors an alert in §3.
Missing metadata buckets as `unknown`, never dropped; tenant labels stay hashed.

---

## 5. LangSmith tracing setup

| Variable | Prod value | Notes |
|---|---|---|
| `LANGSMITH_TRACING` | `true` | don't also set legacy `LANGCHAIN_TRACING_V2` |
| `LANGSMITH_API_KEY` | from secret manager | never committed |
| `LANGSMITH_PROJECT` | `prod-support-agent` | convention `{env}-{service}` |
| `LANGSMITH_ENDPOINT` | `https://api.smith.langchain.com` (EU: `https://eu.api.smith.langchain.com`) | must match data-residency commitment |

```python
# tracing_bootstrap.py — import before any LangChain import.
import os

def configure_tracing() -> None:
    """Fail fast instead of silently dropping every trace."""
    env = os.environ.get("APP_ENV", "dev")
    os.environ["LANGSMITH_TRACING"] = "true"
    os.environ.setdefault("LANGSMITH_PROJECT", f"{env}-support-agent")
    os.environ.setdefault("LANGSMITH_ENDPOINT", "https://api.smith.langchain.com")
    if not os.environ.get("LANGSMITH_API_KEY"):
        raise RuntimeError("LANGSMITH_API_KEY missing: traces would be dropped silently")
```

**Run names** are static, lowercase, dot-separated — never interpolate ids:

| Kind | Pattern | Example |
|---|---|---|
| Agent turn (root) | `agent.turn` | `agent.turn` |
| Graph node | `node.<name>` | `node.retrieve` |
| LLM call | `llm.<role>` | `llm.router`, `llm.answer`, `llm.judge` |
| Tool | `tool.<ns>.<verb>` | `tool.kb.search`, `tool.crm.lookup` |

**Metadata schema** (required keys are enforced by the trace-completeness SLI):

| Key | Type / cardinality | Example | Consumed by |
|---|---|---|---|
| `tenant_id` | str, ~2k | `acme-corp` | cost rollups, tenant filters |
| `tenant_tier` | enum, 3 | `enterprise` | budgets, routing |
| `user_id` | str, ~500k | `usr_4821` | support forensics |
| `session_id` | str, ~1M | `sess_9f2c…` | thread reconstruction |
| `request_id` | str, ~10M | `req_01JQ…` | log join, dedupe |
| `environment` | enum, 3 | `prod` | env filters, suppression |
| `model` | str, <20 | `gpt-5.5` | latency/cost by model |
| `prompt_version` | str, <200 | `support-v14` | quality bisect |
| `release` | git SHA | `2026.02.1+a1b2c3d` | deploy correlation |

**Tag conventions** — `key:value`, bounded values only:

| Tag | Allowed values |
|---|---|
| `env:` | `dev`, `staging`, `prod` |
| `team:` | `support-ai`, `growth-ai` |
| `model:` | `gpt-5.5`, `claude-sonnet-5`, `gemini-3.6-flash` |
| `prompt:` | `support-v14` |
| `tier:` | `free`, `pro`, `enterprise` |
| `release:` | `2026.02.1` |

Anti-patterns: `tenant:acme-corp`, `user:usr_4821`, `session:…`, free-text errors, timestamps — they
blow up cardinality and leak PII into analytics exports.

```python
# tracing.py — build once per request; reuse for invoke/ainvoke/stream.
import os
from dataclasses import dataclass

@dataclass(frozen=True)
class RequestContext:
    tenant_id: str
    tenant_tier: str
    user_id: str
    session_id: str
    request_id: str
    environment: str
    model: str
    prompt_version: str
    route: str = "agent"

def build_run_config(ctx: RequestContext) -> dict:
    """RunnableConfig carrying LangSmith tags/metadata for one request.

    Tags stay low-cardinality; identifiers live in metadata. `configurable.thread_id`
    ties the trace to the LangGraph checkpointer thread so state and traces line up.
    """
    metadata = {k: getattr(ctx, k) for k in ctx.__dataclass_fields__}
    metadata["release"] = os.getenv("GIT_SHA", "dev")
    return {
        "run_name": "agent.turn",
        "tags": [
            f"env:{ctx.environment}", f"tier:{ctx.tenant_tier}",
            f"model:{ctx.model.split(':')[-1]}", f"prompt:{ctx.prompt_version}",
            "team:support-ai",
        ],
        "metadata": metadata,
        "configurable": {"thread_id": ctx.session_id},
    }
```

```python
# tools.py — decorator order matters: @traceable is innermost so it wraps the real call.
from langchain.tools import tool
from langsmith import traceable

@tool
@traceable(run_type="tool", name="tool.kb.search")
def search_knowledge_base(query: str, tenant_id: str, k: int = 6) -> list[dict]:
    """Search the tenant-scoped knowledge base and return top-k passages.

    Tenant filtering happens in the vector store, never via prompt instructions.
    Traced as a tool run so S3 and P7 work.
    """
    if not query.strip():
        raise ValueError("empty query")  # becomes a tool error run
    return _kb.search(query=query, namespace=tenant_id, k=k)
```

**Filtering with `client.list_runs`.** Build the DSL in the UI filter bar first, copy the string.

```python
from datetime import datetime, timedelta, timezone
from langsmith import Client

client = Client()  # LANGSMITH_API_KEY / LANGSMITH_ENDPOINT

TENANT = 'and(eq(is_root, true), eq(metadata_key, "tenant_id"), eq(metadata_value, "acme-corp"))'
ERRORS = 'and(eq(is_root, true), eq(status, "error"))'

def recent(project: str, filt: str, hours: int = 6):
    """Yield runs in a window. Metadata filters are server-side on SaaS; on older
    self-hosted builds verify with one known run, then fall back to `run.metadata`.
    """
    start = datetime.now(timezone.utc) - timedelta(hours=hours)
    yield from client.list_runs(project_name=project, filter=filt, start_time=start, limit=None)

for run in recent("prod-support-agent", ERRORS, hours=2):
    if run.run_type == "tool" and (run.metadata or {}).get("tenant_id") == "acme-corp":
        print(run.id, run.name, run.error, run.latency)
```

| Goal | Filter |
|---|---|
| One tenant | `and(eq(is_root, true), eq(metadata_key, "tenant_id"), eq(metadata_value, "acme-corp"))` |
| Errors | `eq(status, "error")` |
| Slow roots | `and(eq(is_root, true), gt(latency, 8))` |
| Prompt version | `has(tags, "prompt:support-v14")` |
| Big LLM calls | `and(eq(run_type, "llm"), gt(total_tokens, 10000))` |
| One trace's children | `eq(trace_id, "<uuid>")` |
| Low groundedness | `and(eq(feedback_key, "groundedness"), lt(feedback_score, 0.9))` |

> Windows >14 days query the hourly Parquet export in S3, not `list_runs`.

---

## 6. Cost and token budget enforcement

| Tier | Monthly | Per-request cap | Model calls/run | Daily tenant cap |
|---|---|---|---|---|
| `free` | $50 | $0.02 | 4 | $3 |
| `pro` | $2,000 | $0.075 | 8 | $120 |
| `enterprise` | contracted | $0.20 | 15 | contract ÷ 30 |

| Layer | Mechanism | Stops | Caveat |
|---|---|---|---|
| L1 | `InMemoryRateLimiter` | request floods | per process, not global |
| L2 | `ModelCallLimitMiddleware` | runaway loops | ends the run gracefully |
| L3 | Token guard middleware | oversized prompts | rejects before spend |
| L4 | Per-tenant daily budget | one tenant draining quota | approximate under concurrency |
| L5 | Gateway quota | abuse, scraping | 429 + `Retry-After` |
| L6 | Provider hard caps | catastrophic billing | last resort |

```python
# agent_factory.py
from langchain.agents import create_agent
from langchain.agents.middleware import (
    ModelCallLimitMiddleware, ModelFallbackMiddleware, ModelRetryMiddleware,
    ToolRetryMiddleware, PIIMiddleware,
)
from langchain.chat_models import init_chat_model
from langchain.rate_limiters import InMemoryRateLimiter

# L1: burst smoothing only — 2 req/s steady, burst of 8.
limiter = InMemoryRateLimiter(requests_per_second=2.0, check_every_n_seconds=0.1, max_bucket_size=8)
model = init_chat_model("openai:gpt-5.5", temperature=0.1, timeout=60, rate_limiter=limiter)

agent = create_agent(
    model=model,
    tools=[search_knowledge_base, crm_lookup, create_refund],
    system_prompt=SYSTEM_PROMPT,
    middleware=[
        # L2: 8 model calls per invocation, 40 per conversation thread.
        ModelCallLimitMiddleware(run_limit=8, thread_limit=40, exit_behavior="end"),
        ModelRetryMiddleware(max_retries=2, on_failure="continue"),
        ModelFallbackMiddleware("anthropic:claude-sonnet-5", "openai:gpt-5.4-mini"),
        ToolRetryMiddleware(max_retries=1, on_failure="continue"),
        enforce_tenant_budget,  # L4, defined below
        PIIMiddleware("email", strategy="redact", apply_to_input=True, apply_to_output=True),
    ],
    context_schema=RequestContext,
)
```

> `InMemoryRateLimiter` is per replica (N pods = N× the rate) and limits request count, not request
> size. Global limits belong at the gateway; token caps belong to L3/L4.

```python
# budget.py
import time
from typing import Callable
from langchain.agents.middleware import ModelRequest, ModelResponse, wrap_model_call

PRICES = {  # USD per 1M tokens; update when providers change pricing
    "gpt-5.5": {"in": 1.25, "out": 10.00},
    "gpt-5.4-mini": {"in": 0.25, "out": 2.00},
    "claude-sonnet-5": {"in": 3.00, "out": 15.00},
}
MAX_INPUT_TOKENS = 24_000

class BudgetExceeded(RuntimeError):
    """Tenant has no budget left; the edge maps this to HTTP 402/429."""

class BudgetStore:
    """Redis micro-USD counters. INCRBY is atomic; integers avoid float drift."""

    def __init__(self, redis, prefix: str = "spend"):
        self.redis, self.prefix = redis, prefix

    def _key(self, tenant_id: str) -> str:
        return f"{self.prefix}:{tenant_id}:{time.strftime('%Y-%m-%d')}"

    def spent(self, tenant_id: str) -> int:
        return int(self.redis.get(self._key(tenant_id)) or 0)

    def charge(self, tenant_id: str, micros: int) -> None:
        self.redis.incrby(self._key(tenant_id), micros)  # TTL enforced by the rollup job

def estimate_cost_micros(model: str, input_tokens: int, output_tokens: int) -> int:
    """Usage → integer micro-USD using the model's published per-1M prices."""
    p = PRICES.get(model.split(":")[-1], PRICES["gpt-5.5"])
    usd = input_tokens / 1e6 * p["in"] + output_tokens / 1e6 * p["out"]
    return int(round(usd * 1_000_000))

def usage_from_response(response: ModelResponse) -> tuple[int, int]:
    """Sum usage across returned messages; streaming chunks may omit it (fall back to 0)."""
    tin = tout = 0
    for msg in getattr(response, "result", []) or []:
        meta = getattr(msg, "usage_metadata", None) or {}
        tin += int(meta.get("input_tokens", 0))
        tout += int(meta.get("output_tokens", 0))
    return tin, tout

@wrap_model_call
def enforce_tenant_budget(
    request: ModelRequest,
    handler: Callable[[ModelRequest], ModelResponse],
) -> ModelResponse:
    """Pre-flight budget/size check, then post-flight accounting for one model call.

    Reads spend before spending, rejects oversized prompts, and charges actual usage
    after the call. Raises BudgetExceeded rather than returning a degraded answer, so
    the edge can return an explicit quota response with Retry-After.
    """
    ctx = request.runtime.context
    store: BudgetStore = BUDGET_STORE  # process-wide, wired at startup
    if store.spent(ctx.tenant_id) >= daily_cap_micros(ctx.tenant_id):  # cached plan lookup
        raise BudgetExceeded(f"tenant {ctx.tenant_id} exhausted its daily budget")

    approx_input = sum(len(str(m.content)) for m in request.messages) // 4
    if approx_input > MAX_INPUT_TOKENS:
        raise BudgetExceeded(f"prompt too large: ~{approx_input} tokens")

    response = handler(request)
    tin, tout = usage_from_response(response)
    store.charge(ctx.tenant_id, estimate_cost_micros(ctx.model, tin, tout))
    return response
```

**Degradation ladder** — apply in order; never jump to refusal while cheaper options exist.

| Level | Trigger | Action | Impact |
|---|---|---|---|
| D0 | normal | full model, full context | none |
| D1 | spend > 70% | trim to top-4 chunks, drop few-shot | minor quality |
| D2 | spend > 85% | route to `gpt-5.4-mini`, cap output 800 tokens | shallower |
| D3 | spend > 95% | disable optional tools | reduced capability |
| D4 | spend ≥ 100% | 429 + `Retry-After` until midnight UTC, or queue | hard stop |

Reconcile Redis counters vs LangSmith `total_cost` vs provider invoice nightly (>3% variance = SEV3).
Alert on **rate of change**, not absolute spend.

---

## 7. Incident response playbooks

Every incident: declare `#inc-<id>` with severity and impact; freeze deploys unless the incident *is*
a deploy; capture three trace ids; update every 15 min.

### P1. Latency spike

**SEV2** if p95 > 8 s for 10 m, **SEV1** if > 15 s or timeouts · **Detection:** A4, A5, A6, A22 · **MTTR:** 30 min

**Symptom.** p95 climbs, TTFT normal or also rising, queue grows, users report "spinning".

**Triage.** 1) Decompose by stage (P5): LLM → provider status/429s; retrieval → vector-store p95,
pool saturation, index rebuild; tools → P7; queue → replicas, CPU throttling. 2) Check deploy/prompt
markers and `release:` volume. 3) Read the slowest root trees; decide broad vs tenant-specific.

**Mitigation (in order).** Roll back release/prompt → enable streaming → trim context and
`max_tokens` → switch fallback model → scale replicas → shed non-enterprise load.

**Verify.** p95 < 8 s for 10 consecutive minutes, queue under baseline, no new timeouts for 15 min.

**Postmortem.** Capacity, dependency, or change? Record the stage share and autoscaling response; add
a slow-path canary every 60 s.

### P2. Error-rate spike

**SEV1** if 5xx > 1% or tool errors > 15% · **Detection:** A1–A3, A7, A8, A21 · **MTTR:** 20 min

**Symptom.** Error rate or tool errors cross threshold, often one class or one tool.

**Triage.** 1) Split by `error_class` (P8) and tool (P9). 2) Read five failing traces and classify:
bad tool args, upstream 5xx/timeout, auth, 429, or exception. 3) Check trace completeness (a drop
means telemetry broke); if it began at a deploy boundary, roll back first.

**Mitigation.** Bad deploy → roll back. Tool schema drift → flag the tool off (RAG-only). Provider
429/5xx → P6. Expired credential → rotate and restart. One tenant's data → quarantine namespace.

**Verify.** Error rate < 0.5% for 15 min; the failing trace class reruns green on captured input.

**Postmortem.** Which class was detectable earlier? Add schema contract tests and per-tool probes; a
retried non-idempotent write is a correctness incident, not just availability.

### P3. Cost anomaly

**SEV2** at 1.5× baseline, **SEV1** at 3× or budget exhausted · **Detection:** A11–A15 · **MTTR:** 60 min

**Symptom.** Cost per request or daily spend departs from baseline; one tenant dominates P14.

**Triage.** 1) Attribute tenant → model → `prompt_version` → route. 2) Check model mix (a fallback
stuck on an expensive model). 3) Check retries and "limit reached" events — a loop capped at 40 calls
still costs. 4) Check input tokens (P15) and truncation (A23): 50 chunks instead of 6 is a classic.

**Mitigation.** Force D1/D2 for affected tenants → pin the previous prompt → reduce retrieval `k` →
disable optional tools → lower `run_limit` → apply an emergency tenant cap.

**Verify.** Cost per request within 10% of the 7-day baseline for 2 h, no tenant over cap, groundedness
unchanged — never fix cost by breaking quality.

**Postmortem.** Which code path lacked a budget guard? Add the dimension to P14 and a CI assertion
that golden-dataset cost per request stays ≤ $0.05.

### P4. Hallucination / quality regression

**SEV2** (SEV1 in safety-relevant domains) · **Detection:** A16, A17, A23, A24, S4/S8 · **MTTR:** 4 h

**Symptom.** Groundedness drops, thumbs-down rises, handoffs climb, canary fails, tickets cite wrong
answers.

**Triage.** 1) Confirm the signal and rule out a judge regression. 2) Segment by `prompt_version`,
model, route, tier; roll back the offending prompt. 3) Inspect low-score traces: retrieval wrong,
context truncated, or citations ignored? 4) Compare `ls_model_name` (snapshot drift) and re-run
`evaluate()` (`from langsmith import evaluate`) against the last green experiment.

**Mitigation.** Roll back the prompt → re-pin the model snapshot → raise `k`/add reranker (watch cost)
→ require citations → stricter output guardrail → route high-risk intents to humans.

**Verify.** Groundedness mean ≥ 0.94 with ≥ 95% of samples ≥ 0.90 for 24 h; canary green;
thumbs-down < 8%.

**Postmortem.** Which change escaped the gate? Add the failing example to the golden set and record
judge version in experiment metadata; offline-vs-online disagreement is itself a finding.

### P5. PII leak

**SEV1 always** (potential breach) · **Detection:** A18, customer report, DLP scan · **MTTR:** 15 min to contain

**Symptom.** `pii_output_hits_total > 0`, a customer sees someone else's data, or DLP finds
email/phone/card/IBAN in outputs or traces.

**Triage (contain first).** 1) Disable the affected route/tool; pause shared trace export if traces
hold raw PII. 2) Scope by `tenant_id` and window; list affected `session_id`s. 3) Identify the path:
model echo, cross-tenant retrieval, unmasked tool fields, or prompts in logs. 4) Preserve evidence in
a restricted project and notify per policy — legal/DPO clocks start immediately.

**Mitigation.** Extend `PIIMiddleware` (`apply_to_output=True` plus tool results) → enforce tenant
filters in the vector store, not the prompt → redact traces at ingest → rotate leaked credentials →
purge cached responses (cache keys include tenant + user).

**Verify.** Zero hits for 24 h; a red-team prompt cannot retrieve cross-tenant data; 100 sampled runs
contain no raw PII.

**Postmortem.** Mandatory blameless security review: categories, subject count, containment time,
notification decisions. Add a two-tenant isolation test; never paste PII in the channel — use run ids.

### P6. Provider outage

**SEV1** if primary unavailable, **SEV2** if degraded · **Detection:** A9, A10, status page, probe · **MTTR:** 10 min to failover

**Symptom.** Provider 429/5xx rises, timeouts cluster, `ModelFallbackMiddleware` fires repeatedly,
several models fail at once.

**Triage.** 1) Confirm externally via status page and a single-token probe per model. 2) Determine
one model vs one region vs whole provider. 3) Verify fallback engaged (`model_fallback_total`, P6) and
that its quality/cost are acceptable — fallback is not free. 4) Decide queue vs shed.

**Mitigation.** Reorder `ModelFallbackMiddleware` to a healthy provider → raise retry budget for 429
only (never 400) → reduce `max_tokens`, disable tools → queue non-interactive work → show an honest
degraded-service message for low tiers → post provider ETA every 15 min.

**Verify.** Success ratio > 99% on the fallback model, p95 within 1.2× normal, fallback share trending
down after recovery.

**Postmortem.** Detection-to-failover time, automatic vs manual, fallback cost delta. Test fallback in
a quarterly game day. Document correlated-failure risk when providers share a region.

### P7. Prompt injection suspected

**SEV2**; **SEV1** if a write tool ran or exfiltration is possible · **Detection:** A19, A20, guardrail blocks, report · **MTTR:** 30 min to contain

**Symptom.** Injection classifier p99 rises, blocked-attempt bursts from one tenant/session, tool
calls that don't match intent, system-prompt leakage, unexpected outbound URLs.

**Triage.** 1) Identify the source: user input, retrieved document, tool output, or poisoned cache.
2) Read the full message sequence — injection usually arrives via retrieved content. 3) Check whether
a privileged tool executed; if so treat as a data incident. 4) Check whether the payload is stored
(vector store, cache, state) — it re-injects every turn. 5) Scope by tenant, document, and session.

**Mitigation.** Block the session and quarantine the document → disable write-capable tools → raise
classifier sensitivity (expect false positives) → clear poisoned cache keys → require human approval
for writes via `HumanInTheLoopMiddleware` → rotate any secret the model could have seen.

**Verify.** Classifier distribution back to baseline; replaying the attack trace is blocked at the
guardrail; no unauthorized tool execution in 24 h.

**Postmortem.** Record the path (input/retrieval/tool), which defense failed, and whether least
privilege held. Add the payload to the red-team corpus. Tool outputs are untrusted input; tool
authorization must be server-side and never derived from model text.

---

## 8. On-call checklist

**Before shift (10 min)**
- [ ] Access verified (LangSmith, Grafana, PagerDuty, cloud, secrets); handoff notes read.
- [ ] Dashboard loads with `env=prod`; error budget and burn rate checked.
- [ ] Canary/synthetic probe green and < 5 min old.
- [ ] Current `prompt_version`, release SHA, and feature flags known.
- [ ] Exact rollback command known for app **and** prompt.

**First 10 minutes of an alert**
- [ ] Acknowledge in PagerDuty within 5 min.
- [ ] Declare severity, open `#inc-<id>`, state impact in one sentence.
- [ ] Deploy or prompt change in the last 60 min? Roll back first if so.
- [ ] Read P1–P5 before opening traces; get the shape of the problem first.
- [ ] Pull three traces: one failing, one slow, one succeeding.
- [ ] Post an update at 15 min even if it is "still investigating"; assign a scribe.

**During mitigation**
- [ ] Prefer reversible actions (flag off, rollback, degrade) over speculative fixes.
- [ ] Change one variable at a time and record the time.
- [ ] Watch SLO panels for 10 min after each change before declaring success.
- [ ] PII or unauthorized writes possible? Escalate to security immediately.
- [ ] Never debug by pasting customer content into Slack — use run ids.

**Handoff and hygiene**
- [ ] Open incidents: state, actions, next step, owner. Snoozes and expiry listed.
- [ ] Cost reconciled (LangSmith vs invoice); canary and golden set fresh.

---

## 9. Log, metric, and trace correlation

`trace_id` is the only identifier present in all three signals. Generate it at the edge, propagate it
everywhere, never regenerate it downstream.

```
X-Request-Id ─> gateway middleware ─> trace_id (LangSmith root run id)
                                    ├─> log field trace_id
                                    ├─> metric exemplar trace_id
                                    └─> response header X-Trace-Id
```

```python
# logging_setup.py — one JSON object per line so Loki can index trace_id.
import json
import logging
import os
from langsmith import get_current_run_tree

class TraceContextFilter(logging.Filter):
    """Inject LangSmith ids into every record; degrade to '-' outside a trace."""

    def filter(self, record: logging.LogRecord) -> bool:
        tree = get_current_run_tree()
        record.trace_id = str(tree.trace_id) if tree else "-"
        record.span_id = str(tree.id) if tree else "-"
        record.tenant_id = getattr(record, "tenant_id", "-")
        return True

class JsonFormatter(logging.Formatter):
    """Emit compact JSON with the fields Loki and Grafana join on."""

    def format(self, record: logging.LogRecord) -> str:
        payload = {
            "ts": self.formatTime(record, "%Y-%m-%dT%H:%M:%S%z"), "level": record.levelname,
            "msg": record.getMessage(), "trace_id": record.trace_id,
            "span_id": record.span_id, "tenant_id": record.tenant_id,
            "release": os.getenv("GIT_SHA", "-"),
        }
        if record.exc_info:
            payload["exc"] = self.formatException(record.exc_info)
        return json.dumps(payload, separators=(",", ":"))

# Wire-up: attach TraceContextFilter and JsonFormatter to the root stream handler.
```

For cross-service joins, serialize the active run tree with `get_current_run_tree().to_headers()` and
rehydrate on the consumer with `RunTree.from_headers(headers)`; always pass
`langsmith_extra={"parent": tree}` on manual calls so no orphan traces are created.

| Rule | Why |
|---|---|
| Propagate the `langsmith-trace` header (or queue attribute) | one trace across HTTP/async boundaries |
| Use `trace_id` as a Prometheus exemplar | click from latency spike to trace |
| Log lengths and hashes, not raw prompts, at INFO | PII and cost |

| Question | Query |
|---|---|
| Find a complaint's trace | Loki `{app="agent-api"} \|= "<request_id>"` → `trace_id` |
| Logs for a slow trace | Loki `{app="agent-api"} \|= "<trace_id>"` |
| Metric bucket for a trace | Grafana exemplar on `agent_latency_seconds_bucket` |
| Which prompt produced this answer? | run metadata `prompt_version` (never infer from time) |
| Which deploy introduced it? | join `release` metadata to deploy markers |

Attach business feedback to the root run with
`client.create_feedback(run_id=trace_id, key="user_score", score=1.0)`; scores drive S8 and P19. Keep
comments ≤500 chars and never store raw PII in them.

---

## 10. Appendix: escalation

| Severity | Acknowledge | First update | Escalate to | Comms |
|---|---|---|---|---|
| SEV1 | 5 min | 15 min | Eng director + security (if PII) | Status page + customer notice |
| SEV2 | 15 min | 30 min | Tech lead | Internal `#inc` only |
| SEV3 | 1 business day | 2 days | Team backlog | Ticket |

*If a step was wrong, missing, or slow during an incident, fix this runbook in the same PR as the postmortem.*
