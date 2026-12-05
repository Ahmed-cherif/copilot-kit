# 14 — Troubleshooting & Migration Guide (LangChain v0.x → v1.x + LangSmith SDK)

> **Scope:** moving a v0.x codebase to LangChain **1.x** (Python and JS/TS), and debugging the
> failures that show up *after* the move. Every symptom below is a real error string, not a
> paraphrase — search for it verbatim.
>
> **Ground truth for APIs:** see [`11-verified-api-reference.md`](./11-verified-api-reference.md).
> If this file and file `11` disagree, **file `11` wins**.

---

## 0. 60-second triage flow

```
ImportError / ModuleNotFoundError      -> §2.1  (packaging, not logic)
Pydantic / validation explosion        -> §2.2  (version conflict)
Graph runs forever or stops early      -> §2.3  (recursion, checkpointers, interrupts)
No tokens in the UI / stream is empty   -> §2.4  (streaming version argument)
Model answers but never calls tools    -> §2.5  (schema, docstring, tool_choice)
LangSmith 401/403/404 or no traces     -> §2.6  (key, endpoint, env var name)
429 / context length / retries         -> §2.7  (provider limits)
asyncio / Windows / SSL                -> §2.8  (event loop, platform)
Slow but correct                       -> §4    (performance)
```

**80 % of "LangChain is broken" tickets are (a) a stale `langchain-core`, (b) a wrong
`version=` on a stream, or (c) a missing `checkpointer`.** Check those three first.

---

## 1. Migration: v0.x → v1.x

### 1.1 The one-screen migration table

| v0.x (removed / moved) | v1.x replacement | Package to install | Notes |
|---|---|---|---|
| `from langchain.chains import LLMChain` | LCEL: `prompt \| model \| parser`, or `from langchain_classic.chains import LLMChain` | `langchain-classic` | Legacy chains are **not** deleted, they moved out of the core wheel. |
| `from langchain.chains import create_retrieval_chain` | LCEL retriever → prompt → model, or `langchain_classic.chains` | `langchain-classic` | Prefer LCEL: it is what `create_agent` and LangGraph compose with. |
| `from langchain.agents import AgentExecutor` | `from langchain.agents import create_agent` | `langchain>=1` | `create_agent` returns a **compiled graph**, not an executor: `invoke/ainvoke/stream/astream_events/stream_events`. |
| `initialize_agent(tools, llm, agent="zero-shot-react-description")` | `create_agent(model, tools, system_prompt=...)` | `langchain>=1` | No `agent=` type string; the loop is the v1 agent runtime. |
| `from langchain.agents import create_react_agent` | `from langgraph.prebuilt import create_react_agent` | `langgraph` | Still supported, but it is a **LangGraph** prebuilt now, and takes `model=`/`prompt=`/`name=`. |
| `from langchain_mcp_adapters.client import MultiServerMCPClient` | `from langchain.mcp import MCPAdapter` | `langchain[mcp]>=1.4` | `async with MCPAdapter(target) as a: tools = await a.list_tools()`. |
| `callbacks=[MyHandler()]`, `BaseCallbackHandler` | **middleware** (`langchain.agents.middleware`) | `langchain>=1` | Middleware is the v1 replacement for callbacks inside agents. See §1.6. |
| `memory=ConversationBufferMemory(...)` | `checkpointer=InMemorySaver()` + graph state | `langgraph` | Short-term memory is thread-scoped state, not a `Memory` object. |
| `RunnableWithMessageHistory` | `create_agent(..., checkpointer=...)` + `thread_id` | `langgraph` | Pass `config={"configurable": {"thread_id": ...}}`. |
| `from langchain_community.chat_models import ChatOpenAI` | `from langchain_openai import ChatOpenAI` (or `init_chat_model`) | `langchain-openai` | Community integrations are being retired to dedicated packages. |
| `from langchain_community.vectorstores import FAISS` | `from langchain_<provider>...` / `langchain-classic` | provider pkg | Same rule: one package per integration. |
| `vector_store.asRetriever()` **in Python** | `vector_store.as_retriever()` | — | camelCase is the **JS/TS** spelling only. |
| `LLMChain(...).predict(x=...)` | `(prompt \| model \| parser).invoke({"x": ...})` | — | Positional/`predict` shims are gone from core. |
| `llm.stream()` + callbacks for tokens | `agent.stream(..., version="v2")` / `agent.stream_events(..., version="v3")` / `model.astream_events(..., version="v2")` | — | Wrong `version=` is the #1 streaming bug. |

### 1.2 Chains → LCEL

```python
# v0.x
from langchain.chains import LLMChain
from langchain.prompts import ChatPromptTemplate

chain = LLMChain(llm=llm, prompt=ChatPromptTemplate.from_template("Summarise: {text}"))
out = chain.predict(text=doc)
```

