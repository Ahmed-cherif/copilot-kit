# 11 — Verified API Reference (Ground Truth)

> **Purpose:** every signature on this page was checked against the **live** LangChain docs
> (`docs.langchain.com/oss/python/langchain/*`) rather than from memory. When older pages in this
> knowledge base disagree with this file, **this file wins**.
>
> **Verified against:** LangChain `1.x` (Python), `langgraph-supervisor`, `langgraph` streaming v2/v3.
> Source links are given per section so you can re-check when versions move.

---

## 0. Corrections applied to this knowledge base

A review of files `01`–`10` found the following **real** errors. They have been fixed in place;
the table is kept so you can recognise stale copies of this material.

| # | Wrong (previous text) | Correct | Why |
|---|----------------------|---------|-----|
| 1 | `create_supervisor_agent(agents=..., routing_prompt=...)` | `from langgraph_supervisor import create_supervisor; create_supervisor(agents, model=..., prompt=...).compile()` | No such function. Supervisor lives in the **separate** `langgraph-supervisor` package, requires `model=`, and returns a **builder** you must `.compile()`. |
| 2 | `from langgraph.prebuilt import create_plan_and_execute_agent` | Build a `StateGraph` with planner → executor → replanner nodes | No plan-and-execute prebuilt exists in `langgraph.prebuilt`. |
| 3 | `init_chat_model("gpt-4o-nano")` | `init_chat_model("gpt-5.4-nano")` | `gpt-4o-nano` is not a model ID. |
| 4 | `vector_store.asRetriever()` (Python) | `vector_store.as_retriever()` | camelCase is the **JS/TS** spelling only. |
| 5 | `from langchain.chains import create_retrieval_chain` | LCEL, or `langchain_classic.chains` | Legacy chains moved to the `langchain-classic` package in v1. |
| 6 | `fireworks:.../glm-5p2` | `fireworks:accounts/fireworks/models/qwen3p5-397b-a17b` | Not a real Fireworks model path. Use any tag from your Fireworks account. |
| 7 | `ollama:north-mini-code-1.0` | `ollama:devstral-2` (or any installed tag) | Fictional Ollama tag. |

### Claims that were flagged but are actually **CORRECT** ✅

Do **not** "fix" these — the earlier review produced false positives:

| Item | Status | Evidence |
|------|--------|----------|
| `from langchain.mcp import MCPAdapter` | ✅ Real | Introduced in LangChain `1.4.0`, replaces `langchain-mcp-adapters`' `MultiServerMCPClient`. |
| `create_agent("claude-sonnet-5", tools)` | ✅ Real | `claude-sonnet-5` appears throughout current quickstart docs. |
| `agent.stream_events(..., version="v3")` | ✅ Real | Documented `stream_events` API with `interleave("messages","tool_calls")`. |
| `agent.astream_events(..., version="v3")` | ✅ Real | Documented in the voice-agent guide. |
| `from langchain.rate_limiters import InMemoryRateLimiter` | ✅ Real | Passed to `init_chat_model(..., rate_limiter=...)`. |
| `PIIMiddleware`, `HumanInTheLoopMiddleware`, `SummarizationMiddleware` | ✅ Real | All in `langchain.agents.middleware`. |

---

## 1. `create_agent` — the agent factory

```python
from langchain.agents import create_agent
```

```python
agent = create_agent(
    model="openai:gpt-5.5",       # "provider:model" string OR a BaseChatModel instance
    tools=[get_weather],          # list of @tool / StructuredTool / plain callables
    system_prompt="You are ...",  # str (also accepted: prompt=...)
    middleware=[...],             # ordered list of AgentMiddleware instances/decorators
    context_schema=Context,       # dataclass/TypedDict -> request.runtime.context
    checkpointer=InMemorySaver(), # REQUIRED for interrupts / multi-turn persistence
    state_schema=MyState,         # optional custom graph state
    store=InMemoryStore(),        # optional long-term store -> request.runtime.store
)
```

**Invocation contract**

```python
# no context schema
agent.invoke({"messages": [{"role": "user", "content": "hi"}]})

# with context_schema: pass a Context instance (NOT a dict of configurable keys)
agent.invoke(
    {"messages": [{"role": "user", "content": "hi"}]},
    context=Context(user_id="user_123"),
)
```

> ⚠️ **Common mistake.** Older middleware examples in this KB pass `config={"configurable": {...}}`.
> That is the **LangGraph** convention. In LangChain v1 middleware you read
> `request.runtime.context.<field>` and supply the value via `context=` or `configurable` mapped
> through your runtime — pick one style and stay consistent.

