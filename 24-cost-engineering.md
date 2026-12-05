# 24 — Cutting the Cost of an LLM Agent

Where the money actually goes, the nine levers that reduce it, and the order to pull
them in — measured on a running agent platform rather than estimated.

The one-sentence version: **cost is dominated by input tokens you re-send, not by the
model you chose.** Teams spend weeks negotiating a cheaper model and leave a quadratic
transcript re-read in place, which costs more than the price difference.

---

## 1. The four places the money goes

| # | Sink | Typical share in an agent loop | Why it is invisible |
|---|---|---|---|
| 1 | **Re-sent history** — every turn resends the whole thread | 40–70% | it is not a line item; it is inside "input tokens" |
| 2 | **Tool output** — 40 kB of JSON search results pasted into context | 10–40% | the tool is "free", the context it produces is not |
| 3 | **Retries and fallbacks** on a flaky provider | 5–20% | only shows up under load |
| 4 | **Model class** — frontier vs lite | 3–7× multiplier on all of the above | it is a single string in `.env` |

Note the shape: three of the four are *context* problems, one is a *routing* problem.
So the levers below are ordered by "remove input the model never needed" first, and
"buy a smaller model" last — because a smaller model with a quadratic transcript is
still quadratic.

**Do the arithmetic for your own thread.** If turn *i* sends a system prompt of `S`
tokens plus the previous turns at `T` tokens each, the cumulative input is

```
turns 1..n :  n*S + T*n(n-1)/2          <- quadratic in turns
with summarisation: n*S + T*n           <- linear
```

A 40-turn session at `T = 800` costs **~624k** input tokens uns summarized versus
**~32k** summarised — a 19× difference from one middleware and one `keep` value. That
is the whole page in one line, and it is why lever 3 exists.

## 2. Measure before you optimise — four surfaces

You cannot reduce what you do not attribute. Every number below exists in the running
app:

```bash
curl -s localhost:8011/usage?tenant_id=tenant-a&user_id=alice   # per-user tokens, per-turn
curl -s localhost:8011/metrics | grep -E 'tokens|turns|cache'   # counters, declared at 0
curl -s localhost:8011/carbon                                   # per-model rows with share_pct
curl -s localhost:8011/admin/logs.csv                           # one row per decision
```

Two properties make these usable rather than decorative:

- **Counters are declared before any sample.** `test_metrics_declare_counters_before_any_sample`
  — a metric that only appears after traffic cannot be alerted on.
- **Per-model rows carry `share_pct`.** "0.14 g" tells you nothing; "94% of the
  footprint" tells you what to switch off.

Then gate it, so the numbers do not rot: `scripts/economics_check.py` runs 30 live
checks — a turn is answered, tokens are attributed to *that* session, a budget refusal
returns **429 with `rule: budget:*` and spends zero tokens**, and the carbon ledger says
`estimated: true`.

## 3. The lever ladder

Pull them in this order. Each row states what it buys and what it costs you.

| # | Lever | Saves | Cost / risk |
|---|---|---|---|
| **L0** | **Right-size the model** — `gemini-3.1-flash-lite` class for the loop, a frontier model only for hard reasoning | 3–7× on every token | quality ceiling; measure the corpus, not vibes |
| **L1** | **Exact-match answer cache** with a governance-safe key | 100% on a repeat | staleness; must be policy-versioned |
| **L2** | **Server-side session memory** — the client sends one message, not the transcript | 30–60% | state to persist and replay correctly |
| **L3** | **Summarisation** with token `trigger` + token `keep` | makes the curve linear | one cheap model call per fold |
| **L4** | **On-demand compaction** of the old part of a thread | up to 70% on long sessions | lossy; must refuse when it would not shrink |
| **L5** | **Tool-output cap** (4000 chars) | 10–40% | truncation may drop the one field needed |
| **L6** | **History trimming** — opt-in, subtractive | 10–20% | quality; off by default for a reason |
| **L7** | **Prompt economy** — short system prompt, citations instead of document dumps, structured output | 10–30% | re-tuning prompts |
| **L8** | **Bounded retries, paced fan-out** | 5–20% under load | slower failure detection |
| **L9** | **Ceilings** (`admit`/`settle`) | unbounded→bounded | refusals; needs honest estimates |