```python
# v1.x — LCEL (preferred)
from langchain_core.prompts import ChatPromptTemplate
from langchain_core.output_parsers import StrOutputParser

chain = ChatPromptTemplate.from_template("Summarise: {text}") | llm | StrOutputParser()
out = chain.invoke({"text": doc})
```

If you need the old class verbatim (large migration, no time to rewrite):

```bash
pip install langchain-classic
```

```python
from langchain_classic.chains import LLMChain   # works, but is a compatibility path
```

**Do not** mix `langchain_classic` chains into a `create_agent` tool list expecting v1
middleware/callbacks to see them — classic chains emit legacy callback events only.

### 1.3 AgentExecutor → `create_agent`

```python
# v0.x
from langchain.agents import initialize_agent, AgentType

agent = initialize_agent(
    tools, llm,
    agent=AgentType.ZERO_SHOT_REACT_DESCRIPTION,
    verbose=True,
    handle_parsing_errors=True,
)
result = agent.run("Weather in Boston?")
```

```python
# v1.x
from langchain.agents import create_agent

agent = create_agent(
    model="openai:gpt-5.5",        # "provider:model" or a BaseChatModel instance
    tools=tools,
    system_prompt="You are a careful assistant.",
    # middleware=[...],            # replaces callbacks
    # checkpointer=InMemorySaver(),# required for threads / interrupts
)
result = agent.invoke({"messages": [{"role": "user", "content": "Weather in Boston?"}]})
print(result["messages"][-1].text)
```

Behavioural deltas to plan for:

| AgentExecutor | `create_agent` |
|---|---|
| returns `{"output": str}` | returns **state dict**; read `result["messages"][-1]` |
| `max_iterations=15` | `config={"recursion_limit": 2 * max_steps}` (§2.3) |
| `handle_parsing_errors=True` | `ToolErrorMiddleware` / retry middleware |
| `verbose=True` | LangSmith tracing (§3.2) |
| callbacks | middleware (§1.6) |
| `return_intermediate_steps=True` | the whole message list is already in state |

### 1.4 `create_react_agent` moved to LangGraph

```python
# v0.x
from langchain.agents import create_react_agent
```

```python
# v1.x
from langgraph.prebuilt import create_react_agent

math_agent = create_react_agent(
    model=model,
    tools=[add, multiply],
    name="math_expert",          # unique name: needed by supervisor handoffs
    prompt="You are a math expert.",
)
```

For new code, prefer `langchain.agents.create_agent`; use the LangGraph prebuilt when you need
the older node names (`agent` / `tools`) or are wiring a `create_supervisor` from
`langgraph_supervisor`.

### 1.5 MCP client → `MCPAdapter`

```python
# v0.x
from langchain_mcp_adapters.client import MultiServerMCPClient

client = MultiServerMCPClient({"weather": {"url": URL, "transport": "streamable_http"}})
tools = await client.get_tools()
```

```python
# v1.x  (langchain >= 1.4.0)
from langchain.agents import create_agent
from langchain.mcp import MCPAdapter

async def build(target):
    async with MCPAdapter(target) as adapter:
        tools = await adapter.list_tools()
        return create_agent("claude-sonnet-5", tools)

agent = await build("http://localhost:8000/mcp")
```

Keep `langchain-mcp-adapters` installed only if you still import `MultiServerMCPClient`
directly — it is **not** the v1 path, and the two tool objects are not interchangeable in
middleware signatures.

### 1.6 Callbacks → middleware

Callbacks still exist at the `langchain_core` level (raw runnables and LangSmith), but inside
agents the v1 extension point is middleware.

| Old callback hook | Middleware equivalent |
|---|---|
| `on_chat_model_start` | `@wrap_model_call` — code before `handler(request)` |
| `on_llm_end` | `@wrap_model_call` — inspect `response` after `handler(request)` |
| `on_llm_error` | `ModelRetryMiddleware` / `ModelFallbackMiddleware` |
| `on_tool_start` | `@wrap_tool_call` — before `handler(...)` |
| `on_tool_end` | `@wrap_tool_call` — after `handler(...)` |
| `on_tool_error` | `ToolErrorMiddleware` / `ToolRetryMiddleware` |
| `on_agent_action` | `@before_model` / `@after_model` |
| token/cost accounting | `@wrap_model_call`, read `response` usage |
| PII scrubbing on callbacks | `PIIMiddleware` (input/output/tool-results) |
| human approval callback | `HumanInTheLoopMiddleware` + checkpointer |

```python
# v0.x
class MyHandler(BaseCallbackHandler):
    def on_tool_end(self, output, **kw): log(output)
agent.run(q, callbacks=[MyHandler()])
```