**Async:** `await agent.ainvoke(...)`, `agent.astream(...)`, `agent.astream_events(...)`.

---

## 2. Middleware — the real contract

Source: <https://docs.langchain.com/oss/python/langchain/middleware>

### 2.1 Model-call middleware (decorator form)

```python
from dataclasses import dataclass
from typing import Callable
from langchain.agents.middleware import wrap_model_call, ModelRequest, ModelResponse

@dataclass
class Context:
    user_jurisdiction: str
    compliance_frameworks: list[str]

@wrap_model_call
def inject_compliance_rules(
    request: ModelRequest,
    handler: Callable[[ModelRequest], ModelResponse],
) -> ModelResponse:
    # read runtime context
    frameworks = request.runtime.context.compliance_frameworks

    if "GDPR" in frameworks:
        # transient override: affects THIS call only, never persisted
        request = request.override(messages=[
            *request.messages,
            {"role": "user", "content": "- No PHI without authorization"},
        ])

    return handler(request)
```

**What `request` exposes:** `messages`, `tools`, `model`, `system_prompt`, `state`,
`runtime` (`.context`, `.store`, `.trace_id`), plus `response_format`.

**`request.override(...)` accepts:** `model=`, `tools=`, `messages=`, `system_prompt=`,
`response_format=`, `tool_choice=`.

### 2.2 Four verified middleware use-cases

```python
# (a) model routing / cost tier
@wrap_model_call
def context_based_model(request, handler):
    tier = request.runtime.context.cost_tier
    request = request.override(model={"premium": premium_model, "budget": budget_model}.get(tier, standard_model))
    return handler(request)

# (b) tool filtering by permission
@wrap_model_call
def context_based_tools(request, handler):
    role = request.runtime.context.user_role
    if role == "viewer":
        request = request.override(tools=[t for t in request.tools if t.name.startswith("read_")])
    elif role == "editor":
        request = request.override(tools=[t for t in request.tools if t.name != "delete_data"])
    return handler(request)

# (c) output schema by environment
@wrap_model_call
def context_based_output(request, handler):
    if request.runtime.context.user_role == "admin":
        request = request.override(response_format=AdminResponse)
    return handler(request)

# (d) per-user model preference from Store
@wrap_model_call
def store_based_model(request, handler):
    prefs = request.runtime.store.get(("preferences",), request.runtime.context.user_id)
    if prefs and prefs.value.get("preferred_model") in MODEL_MAP:
        request = request.override(model=MODEL_MAP[prefs.value["preferred_model"]])
    return handler(request)
```

### 2.3 Built-in provider-agnostic middleware

Import all from `langchain.agents.middleware`:

| Middleware | One-line purpose |
|---|---|
| `ToolErrorMiddleware` | Convert tool exceptions into model-visible error messages |
| `ToolRetryMiddleware` | Retry failed tool calls with exponential backoff |
| `ModelRetryMiddleware` | Retry failed model calls |
| `ModelFallbackMiddleware` | Fall back to a secondary model |
| `SummarizationMiddleware` | Summarise history near the token limit |
| `HumanInTheLoopMiddleware` | Pause for approve/edit/reject/respond |
| `ModelCallLimitMiddleware` | Cap model calls (cost guard) |
| `ToolCallLimitMiddleware` | Cap tool executions |
| `PIIMiddleware` | Detect/redact/mask/block/hash PII |
| `TodoListMiddleware` | Give the agent task planning |
| `LLMToolSelectorMiddleware` | Pre-select relevant tools with a small model |
| `ShellToolMiddleware` | Persistent shell session |
| `FilesystemMiddleware` | Filesystem access + long-term memory |
| `SubagentMiddleware` | Spawn subagents |
| `ContextEditingMiddleware` | Trim/clear tool uses to save tokens |
| `RubricGradingMiddleware` (beta) | Self-evaluate against a rubric and iterate |

### 2.4 `PIIMiddleware` — exact signature

```python
PIIMiddleware(
    pii_type,                      # "email" | "credit_card" | "ip" | "mac_address" | "url" | custom
    strategy="redact",             # "block" | "redact" | "mask" | "hash"
    detector=None,                 # regex str | compiled regex | Callable[[str], list[PIIMatch]]
    apply_to_input=True,
    apply_to_output=False,         # needs langchain>=1.3.2 to redact *streamed* output
    apply_to_tool_results=False,
)
```