### L0 — the model string, and the routing around it

```bash
MODEL=gemini:gemini-3.1-flash-lite
JUDGE_MODEL=gemini:gemini-3.1-flash-lite       # the judge is a loop, not a judgement
MODEL_FALLBACKS=gemini:gemini-flash-lite-latest,gemini:gemini-3.1-flash-lite-preview
```

Two facts from the coefficients in `app/carbon.py` (Wh per 1k tokens, input/output):

```
small  (lite/mini/flash-lite):  0.02 / 0.40
medium (flash/sonnet):          0.05 / 1.20
large  (pro/opus/frontier):     0.12 / 3.00     <- 7.5x the small class on output
```

Output tokens are **20× the input coefficient** at every class, so an agent that
chats a paragraph to answer a yes/no is burning the expensive direction. Constrain the
output shape (`max_output_tokens`, structured JSON) before you shop for a cheaper model.

**Fallbacks must be ordered cheap-first and must be bounded.** A fallback chain of three
frontier models is a 3× cost multiplier with a nice name. `max_retries=1` at the client
and one fallback hop is the whole design.

### L1 — the cache, and the three ways a naive one is a disaster

`app/answer_cache.py` keys on

```
sha256(tenant | user | agent | model | policy_version | prompt)    # length-prefixed
```

Every field is a defect that happened:

| Field | What omitting it causes |
|---|---|
| `tenant` | cross-tenant answer leak — the cache answers tenant B with tenant A's docs |
| `agent` | an answer built with `delete_records` returned for an agent that has no such tool |
| `model` | a lite-model answer served under a frontier model's name (and billing) |
| `policy_version` | **a cache that survives a revocation is a privilege escalation with a TTL** |
| length prefixes | `("ab","c")` and `("a","bc")` colliding into one key |

Plus two rules:

- **Denials are never cached.** A refusal depends on the args, the trust tier and the
  budget at that moment; remembering it makes a transient decision permanent.
- **Bounded and time-limited.** `GATECHECK_CACHE_TTL=900`, `GATECHECK_CACHE_MAX=500`,
  oldest out first. An unbounded cache is a memory leak that answers fast.

**What we deliberately do not do: `set_llm_cache(LangChain cache)`.** LangChain's global
LLM cache is keyed on the *prompt text* alone, so it ignores the tenant, the agent and
the policy version — all three leaks above at once. Worse, in an agent that consumes
untrusted tool output, a semantic cache turns an injected instruction into a *persistent*
injected instruction: the poisoned answer is served to every later caller whose prompt
is similar. If you want semantic caching, key it on the retrieved-document IDs and never
on free text.

### L2 — session memory: the single biggest structural win

The common beginner shape sends the entire transcript from the browser on every turn
("stateless API"). That is L2 *not done*, and it costs quadratically while looking like
nothing. Server-side, one message:

```python
thread = sessions.thread_id(tenant, user, session_id)   # "<tenant>:<user>:<session>"
result = graph.invoke({"messages": [HumanMessage(text)]}, {"configurable": {"thread_id": thread}})
in_tok, out_tok = usage_from(result)                    # bill what the provider reported
sessions.charge(tenant, user, session_id, in_tok, out_tok)
```

`usage_from()` reads the provider's own numbers. Never estimate tokens for billing with
`len(text)/4`: it is wrong by 2× on code and on non-Latin scripts, and wrong in the
direction that hides your overspend.

**Token accounting has one rule:** tokens are charged to the session **and** the tenant
**and** the user, from the same measurement, so the three views cannot disagree. A demo
where `/usage` and `/carbon` and the session row report different totals has lost the
argument before it starts.