```python
# v1.x
from langchain.agents.middleware import wrap_tool_call

@wrap_tool_call
def log_tools(request, handler):
    result = handler(request)
    print(f"[tool] {request.tool_call['name']} -> {str(result)[:200]}")
    return result

agent = create_agent(model, tools, middleware=[log_tools])
```

Full middleware catalogue and exact `request.override(...)` fields:
[`11-verified-api-reference.md` §2](./11-verified-api-reference.md).

### 1.7 Python vs JS naming

| Concept | Python | JS/TS |
|---|---|---|
| retriever from vector store | `vs.as_retriever()` | `vs.asRetriever()` |
| tool decorator | `from langchain.tools import tool` | `import { tool } from "@langchain/core/tools"` |
| agent factory | `create_agent` | `createAgent` |
| react prebuilt | `langgraph.prebuilt.create_react_agent` | `@langchain/langgraph/prebuilt` → `createReactAgent` |
| streaming events | `astream_events(..., version="v2")` | `streamEvents(..., { version: "v2" })` |

`asRetriever` in Python raises `AttributeError: 'FAISS' object has no attribute 'asRetriever'`;
`as_retriever` in TypeScript raises `TypeError: vs.as_retriever is not a function`. Both are
spelling, not version, errors.

### 1.8 The `langchain-community` retirement

`langchain-community` is a **holding pen**, not a stable API surface. During v1 adoption:

1. Find every import: `grep -rn "langchain_community" --include=*.py .`
2. Replace with the dedicated package (`langchain-openai`, `langchain-anthropic`,
   `langchain-postgres`, `langchain-chroma`, …).
3. For anything with no successor yet, pin `langchain-community<0.4` **and** the exact
   `langchain-core` that satisfies it, or vendor the loader locally.
4. Never let a `langchain-community` shim pull in an old `langchain-core` — that is the root
   cause of most §2.2 pydantic explosions.

### 1.9 Mechanical migration checklist

- [ ] Freeze: `pip freeze > requirements.pre-v1.txt` (or commit the lockfile).
- [ ] `grep -rn "from langchain.chains\|AgentExecutor\|initialize_agent\|asRetriever" .`
- [ ] `grep -rn "langchain_community" .`
- [ ] Replace agents first (they dominate runtime behaviour), chains second.
- [ ] Convert callbacks → middleware only where behaviour must change; leave pure
      observability callbacks on raw runnables.
- [ ] Re-run the eval suite **before** touching prompts (v1 changes tool-call formatting).
- [ ] Diff traces v0 vs v1 in LangSmith on the same dataset; budget for a prompt re-tune.

---

## 2. Troubleshooting matrix

### 2.1 Imports & packaging

| Symptom | Likely cause | Fix |
|---|---|---|
| `ImportError: cannot import name 'AgentExecutor' from 'langchain.agents'` | v1 installed; executor removed from core | `from langchain.agents import create_agent`; only use `AgentExecutor` via `langchain-classic` with a pinned `langchain-core`. |
| `ModuleNotFoundError: No module named 'langchain.chains'` | legacy chains moved out of the core wheel | `pip install langchain-classic` then `from langchain_classic.chains import ...`, or rewrite as LCEL. |
| `ImportError: cannot import name 'create_react_agent' from 'langchain.agents'` | function moved to LangGraph | `from langgraph.prebuilt import create_react_agent`; `pip install -U langgraph`. |
| `ModuleNotFoundError: No module named 'langchain.mcp'` | LangChain < 1.4 | `pip install -U "langchain[mcp]>=1.4"`. |
| `ImportError: cannot import name 'MCPAdapter'` | old `langchain-mcp-adapters` shadowing, or too-old core | Uninstall `langchain-mcp-adapters`; check `pip show langchain` reports ≥ 1.4. |
| `ModuleNotFoundError: No module named 'langchain.agents.middleware'` | LangChain 0.x still installed | `pip install -U "langchain>=1"`; verify with §6.1. |
| `ModuleNotFoundError: No module named 'langgraph_supervisor'` | separate package | `pip install langgraph-supervisor`. |
| `ImportError: cannot import name 'tool' from 'langchain.agents'` | decorator relocated | `from langchain.tools import tool`. |
| Two installs of `langchain` (user site + venv) | `pip` and `python` from different interpreters | Always `python -m pip ...`; confirm with `python -c "import langchain; print(langchain.__file__)"`. |

### 2.2 Pydantic v1/v2 conflicts