```python
agent = create_agent(
    model="openai:gpt-5.5",
    tools=[customer_service_tool],
    middleware=[
        PIIMiddleware("email", strategy="redact", apply_to_input=True),
        PIIMiddleware("credit_card", strategy="mask", apply_to_input=True),
        PIIMiddleware("api_key", detector=r"sk-[a-zA-Z0-9]{32}", strategy="block"),
    ],
)
```

### 2.5 `HumanInTheLoopMiddleware` — needs a checkpointer

```python
from langchain.agents.middleware import HumanInTheLoopMiddleware
from langgraph.checkpoint.memory import InMemorySaver

agent = create_agent(
    model="openai:gpt-5.5",
    tools=[write_file, execute_sql, read_data],
    middleware=[
        HumanInTheLoopMiddleware(
            interrupt_on={
                "write_file": True,                                       # all decisions
                "execute_sql": {"allowed_decisions": ["approve", "reject"]},
                "read_data": False,                                        # no approval
            },
            description_prefix="Tool execution pending approval",
        ),
    ],
    checkpointer=InMemorySaver(),   # REQUIRED, else interrupts cannot resume
)
```

### 2.6 `SummarizationMiddleware`

```python
SummarizationMiddleware(
    model="openai:gpt-5.4-mini",
    trigger=("tokens", 4000),
    keep=("messages", 10),
)
```

---

## 3. Streaming — three distinct APIs (do not mix them up)

| API | Shape | Use when |
|---|---|---|
| `agent.stream(input, stream_mode=[...], version="v2")` | sync iterator of dicts with `type`/`data` | you want token + node-update events |
| `agent.stream_events(input, config=..., version="v3")` | rich stream with `.interleave()` / `.output` | you want typed messages & tool-call events |
| `model.astream_events(input, version="v2")` | raw LCEL event dicts (`on_chat_model_stream`) | you are instrumenting a bare model/chain |

### 3.1 `stream(stream_mode=..., version="v2")`

```python
from langchain.messages import AIMessage, AIMessageChunk

for chunk in agent.stream(
    {"messages": [{"role": "user", "content": "Weather in Boston?"}]},
    stream_mode=["messages", "updates", "custom"],
    version="v2",
):
    if chunk["type"] == "messages":
        token, metadata = chunk["data"]
        if isinstance(token, AIMessageChunk) and token.text:
            print(token.text, end="|")
    elif chunk["type"] == "updates":
        for source, update in chunk["data"].items():
            if source in ("model", "tools"):
                pass  # completed message available at update["messages"][-1]
```

### 3.2 `stream_events(version="v3")`

```python
from langchain_core.utils.uuid import uuid7
from langgraph.checkpoint.memory import InMemorySaver

agent = create_agent("openai:gpt-5.5", tools=[get_weather], checkpointer=InMemorySaver())
config = {"configurable": {"thread_id": str(uuid7())}}

stream = agent.stream_events(
    {"messages": [{"role": "user", "content": "What is the weather in SF?"}]},
    config=config,
    version="v3",
)

for kind, item in stream.interleave("messages", "tool_calls"):
    if kind == "messages":
        for token in item.text:
            print(token, end="", flush=True)
    elif kind == "tool_calls":
        print(f"\nTool call: {item.tool_name}({item.input})")
        for delta in item.output_deltas:
            print(delta, end="", flush=True)
        print(f"\nTool result: {item.output}")

final_state = stream.output
```

### 3.3 Raw model events (`version="v2"` for `astream_events`)

```python
async for event in model.astream_events("Hello", version="v2"):
    match event["event"]:
        case "on_chat_model_start":  ...
        case "on_chat_model_stream": print(event["data"]["chunk"].text)
        case "on_chat_model_end":    ...
```

> **Version rule of thumb:** `stream()` and `stream_events()` → `version="v2"` / `"v3"`
> respectively as shown; `astream_events()` → `version="v2"`. Passing the wrong version is the
> single most common streaming bug.

---

## 4. Models — `init_chat_model`

```python
from langchain.chat_models import init_chat_model

model = init_chat_model(
    "openai:gpt-5.5",              # or model="gpt-5.5", model_provider="openai"
    temperature=0.5,
    timeout=300,
    max_tokens=25000,
    rate_limiter=InMemoryRateLimiter(...),
)
```

### Verified provider → model-ID patterns