### L3 — summarisation: trigger *and* keep, both in tokens

```python
SummarizationMiddleware(
    model=cheap_model,      # a BaseChatModel object, not a string
    trigger=("tokens", 4000),
    keep=("tokens", 2000),  # half the trigger
)
```

The bug this shape prevents: `keep=20` **messages** with a 4000-token trigger. Twenty
long messages usually exceed 4000 tokens, so the middleware re-summarised — and rewrote
history — on *every single turn*, paying a model call to make context smaller than it
already was. When the trigger and the keep are in different units, one of them is wrong
and you will not notice until the bill.

Order the summary prompt: keep the user's **task**, the tool **results that mattered**,
and the resulting decisions. A summary that keeps the pleasantries and drops the IDs has
saved tokens and destroyed the session.

### L4 — compaction must refuse to grow the thread

```python
if after >= before:
    return {"ok": False, "detail": "would not shrink", "tokens_before": before, ...}
```

A seven-message toy thread "compacted" into a larger one — summary plus kept tail
exceeded what it folded — and reported `tokens_saved`. An optimisation that reports a
positive number while pessimising is the hardest kind to notice, so the refusal is part
of the product. Live proof: `scripts/compaction_check.py` asserts a real thread goes
**8 messages → 3** and that the summary *replaces* what it folded (an additive summary
is just another copy).

### L5 — cap what a tool can put in the context

```bash
GATECHECK_TOOL_RESULT_MAX_CHARS=4000
```

A tool that returns a 40 kB JSON blob is re-read on every subsequent turn, so one chatty
tool can outspend the whole conversation. The cap belongs in the tool wrapper, and the
truncation must **say so** in the payload (`…[truncated 38,412 chars]`) — otherwise the
model reasons confidently about half a document.

### L6 — trimming: the opt-in fifth

```bash
GATECHECK_TRIM_MESSAGES=0     # off by default: subtractive
```

Trimming drops history. Summarisation replaces it. They are not interchangeable: applied
in the wrong order, trimming reduced quality *and* saved nothing, because the model
re-read the same task from the system prompt anyway. Keep it off unless you have measured
that your threads carry dead weight.

### L7 — prompt economy, where the cheap wins are

- **Cite, do not paste.** Return `doc_17` plus a two-line excerpt, not the document.
- **One system prompt, no duplicate instructions.** Two copies of the same policy text
  is 100% waste and a source of contradictions.
- **Structured output over prose.** `{"answer": ..., "citations": [...]}` costs a
  fraction of three explanatory paragraphs.
- **Few-shot only where the format is non-obvious.** Six examples of a JSON schema the
  model already knows is 600 wasted tokens on every turn.

### L8 — retries and fan-out

```bash
GATECHECK_DISPATCH_PACE=0.8      # seconds between delegated hops
```

`max_retries=1`, one fallback hop, and pacing on multi-agent fan-out. A retry storm on a
rate-limited free tier is not only expensive, it is how a demo dies at minute nine of
ten. **Failures are values, not exceptions** — a peer that errors returns
`"peer error: ..."` as text, so the orchestrator spends remaining budget on the other
members instead of aborting the whole run.

### L9 — ceilings: cost control that is also security

```bash
GATECHECK_DAILY_TOKENS=200000        # tenant
GATECHECK_USER_DAILY_TOKENS=50000    # user
GATECHECK_CALL_TOKENS=8000           # one call
```

Admission **reserves**, then settles:

```python
verdict = budget.admit(tenant, user, estimate)     # checks AND reserves, atomically
if not verdict["allowed"]:
    raise HTTPException(429, verdict)              # rule: budget:*
try:
    usage = run()
finally:
    budget.settle(tenant, user, verdict["reserved"], usage)
```