| Symptom | Likely cause | Fix |
|---|---|---|
| `PydanticUserError: A non-annotated attribute was detected` | class uses v1 semantics under v2 | Annotate every field; `model_config = ConfigDict(arbitrary_types_allowed=True)`. |
| `TypeError: BaseModel.__init__() takes 1 positional argument but 2 were given` | v2 model built v1-style (`Model(a, b)`) | Use keyword args only. |
| `pydantic.errors.PydanticImportError: 'pydantic.v1'` / `cannot import name 'v1' from 'pydantic'` | `pydantic<2` with a package requiring v2 | `pip install "pydantic>=2.7,<3"`; do not rely on the v1 shim in new code. |
| `ValidationError: 1 validation error for ... content ... str type expected` | message dict vs `BaseMessage` mixing | Pass `{"role": ..., "content": ...}` dicts or `HumanMessage(...)`; never raw strings inside `messages`. |
| `PydanticSerializationError` when streaming/`dumpd` | non-serialisable object in state (client, lock, DataFrame) | Keep such objects out of graph state; store IDs, or `ConfigDict(arbitrary_types_allowed=True)`. |
| Everything imports but tools fail schema build | two `pydantic` copies on `sys.path` | `python -c "import pydantic,sys;print(pydantic.VERSION, pydantic.__file__)"`; clean `site-packages`. |

### 2.3 Graph, state, recursion, interrupts

| Symptom | Likely cause | Fix |
|---|---|---|
| `GraphRecursionError: Recursion limit of 25 reached without hitting a stop condition` | agent looping (tool always fails / model never finishes) | Raise `config={"recursion_limit": 60}` **and** fix the loop; add `ModelCallLimitMiddleware`/`ToolCallLimitMiddleware`. |
| `ValueError: No checkpointer set` (interrupt resume) | `HumanInTheLoopMiddleware` without a checkpointer | `create_agent(..., checkpointer=InMemorySaver())`. |
| Interrupts return immediately instead of pausing | no checkpointer, or no `thread_id` | Both are required: checkpointer **and** `config={"configurable": {"thread_id": "t1"}}`. |
| `KeyError: 'thread_id'` / state resets each call | config missing `configurable.thread_id` | Reuse one `thread_id` per conversation; `uuid7()` per new thread. |
| `InvalidUpdateError: Expected node ... to update` | node returned a key not in the state schema | Return only declared state keys, or extend `state_schema`. |
| `KeyError: 'messages'` on a subgraph result | reading a key the subgraph does not expose | Read the parent state, or add the channel to the subgraph schema. |
| Handoff to subagent fails: `ValueError: ... duplicate ...` | two agents share `name=` | Give every `create_react_agent`/`create_agent` a unique `name=`. |
| `GraphRecursionError` only in production | retry middleware multiplying steps | Lower retry counts; raise `recursion_limit` proportional to `1 + retries`. |

### 2.4 Streaming

| Symptom | Likely cause | Fix |
|---|---|---|
| Stream yields nothing / only final state | wrong `version=` | `stream(..., version="v2")`, `stream_events(..., version="v3")`, `astream_events(..., version="v2")`. |
| `ValueError: Unsupported version: v1` | v1 event format removed | Move to `version="v2"` (events) / `"v3"` (`stream_events`). |
| `KeyError: 'data'` while iterating chunks | `stream_mode` not requested | `stream(..., stream_mode=["messages", "updates"], version="v2")` then branch on `chunk["type"]`. |
| Tokens arrive but `chunk.content` is empty | reasoning/tool-call chunks | Read `chunk.text`; guard with `isinstance(chunk, AIMessageChunk)`. |
| Duplicate tokens (each printed twice) | subscribing to both `messages` and node `updates` | Print only from `type == "messages"`. |
| `TypeError: object async_generator can't be used in 'await'` | `await agent.astream(...)` | Async generators are iterated: `async for chunk in agent.astream(...)`. |
| Streaming works sync, hangs async | blocking call inside async function | Use `ainvoke`/`astream` end-to-end; no `time.sleep`, no sync HTTP in the loop. |
| No `on_chat_model_stream` events | tracing an agent, not a model | `astream_events` on the **model/runnable**; agents use `stream_events`. |

### 2.5 Tools