| Provider prefix | Verified example |
|---|---|
| `openai:` | `openai:gpt-5.5`, `gpt-5.4-mini`, `gpt-5.4-nano` |
| `anthropic:` | `claude-sonnet-5`, `claude-sonnet-4-6` |
| `google_genai:` | `google_genai:gemini-3.6-flash` |
| `fireworks:` | `fireworks:accounts/fireworks/models/qwen3p5-397b-a17b` |
| `ollama:` | `ollama:devstral-2` |

> Model IDs move fast. Always confirm against
> <https://docs.langchain.com/oss/python/langchain/models> and your provider's model list
> before pinning one in production.

### `InMemoryRateLimiter`

```python
from langchain.rate_limiters import InMemoryRateLimiter

rate_limiter = InMemoryRateLimiter(
    requests_per_second=0.1,     # 1 request / 10s
    check_every_n_seconds=0.1,
    max_bucket_size=10,          # max burst
)
model = init_chat_model("openai:gpt-5.5", rate_limiter=rate_limiter)
```

> It limits **request count only**, not request *size*. For token budgets use
> `ModelCallLimitMiddleware` and the LangSmith cost dashboards, not this limiter.

---

## 5. MCP — `MCPAdapter` (LangChain ≥ 1.4.0, beta)

```python
from langchain.agents import create_agent
from langchain.mcp import MCPAdapter

async def build_agent(target):
    async with MCPAdapter(target) as adapter:      # URL or server spec
        tools = await adapter.list_tools()
        # tools hold the client, so the agent stays usable after the context exits
        return create_agent("claude-sonnet-5", tools)
```

Install: `pip install "langchain[mcp]>=1.4.0"`.

**Migration note:** `langchain-mcp-adapters`' `MultiServerMCPClient` is **replaced** by
`MCPAdapter`. See <https://docs.langchain.com/oss/python/migrate/langchain-mcp-adapters>.

---

## 6. Multi-agent — `create_supervisor`

```bash
pip install langgraph-supervisor
```

```python
from langgraph_supervisor import create_supervisor
from langgraph.prebuilt import create_react_agent

math_agent = create_react_agent(model=model, tools=[add, multiply], name="math_expert",
                                prompt="You are a math expert. One tool at a time.")
research_agent = create_react_agent(model=model, tools=[web_search], name="research_expert",
                                    prompt="You are a world-class researcher. Do no math.")

workflow = create_supervisor(
    [research_agent, math_agent],     # positional: list of Pregel agents, unique names
    model=model,                      # required: supervisor LLM
    prompt="Route research vs math to the right expert.",
    add_handoff_messages=True,
)
app = workflow.compile()              # <-- required
result = app.invoke({"messages": [{"role": "user", "content": "FAANG headcount?"}]})
```

### Key `create_supervisor` parameters (all keyword-only except `agents`)

| Parameter | Default | Notes |
|---|---|---|
| `agents` | required | list of `Pregel`; names must be unique & non-empty |
| `model` | required | supervisor LLM; handoff tools bound via `bind_tools` |
| `tools` | `None` | extra tools; if any are handoff tools, you must supply one per agent |
| `prompt` | `None` | `str` \| `SystemMessage` \| `Callable(state)` \| `Runnable` |
| `output_mode` | `"last_message"` | or `"full_history"` |
| `add_handoff_messages` | `True` | add the (AIMessage, ToolMessage) handoff pair |
| `supervisor_name` | `"supervisor"` | node name; drives `transfer_back_to_<name>` |
| `parallel_tool_calls` | `False` | OpenAI/Anthropic only |
| `pre_model_hook` / `post_model_hook` | `None` | trimming / guardrails |

### Handoff tools

```python
from langgraph_supervisor import create_handoff_tool

create_handoff_tool(
    agent_name="math_expert",
    name="assign_to_math_expert",          # default: transfer_to_<agent_name>
    description="Assign a task to the math expert.",
    add_handoff_messages=True,
)
```

---

## 7. Tools — the two supported shapes

```python
# (a) decorator
from langchain.tools import tool

@tool
def get_weather(city: str) -> str:
    """Get weather for a city."""     # docstring becomes the tool description
    return f"Sunny in {city}"

# (b) class-based, with injected runtime
from langchain.tools import BaseTool
from langchain.agents.middleware import ToolRuntime

def get_user_info(runtime: ToolRuntime[Context]) -> str:
    user_id = runtime.context.user_id
    entry = runtime.store.get(("users",), user_id)
    return str(entry.value) if entry else "Unknown user"
```

**Rules that prevent silent failures**