Check-then-act is not a ceiling: ten concurrent turns all read `remaining = limit - 1`,
all pass, all spend. And a refusal must be **audited like any denial** (`budget:*`), or
the audit trail is a record of the calls you allowed rather than the decisions you made.

Security framing, because it is the same mechanism: an unauthenticated, uncapped agent
endpoint is a **denial-of-wallet** target — an attacker does not need to breach anything,
they need to call `/chat` in a loop. The ceiling is the only control that bounds that,
and the per-call cap bounds a single expensive request.

## 4. What a turn actually costs, worked through

```
input  = system prompt (400) + summary (200) + recent turns (6 x 120 = 720) + tool cap (<= 4000 chars ~1000)
       = ~2320 tokens
output = 300 tokens (structured, capped)
energy = 2.320 x 0.02 + 0.300 x 0.40 = 0.166 Wh        (small class, PUE 1.2 -> 0.199 Wh)
co2    = 0.199 / 1000 x 251 gCO2/kWh = 0.05 gCO2e       (EU-27 grid)
```

Same turn, same content, frontier class: `2.32 × 0.12 + 0.30 × 3.0 = 1.18 Wh` — **7×**.
Same turn, no summarisation, at turn 40 (800 tokens of history carried per turn): input
≈ **32,000** instead of 2,320 — 14× on the input term alone.

Multiply the two mistakes and a session that should cost 1 unit costs 20. Neither mistake
shows up in a code review; both show up in `/carbon` and `/usage` immediately.

## 5. Anti-patterns that look like savings

| Anti-pattern | Why it costs more |
|---|---|
| `temperature=0` "to save tokens" | no effect on token count |
| Lowering `max_tokens` to something tiny | truncation → retry → *more* spend |
| Caching denials | a transient refusal becomes permanent; ops spends a day on it |
| Semantic cache on free text | cross-tenant leakage, persistent prompt injection |
| Truncating the system prompt | model loses the policy it was obeying, produces rework |
| Switching model to save 30% while re-sending 6× history | you optimised the small term |
| Batching everything asynchronously | latency budget dies; users retry |
| Dropping citations from RAG context | hallucination → user retry → double spend |

## 6. The checklist

- [ ] `/usage` attributes tokens per tenant, per user, per session, from one measurement
- [ ] `/metrics` declares counters before any sample exists
- [ ] `/carbon` rows carry `share_pct`, and `estimated: true` is on every payload
- [ ] the client sends one message, not the transcript
- [ ] summarisation trigger and keep are **both** in tokens, keep ≈ half the trigger
- [ ] compaction refuses to grow a thread and reports the refusal
- [ ] tool output is capped and the truncation is stated in the payload
- [ ] the answer cache key covers tenant, agent, model, policy version, prompt
- [ ] denials are never cached; `set_llm_cache` is refused with a stated reason
- [ ] a budget refusal is 429 + `budget:*` + **zero tokens spent** + an audit row
- [ ] admission reserves atomically; every spending route passes the same door
- [ ] retries are bounded and fan-out is paced; peer failures are values
- [ ] there is an economics gate in CI, run against the live app

## 7. What we did not do, and the honest reason

| Not done | Why it matters | What it would take |
|---|---|---|
| Semantic/prompt cache | leaking prompts across tenants is worse than paying | key on document IDs + tenant + policy version |
| Cross-session memory | replay bugs masquerade as cost bugs | versioned vector store with tenant-scoped filters |
| Real energy metering | every watt here is *inferred* from token counts | provider-side energy estimates or a meter |
| `--workers > 1` | one process keeps the counters honest | shared store for budget, cache and audit |
| Per-request authentication | out of scope by design: identity is an input the deployment supplies | an authenticating proxy that overwrites tenant/role |

The last row matters for this page: **cost controls operate on a tenant string the caller
states.** Without that proxy, a caller can claim another tenant's budget. The ceiling is
correct; its subject is unverified.