| Symptom | Likely cause | Fix |
|---|---|---|
| Tools never called; model just answers | missing docstring / type hints → empty schema | Add a docstring **and** typed params: `def get_weather(city: str) -> str: """..."""`. |
| `ValidationError ... field required` from a tool | arg names/types don't match the schema the model saw | Read the emitted schema (§3.5) and align names exactly. |
| `tool_calls == []` even though tools are passed | `tool_choice="none"`, or model forced to text | Remove `tool_choice="none"`; use `"auto"`/`"required"` deliberately. |
| `TypeError: 'StructuredTool' object is not callable` | calling the tool object directly | `tool.invoke({...})` (or `tool.func`). |
| Tool result silently dropped | returned a non-`str`/JSON-able object | Return `str`, dict, list of primitives; wrap DataFrames as `to_dict()`. |
| `ValueError: Tool name ... is invalid` | spaces/dots in `@tool("my tool")` | Use `snake_case` identifiers only. |
| Model calls the wrong tool repeatedly | overlapping descriptions | Rewrite docstrings to state *when not* to use the tool; add `LLMToolSelectorMiddleware`. |
| `ToolException` surfaces as a crash | no error middleware | `ToolErrorMiddleware` (model-visible message) / `ToolRetryMiddleware`. |

### 2.6 LangSmith

| Symptom | Likely cause | Fix |
|---|---|---|
| `401 Unauthorized` / `LangSmithAuthError` | bad/rotated key, wrong workspace | Regenerate `LANGSMITH_API_KEY`; confirm it belongs to `LANGSMITH_WORKSPACE_ID` if set. |
| `403` on a project | key lacks project access / wrong tenant | Check workspace role and `LANGSMITH_ENDPOINT` tenant. |
| `404` on runs | self-hosted endpoint wrong, or EU vs US mismatch | Set `LANGSMITH_ENDPOINT=https://api.smith.langchain.com` (or your self-hosted `/api`). |
| No traces at all, no error | tracing env var not set or set after import | Export `LANGSMITH_TRACING=true` **before** the process starts (§3.2). |
| Traces land in `default` project | `LANGSMITH_PROJECT` unset | Export `LANGSMITH_PROJECT=my-service-dev`. |
| `SSLError: certificate verify failed` | corporate MITM proxy | `REQUESTS_CA_BUNDLE` / `SSL_CERT_FILE` to the corporate root CA; don't disable verification. |
| `LangSmithConnectionError` / timeouts | egress blocked, VPN, DNS | Whitelist the endpoint; test with `curl -H "x-api-key: $LANGSMITH_API_KEY" $LANGSMITH_ENDPOINT/runs`. |
| Trace has no child spans | `@traceable` applied **above** a cached/compiled call | Decorate the inner function; don't cache past the traced boundary. |

### 2.7 Provider limits, rate limits, context

| Symptom | Likely cause | Fix |
|---|---|---|
| `429 Too Many Requests` / `RateLimitError` | RPM/TPM exceeded, or retry storm (§4.4) | `InMemoryRateLimiter`, exponential backoff, `ModelRetryMiddleware(max_attempts=...)`; batch offline work. |
| `429` only under concurrency | fan-out > quota | Cap concurrency (`asyncio.Semaphore`), stagger starts, raise provider tier. |
| `ContextLengthExceededError` / `maximum context length` | history + tool outputs > window | `SummarizationMiddleware(trigger=("tokens", N), keep=("messages", 10))`, `ContextEditingMiddleware`, truncate tool results. |
| `400 invalid_request_error: tool_choice` | provider doesn't support that `tool_choice` value | Use `"auto"`; check provider docs for forced-tool support. |
| Intermittent `500`/`503` from provider | upstream instability | Retry middleware + `ModelFallbackMiddleware` to a second provider. |
| `insufficient_quota` | billing, not rate limit | Fix account billing; retries will never succeed. |

### 2.8 Async, event loop, platform (incl. Windows)

| Symptom | Likely cause | Fix |
|---|---|---|
| `RuntimeError: asyncio.run() cannot be called from a running event loop` | calling `asyncio.run` inside Jupyter/FastAPI | Use `await` directly; in notebooks use `await main()` (top-level await). |
| `RuntimeError: This event loop is already running` | `nest_asyncio`-free nested `run_until_complete` | Don't nest loops; make the caller async. |
| `RuntimeError: Event loop is closed` (Windows, httpx) | `asyncio.run()` per request recreating Proactor loop | Create one loop per process, reuse the `AsyncClient`; or `asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())`. |
| `NotImplementedError` on Windows with subprocess tools | Proactor loop lacks some APIs | `WindowsSelectorEventLoopPolicy` for that tool, or run the tool in a thread pool. |
| `OSError: [WinError 10013]` binding a port | port in use / firewall | Change port; check `netstat -ano \| findstr :8000`. |
| `FileNotFoundError` on long paths | Windows 260-char limit | Enable long paths (`LongPathsEnabled=1`) or shorten the venv path. |
| `UnicodeDecodeError` reading config/logs | cp1252 default encoding | `encoding="utf-8"` everywhere; `PYTHONUTF8=1`. |
| `ModuleNotFoundError` only in one shell | `py`/`python`/venv mismatch | `where python`, `python -m pip -V`; use `python -m` consistently. |
| `[SSL: CERTIFICATE_VERIFY_FAILED]` on corporate Windows | missing root CA in certifi | `pip install --upgrade certifi`, set `SSL_CERT_FILE`; never `verify=False` in prod. |