1. The **docstring is the schema description** — it is what the model reads. Never leave it empty.
2. Type hints are mandatory; they generate the JSON schema.
3. Never put secrets in tool arguments — the model will happily invent them. Inject via
   `runtime` / closure instead.
4. Return strings or JSON-serialisable objects; return exceptions as *messages*, not raises,
   unless you also add `ToolErrorMiddleware`.

---

## 8. Environment variables that matter

| Variable | Effect |
|---|---|
| `LANGSMITH_TRACING=true` (or legacy `LANGCHAIN_TRACING_V2=true`) | enable tracing |
| `LANGSMITH_API_KEY` | LangSmith auth (tracing + evaluation) |
| `LANGSMITH_PROJECT` | default project name |
| `LANGSMITH_ENDPOINT` | self-hosted / EU data-residency endpoint |
| `OPENAI_API_KEY`, `ANTHROPIC_API_KEY`, … | provider auth |

```python
import os
os.environ["LANGSMITH_TRACING"] = "true"
os.environ["LANGSMITH_API_KEY"] = os.environ["SM_LANGSMITH_KEY"]  # from a secret manager
os.environ["LANGSMITH_PROJECT"] = "prod-secure-agent"
```

---

## 9. Minimal verified end-to-end snippet

Everything below is consistent with the signatures on this page — copy, paste, run.

```python
import os
from dataclasses import dataclass
from langchain.agents import create_agent
from langchain.agents.middleware import PIIMiddleware, wrap_model_call
from langchain.chat_models import init_chat_model
from langgraph.checkpoint.memory import InMemorySaver

os.environ["LANGSMITH_TRACING"] = "true"

@dataclass
class Ctx:
    tenant_id: str
    user_role: str

SYSTEM = "You are a secure enterprise assistant. Never expose data across tenants."

def lookup_order(order_id: str) -> str:
    """Look up an order by ID."""
    return f"Order {order_id}: shipped"

@wrap_model_call
def tenant_guard(request, handler):
    ctx = request.runtime.context
    allowed = [t for t in request.tools if ctx.user_role in ("admin", "analyst")]
    request = request.override(tools=allowed or request.tools)
    request = request.override(messages=[
        *request.messages,
        {"role": "system", "content": f"TENANT: {ctx.tenant_id} — never cross boundaries."},
    ])
    return handler(request)

agent = create_agent(
    model=init_chat_model("openai:gpt-5.5"),
    tools=[lookup_order],
    system_prompt=SYSTEM,
    middleware=[PIIMiddleware("email", strategy="redact"), tenant_guard],
    context_schema=Ctx,
    checkpointer=InMemorySaver(),
)

result = agent.invoke(
    {"messages": [{"role": "user", "content": "Where is order A-42?"}]},
    context=Ctx(tenant_id="tenant-a", user_role="analyst"),
)
print(result["messages"][-1].content)
```

---

## 10. Reference links (all checked)

- Agent factory — <https://docs.langchain.com/oss/python/langchain/agents>
- Middleware (incl. built-ins) — <https://docs.langchain.com/oss/python/langchain/middleware/built-in>
- Context engineering (`wrap_model_call`) — <https://docs.langchain.com/oss/python/langchain/context-engineering>
- Streaming — <https://docs.langchain.com/oss/python/langchain/streaming>
- Models & rate limiting — <https://docs.langchain.com/oss/python/langchain/models>
- MCP — <https://docs.langchain.com/oss/python/langchain/mcp>
- MCP migration — <https://docs.langchain.com/oss/python/migrate/langchain-mcp-adapters>
- Guardrails / PII — <https://docs.langchain.com/oss/python/langchain/guardrails>
- Human-in-the-loop — <https://docs.langchain.com/oss/python/langchain/human-in-the-loop>
- Supervisor — <https://github.com/langchain-ai/langgraph-supervisor-py>
- Changelog — <https://docs.langchain.com/oss/python/releases/changelog>

---

*Status: verified against live docs on the date this file was written. If a signature here fails, the
docs moved — re-check §10 before trusting any other file in this knowledge base.*

## Official documentation refresh (verified 2026)