**The summary of the summary:** buy context you need, once — then send it, summarise it,
cap it, and refuse to spend past the ceiling. Every lever here is a governance decision
wearing a performance hat.

---

## Official documentation refresh (verified 2026)

The LangChain and LangSmith documentation was re-read on 2026-12-05. Only pages that were
actually fetched are listed; each row is the source for the facts beneath it.

| Source | URL | What it settles |
|---|---|---|
| Middleware overview | https://docs.langchain.com/oss/python/langchain/middleware/overview | where cross-cutting controls belong |
| Prebuilt middleware | https://docs.langchain.com/oss/python/langchain/middleware/built-in | the documented set and its configuration options |
| Custom middleware | https://docs.langchain.com/oss/python/langchain/middleware/custom | how to write a control of your own |
| Guardrails | https://docs.langchain.com/oss/python/langchain/guardrails | guardrails as middleware on input and output |
| Evaluation | https://docs.langchain.com/langsmith/evaluation | offline and online evaluation over a dataset |
| Dashboards | https://docs.langchain.com/langsmith/dashboards | dashboards and alerts over operational signals |

### Corrections and current facts

- **Middleware is the documented home for cost controls.** The prebuilt set includes model
  call limit, tool call limit, summarisation, human-in-the-loop, PII detection, tool retry,
  model retry, model fallback, model refusal and context editing — so a ceiling does not have
  to be invented from scratch.
- **`ModelCallLimitMiddleware` counts model calls, not tokens.** `thread_limit` applies across
  the runs in a thread and `run_limit` to one invocation; `exit_behavior` is `end` or `error`.
  A `thread_limit` needs a checkpointer.
- **`ToolCallLimitMiddleware` is per tool.** `tool_name` scopes the limit; the default
  `exit_behavior` is `continue`, which blocks the excess call with an error message and lets
  the run carry on, while `error` raises and `end` stops the run.
- **Summarisation thresholds are explicit, and the default counter is not a token counter.**
  `trigger` accepts `fraction`, `tokens` or `messages` (a list mixes them with OR, a clause
  with AND) and `keep` takes exactly one of the same three forms; the documented default
  `token_counter` counts characters.
- **PII handling is opt-in per surface.** `PIIMiddleware` applies to input by default and to
  output and tool results not at all; the strategies are `block`, `redact`, `mask` and
  `hash`, and the built-in types are `email`, `credit_card`, `ip`, `mac_address` and `url`.
- **A refusal is not a finished answer.** `ModelRefusalMiddleware` raises
  `ModelRefusalError`, so a run that was refused does not end as if it had succeeded.

### What to change in your implementation

- Enforce the ceiling with `ModelCallLimitMiddleware` (and a per-tool
  `ToolCallLimitMiddleware` for the expensive tools) rather than only in the client; a
  thread-scoped limit needs a checkpointer, which is the same dependency the
  human-in-the-loop path needs.
- Supply a real token counter to `SummarizationMiddleware`. The documented default counts
  characters, so a "token" trigger can fire at the wrong point and the keep rule is then
  measured on the wrong scale.
- Turn on `apply_to_output` and `apply_to_tool_results` wherever an answer leaves the
  process; both default to off, and output redaction of streamed text requires
  `langchain>=1.3.2`.
- Treat a model refusal as an error (`ModelRefusalMiddleware`) so the run does not end
  quietly, and keep the spend ledger on the refusal row.

```python
from langchain.agents.middleware import (
    ModelCallLimitMiddleware,
    PIIMiddleware,
    SummarizationMiddleware,
)

middleware = [
    ModelCallLimitMiddleware(thread_limit=20, run_limit=5, exit_behavior="error"),
    SummarizationMiddleware(
        model="gpt-5.4-mini",
        trigger=("tokens", 4000),
        keep=("messages", 20),
    ),
    PIIMiddleware("email", strategy="redact", apply_to_input=True, apply_to_output=True),
]
```