---

## 3. Debugging recipes

### 3.1 Reproduce in the smallest possible script

Cut the failing path to: model + one tool + one message. If that passes but the app fails, the
difference is **configuration** (env vars, checkpointer, middleware order) — diff both lists.

### 3.2 Enable LangSmith tracing locally

```bash
# .env (loaded before any langchain import)
LANGSMITH_TRACING=true
LANGSMITH_API_KEY=lsv2_pt_...
LANGSMITH_PROJECT=my-service-dev
# LANGSMITH_ENDPOINT=https://api.smith.langchain.com   # or your self-hosted /api
```

```python
# verify inside the process, before building the agent
import os
print({k: os.getenv(k) for k in
       ("LANGSMITH_TRACING", "LANGSMITH_PROJECT", "LANGSMITH_ENDPOINT")})

from langsmith import Client
print(Client().list_projects(limit=3))   # fails loudly on a bad key
```

Notes:
- `LANGSMITH_TRACING` is the current name; the legacy `LANGCHAIN_TRACING_V2=true` still works.
  It is read **at import/first-call time**, so setting it after `create_agent` may no-op.
- Traces are best-effort: network failures are logged and swallowed, so "no error" ≠ "traced".
- Use one project per environment (`-dev`, `-staging`, `-prod`) so 401s and noise are separable.

### 3.3 Find the failing span in the run tree

```python
from langsmith import Client

client = Client()
runs = list(client.list_runs(
    project_name="my-service-dev",
    filter='eq(status, "error")',
    limit=20,
))
bad = runs[0]
print(bad.id, bad.name, bad.error)

# walk children: the failing span is usually the deepest one with error != None
tree = client.read_run(bad.id)
for child in tree.child_runs():
    print(("ERROR " if child.error else "ok    "), child.name,
          child.run_type, (child.error or "")[:120], child.total_tokens)
```

For a run in progress or a unit test, use the in-process handle:

```python
from langsmith import traceable
from langsmith.run_helpers import get_current_run_tree

@traceable(run_type="chain", name="debug_me")
def step(x):
    rt = get_current_run_tree()          # RunTree of the *active* run
    print(rt.id, rt.trace_id, rt.name)
    return x
```

Reading a trace correctly:

| Where the error appears | What it means |
|---|---|
| deepest `llm` span | prompt/schema rejected by the provider — read `error` + `inputs.messages` |
| `tool` span | your Python raised; the message is the traceback tail |
| `chain` span, children all `ok` | your code after the graph (parsing, DB write) |
| no error, wrong output | prompt/logic bug, not infrastructure — compare to a good run |
| many short retry spans | retry storm (§4.4), not a hard failure |

### 3.4 Print message history

```python
result = agent.invoke({"messages": [{"role": "user", "content": "Weather in Boston?"}]})

for m in result["messages"]:
    m.pretty_print()          # role, content, tool_calls, tool_call_id
```

`pretty_print()` shows everything the model saw, including `AIMessage.tool_calls` and
`ToolMessage` results — this is the fastest way to spot "tool never called" and
"tool result not fed back". For logs, use `str(m.pretty_repr())` or
`m.model_dump(exclude_none=True)`.

If the history is huge, print a summary instead:

```python
from collections import Counter
print(Counter(type(m).__name__ for m in result["messages"]))
print([tc["name"] for m in result["messages"] for tc in (m.tool_calls or [])])
```

### 3.5 Inspect the tool schema the model actually receives

```python
bound = model.bind_tools([get_weather])
print(bound.kwargs["tools"])          # exactly what goes over the wire

# or inspect the tool object
print(get_weather.name)
print(get_weather.description)                       # docstring
print(get_weather.args_schema.model_json_schema())   # pydantic v2 model
```

Checklist when a tool is never chosen:
1. `description` is non-empty and says *when* to use it.
2. Every parameter has a type annotation (no `**kwargs`, no untyped `x`).
3. Names are `snake_case` and match what your prompt promises.
4. Required vs optional is intentional (`Optional[...] = None` for optional).
5. The provider supports the `tool_choice` you set.

### 3.6 Inspect the graph

```python
print(agent.get_graph().draw_ascii())        # nodes/edges actually compiled
print(agent.get_graph().draw_mermaid())
print(agent.get_state(config).next)          # pending nodes (interrupts land here)
print(agent.get_state(config).values.keys())
```

If an interrupt "doesn't pause", `get_state(config).next` being empty proves the graph already
finished — i.e. the interrupt never fired (missing checkpointer / middleware not registered).