| Topic | Official page (full URL) | What changed / what it authorises |
|---|---|---|
| Structured output | https://docs.langchain.com/oss/python/langchain/structured-output | `response_format` accepts a Pydantic type or an explicit strategy, and the validated result is returned in the `structured_response` state key. |
| Streaming | https://docs.langchain.com/oss/python/langchain/streaming | Agents stream with `stream_events(..., version="v3")`, and `stream(..., version="v2")` yields `StreamPart` dictionaries keyed by `type`, `ns` and `data`. |
| Prebuilt middleware | https://docs.langchain.com/oss/python/langchain/middleware/built-in | The catalogue lists 21 provider-agnostic middleware, and several carry a minimum `langchain` version. |
| Agent evaluations | https://docs.langchain.com/oss/python/langchain/test/evals | `agentevals` provides `create_trajectory_match_evaluator` in strict, unordered, subset and superset modes, plus an LLM-as-judge evaluator. |
| Changelog | https://docs.langchain.com/oss/python/releases/changelog | `langchain` 1.5 requires Python 3.11 or later and adds `summarizer=` to `SummarizationMiddleware`; `langchain-core` 1.7 changes tool-call argument streaming. |
| SDK reference | https://reference.langchain.com/python/langsmith | The authoritative Python SDK reference lists `Client`, `AsyncClient`, `RunTree`, `LangSmithSecret`, `AgentAddress`, `DatasetVersion` and the typed error hierarchy. |

### Corrections and current facts

- Section 0, row 6 is wrong. The current documentation uses `fireworks:accounts/fireworks/models/glm-5p2` verbatim, on both the Python streaming page and the JavaScript agents page, so the verdict "not a real Fireworks model path" must be reversed.
- Section 0, row 7 is wrong for the same reason. `ollama:north-mini-code-1.0` appears verbatim in the current documentation, so the verdict "fictional Ollama tag" must be reversed.
- Section 0, row 3 over-corrects. `gpt-5.4-nano` does not appear on any page fetched in this refresh, and the documented identifiers are `gpt-5-nano`, `gpt-5.4-mini`, `gpt-6.1-sol`, `claude-sonnet-4-6`, `claude-sonnet-5` and `google_genai:gemini-4-hydrogen`. `openai:gpt-5.5` and `google_genai:gemini-3.6-flash` from the table in section 4 were also not observed on the pages fetched.
- The middleware table in section 2.3 is missing documented entries: model refusal, model router, auto mode, provider tool search, file search and LLM tool emulator. It also omits the version floors: `ToolErrorMiddleware` requires `langchain>=1.3.14`, and streamed-output PII redaction requires `langchain>=1.3.2`.
- `SummarizationMiddleware` in section 2.6 is missing the `summarizer=` parameter added in `langchain` 1.5, which replaces the model call while keeping the middleware's own trigger and retention decisions. The default `keep` is the most recent 20 messages, and the default `trigger` is `None`, which means summarisation does not trigger automatically.
- From `langchain-core` 1.6.13, iterating `message.tool_calls` yields only the new fragment of the arguments, and `langchain-core` 1.7 replaces `block-delta` events with `tool-call-delta`. JavaScript clients reading the stream need `@langchain/react`, `@langchain/vue`, `@langchain/svelte` or `@langchain/angular` at 1.2.6 or later before the server is upgraded.
- The reference links in section 10 cover the OSS pages only. The LangSmith SDK references are on `reference.langchain.com`, at `https://reference.langchain.com/python/langsmith` and `https://reference.langchain.com/javascript/langsmith`. Section 8 also lists `LANGCHAIN_TRACING_V2` as a legacy alias, while the pages fetched in this refresh document `LANGSMITH_TRACING`, `LANGSMITH_API_KEY`, `LANGSMITH_ENDPOINT`, `LANGSMITH_AGENT_ID` and `LANGSMITH_AGENT_ENVIRONMENT`, so the alias should be treated as unconfirmed rather than documented. The `create_supervisor` section was not re-verified in this refresh, because the supervisor page was not among the pages fetched, so its claims should be treated as unchecked rather than confirmed.

### What to change in your code

- Reverse the two false corrections in section 0 and keep the model identifiers that the documentation actually uses, re-checking each against the models page before pinning one.
- Extend the middleware table with the six missing entries and annotate the version floors for `ToolErrorMiddleware` and streamed-output PII redaction.
- Extend the `SummarizationMiddleware` example with `keep=("messages", 20)`, an explicit `trigger`, and the `summarizer=` option.
- Add the two LangSmith SDK reference links to section 10 and adjust any code that accumulates tool-call arguments to the `langchain-core` 1.6.13 behaviour.

```python
from langchain.agents.middleware import ToolErrorMiddleware, ToolRetryMiddleware

middleware = [
    ToolErrorMiddleware(on_error=lambda exc, request: f"{request.tool_call['name']} failed."),
    ToolRetryMiddleware(max_retries=3, on_failure="error"),
]
```