---

## 4. Performance troubleshooting

Measure first. Pull p50/p95/p99 from LangSmith (`latency_p99` per run type), not from wall-clock
guesses.

### 4.1 Slow first token (TTFT)

| Cause | Diagnosis | Fix |
|---|---|---|
| Cold container / import time | first request slow, rest fine | Warm the process; preload model client at startup. |
| Long system prompt / many tools | `inputs.messages` huge in trace | Shrink prompt; `LLMToolSelectorMiddleware`; lazy-load tools. |
| Streaming disabled | TTFT == full latency | Stream (`stream`/`stream_events`) so UI paints on first chunk. |

### 4.2 High p99 (tail latency)

- **Retries hide in the average.** A p99 of 40 s is often one 429 + two backoffs. Count retry
  spans per request; alert on `retries > 0` rate, not just latency.
- **Timeouts too generous.** Set provider `timeout=` (e.g. 60 s) and fail fast; a hung socket
  with no timeout is the classic p99 sink.
- **Connection pool exhaustion.** One shared `httpx.AsyncClient`; size the pool to your
  concurrency, not to defaults.
- **Unbounded fan-out or sync calls in async handlers.** Cap with `asyncio.Semaphore`; a
  blocking call in an async handler serializes the loop and appears as a tail spike.

### 4.3 Token bloat

| Symptom | Fix |
|---|---|
| Input tokens grow every turn | `SummarizationMiddleware` / `ContextEditingMiddleware`; trim tool results. |
| Tool output dominates tokens | Truncate at the tool boundary (`result[:2000]`), return IDs + summaries. |
| Same context resent per tool call | Expected in ReAct; reduce tool round-trips, batch calls. |
| Output tokens > needed | `max_tokens`, tighter `response_format`, shorter system prompt. |
| Cost per request rising, latency flat | Track `usage_metadata` per call; add a budget middleware. |

```python
for m in result["messages"]:
    if (u := getattr(m, "usage_metadata", None)):
        print(m.type, u["input_tokens"], u["output_tokens"], u.get("total_tokens"))
```

### 4.4 Retry storms

Signature: latency cliff + 429s + a plateau in request count above user traffic.

1. Count attempts per logical call (middleware or provider header).
2. Use **exponential backoff with jitter**, capped (e.g. 1,2,4,8 s ± jitter, max 4 attempts).
3. Add a circuit breaker per provider; fail over with `ModelFallbackMiddleware`.
4. Never retry non-retryable errors: 400, 401, 403, 404, `insufficient_quota`, validation.
5. Apply a client-side rate limiter (`InMemoryRateLimiter`) **below** the retry layer.

```python
RETRYABLE = (429, 500, 502, 503, 504)   # everything else fails fast
```

---

## 5. Pre-flight checklist before asking for help

Copy this into the issue. Missing items are the usual reason a maintainer cannot reproduce.

- [ ] **Versions + env**: output of §6.1 (Python and JS), OS/arch, Python/Node version, container?
- [ ] **Minimal repro**: one file, ≤ 60 lines, no private data, fails on a clean venv.
- [ ] **Exact error**: full traceback text (not a screenshot), first and last 20 lines.
- [ ] **Regression point**: `git log` / last known-good version, and what changed.
- [ ] **Tracing**: LangSmith run URL if it reproduces there; `LANGSMITH_TRACING` value.
- [ ] **Config**: model ID, `version=` used for streaming, checkpointer type, middleware list.
- [ ] **Data shape**: `pretty_print()` of the last 3 messages (redacted).
- [ ] **Tool schema**: `bound.kwargs["tools"]` (§3.5) if tools are involved.
- [ ] **What you tried** and **isolation**: does it fail with `create_agent(model, tools=[])`?
- [ ] **No secrets**: keys, tokens, PII removed from pasted traces and env dumps.

Fastest path to an answer: a repro that fails on `pip install langchain==<your version>` in a
fresh venv, plus the LangSmith run URL.

---

## 6. Version pinning and inspection

### 6.1 Check what is actually installed

**Python**

```bash
python -m pip show langchain langchain-core langchain-classic langgraph \
    langgraph-supervisor langsmith langchain-openai 2>/dev/null \
  | grep -E "^(Name|Version|Requires|Required-by):"
```

```bash
python - <<'PY'
from importlib.metadata import version, requires, PackageNotFoundError
for p in ("langchain", "langchain-core", "langchain-classic", "langchain-openai",
          "langgraph", "langgraph-supervisor", "langsmith"):
    try:
        print(f"{p:22} {version(p)}")
    except PackageNotFoundError:
        print(f"{p:22} <not installed>")
PY
```

**JS/TS**

```bash
npm ls langchain @langchain/core @langchain/langgraph @langchain/openai langsmith
# or
cat node_modules/langchain/package.json | grep '"version"'
```

**Runtime truth** (trust this over any lockfile):

```python
import langchain, langchain_core, langgraph, langsmith
print(langchain.__version__, langchain_core.__version__,
      langgraph.__version__, langsmith.__version__)
import sys; print(sys.executable)
```

### 6.2 Read the dependency contract instead of guessing

```bash
python -m pip show langchain | grep Requires
python -m pip check          # reports the conflicts pip already knows about
```

`pip check` is the single best 5-second diagnostic for §2.2. If it reports
`langchain-core ... has requirement pydantic>=2, but you have pydantic 1.x`, stop debugging code.

### 6.3 Pinning strategy

| Layer | Pin style | Why |
|---|---|---|
| `langchain` | `~=1.4` (minor-compatible) | Middleware/streaming APIs land in minors; allow patches. |
| `langchain-core` | **do not pin directly** | It is dictated by `langchain`, `langgraph`, and every integration. Pin only to resolve a conflict, and record why. |
| Provider packages (`langchain-openai`, …) | `~=1.0` | Must agree with the `langchain` major. |
| `langgraph`, `langgraph-supervisor` | `~=1.0`, `~=0.1` | Supervisor is pre-1.0: pin exactly in prod. |
| `langsmith` | `~=0.4` | Tracing/client API; upgrades are usually safe but change defaults. |
| `pydantic` | `>=2.7,<3` | v1 shims are a trap (§2.2). |
| `langchain-community` | `==<exact>` or remove | Unstable surface; never float it. |
| `langchain-classic` | `==<exact>` | Compatibility only; freeze it and plan removal. |

Rules that prevent 90 % of resolver pain:

1. **One source of truth.** Either `pyproject.toml` + lockfile (`uv.lock`/`poetry.lock`/`pip-tools`)
   or `requirements.txt` with hashes — not both.
2. **Pin the leaves, resolve the core.** Lock the whole graph in CI
   (`uv lock`, `pip-compile`), but keep human-facing constraints at the package you import.
3. **Never hand-edit `langchain-core`** in a lockfile to silence a conflict; upgrade the package
   that demands the newer core.
4. **Upgrade in one PR per layer**: (a) core trio, (b) provider packages, (c) supervisor/MCP.
   Run the eval suite between layers so a regression has one suspect.
5. **Reproduce prod from the lockfile**, never `pip install -U`. Record the CI matrix
   (Python 3.11/3.12/3.13 × pinned lockfile, plus an allowed-to-fail "latest" job).

```toml
# pyproject.toml — constraints example
[project]
dependencies = [
  "langchain~=1.4",
  "langchain-openai~=1.0",
  "langgraph~=1.0",
  "langgraph-supervisor==0.1.*",
  "langsmith~=0.4",
  "pydantic>=2.7,<3",
]
```

```bash
# reproducible install (never `pip install -U` in prod)
uv sync --frozen
# or
pip install --require-hashes -r requirements.lock
```

### 6.4 Upgrade drill (checklist)

1. `pip freeze > requirements.before.txt`, commit the lockfile.
2. Upgrade **core trio only** (`langchain`, `langchain-core`, `langgraph`).
3. `pip check` → must be clean.
4. Run the import smoke test: `create_agent`, one tool, `invoke`, `stream(version="v2")`,
   `stream_events(version="v3")`.
5. Run the eval suite; diff LangSmith traces against the previous experiment prefix.
6. Upgrade provider packages, repeat 3–5; delete now-unused `langchain_classic` imports.
7. Tag the lockfile with the LangChain major/minor it was validated against.

## Appendix — verbatim error index

Paste-ready strings for searching logs and issues:

```
ImportError: cannot import name 'AgentExecutor' from 'langchain.agents'
ModuleNotFoundError: No module named 'langchain.chains'
ModuleNotFoundError: No module named 'langchain.mcp'
PydanticUserError: A non-annotated attribute was detected
pydantic.errors.PydanticImportError: `pydantic.v1` has been removed
GraphRecursionError: Recursion limit of 25 reached without hitting a stop condition
ValueError: No checkpointer set
RuntimeError: asyncio.run() cannot be called from a running event loop
ValueError: Unsupported version: v1
LangSmithAuthError / 401 Unauthorized
RateLimitError: 429 / ContextLengthExceededError
```

---

*Companion files: [`11-verified-api-reference.md`](./11-verified-api-reference.md) (exact APIs),
[`09-performance-optimization.md`](./09-performance-optimization.md) (optimisation patterns),
[`05-langsmith-sdk.md`](./05-langsmith-sdk.md) (client/tracing reference).*
