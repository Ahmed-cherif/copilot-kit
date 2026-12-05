# 16 — Hackathon Playbook: Winning with LangChain + LangSmith

> **Thesis:** most teams build a chatbot and demo a happy path. Judges have seen that 40 times.
> You win by building a **system with evidence** — an agent whose quality is *measured*, whose
> failures are *visible*, and whose improvement is *automatic*. LangSmith is not a logging add-on
> in your project; it is the **product**.

---

## 1. What judges actually score

Typical rubric weights (adjust to your event, but the shape is stable):

| Criterion | Typical weight | What actually earns points |
|---|---|---|
| Problem relevance & impact | 20% | A specific user with a specific painful workflow — not "enterprises" |
| Technical execution | 25% | It runs, handles errors, has a real architecture |
| **Use of LangChain / LangSmith** | 25% | **Deep, load-bearing usage** — not `@traceable` sprinkled on top |
| Innovation | 15% | One genuinely new idea or combination |
| Demo & storytelling | 15% | A 3-minute narrative with a visible before/after |

**The 25% LangSmith slice is where most teams leave points on the table.** Below is exactly how to
max out that bucket.

---

## 2. The LangSmith depth ladder (climb as far as you can)

Each rung is worth points. Aim for rung 6+.

| Rung | Capability | Points signal |
|---|---|---|
| 1 | Tracing on (`LANGSMITH_TRACING=true`), runs visible | table stakes |
| 2 | **Structured metadata**: `tenant_id`, `user_id`, `session_id`, `prompt_version`, `model` | "they understand ops" |
| 3 | **Datasets** built from real inputs | "they test" |
| 4 | **Evaluators** — code + LLM-as-judge (`openevals`) | "they measure quality" |
| 5 | **Experiments** comparing prompt/model versions | "they iterate with evidence" |
| 6 | **CI quality gate** — a PR that fails on regression | "this ships" |
| 7 | **Production → dataset loop**: real failure becomes a test case automatically | ⭐ "this improves itself" |
| 8 | **Online monitors + alerts** on cost/latency/quality | ⭐ "this survives production" |
| 9 | **Human feedback** captured and fed back into evals | "humans in the loop" |

Rungs 7–9 are what separate a winner from a strong runner-up. They are also cheap to build —
maybe 90 minutes total — and they are *very* demo-able.

### The "closed loop" — your single strongest slide

```mermaid
flowchart LR
    P["Production run<br/>(real user)"] --> T["LangSmith trace"]
    T --> F{"quality signal<br/>low score / thumbs-down / error"}
    F -->|yes| D["Auto-added to<br/>regression dataset"]
    F -->|no| OK["monitored, kept"]
    D --> E["evaluate() in CI"]
    E --> G{"score >= gate?"}
    G -->|no| X["PR blocked<br/>+ failing example attached"]
    G -->|yes| R["deploy"]
    R --> P
```

Say this out loud in the demo: *"Every bad production interaction becomes a permanent test case,
and the next deploy cannot regress on it."* That sentence wins hackathons.

---

## 3. Solution blueprint (theme-agnostic)

You can swap the domain; the architecture is what scores. Default instantiation:
an **Enterprise Knowledge Copilot** that answers from documents, cites sources, and refuses to
cross tenant boundaries.

### 3.1 Architecture

```mermaid
flowchart TB
    U["User"] --> API["FastAPI<br/>/chat · /chat/stream · /feedback"]
    API --> MW["Middleware<br/>PII · authz · rate limit · audit"]
    MW --> AG["create_agent<br/>model + tools"]
    AG --> RAG["Retriever<br/>tenant-scoped"]
    AG --> SQL["Read-only SQL"]
    AG --> CP["Checkpointer<br/>multi-turn"]
    AG --> LS["LangSmith<br/>traces · feedback"]
    LS --> DS["Datasets"]
    DS --> EV["evaluate()"]
    EV --> CI["CI gate"]
    CI --> API
```

### 3.2 Component checklist (what to actually build)

| Component | Minimum viable | Impressive version |
|---|---|---|
| Agent | `create_agent` + 2 tools | + middleware stack, HITL on destructive tools |
| Retrieval | in-memory vector store | tenant-namespaced, citations with page refs |
| State | none | checkpointer + multi-turn threads |
| Streaming | none | SSE token streaming in the UI |
| Evaluation | 1 evaluator | correctness + groundedness + PII-leak, 3 experiments |
| Monitoring | traces | cost/latency dashboards + 1 alert |
| Feedback | none | 👍/👎 endpoint → LangSmith feedback → dataset |
| Deployment | localhost | one-command deploy + health checks |

### 3.3 Pick ONE differentiator

Don't do five half-features. Pick one and make it undeniable:

- **Self-improving eval loop** — production failures become tests (strongest)
- **Cost governor** — hard per-tenant budgets with graceful degradation ladder
- **Groundedness guard** — every claim must cite a retrieved span or it's rejected
- **Multi-agent with a real handoff protocol** — supervisor + specialists
- **Domain depth** — you know something the other teams don't (use this if you have it)

---

## 4. The 48-hour plan

### Hours 0–4 — Decide and skeleton
- [ ] Write the one-sentence problem statement
- [ ] Draw the architecture (copy §3.1)
- [ ] `git init`, create repo, `.env.example`, `LANGSMITH_TRACING=true`
- [ ] Get **one** traced model call working end-to-end
- [ ] Create the LangSmith project — confirm a run appears in the UI
- **Gate:** if a trace doesn't show up, stop and fix it now. Everything depends on it.

### Hours 4–12 — Core path
- [ ] Agent with 2–3 tools
- [ ] Retrieval working on real documents
- [ ] FastAPI `/chat` returning an answer
- [ ] Multi-turn with a checkpointer
- **Gate:** a stranger can ask a question and get a correct, cited answer.

### Hours 12–20 — Evaluation (do not skip)
- [ ] Build a 20–30 example dataset from real questions
- [ ] Write 3 evaluators (see §5.2)
- [ ] Run first experiment; record the baseline score
- **Gate:** you have a number. Screenshot it. This is your before/after.

### Hours 20–30 — Depth feature
- [ ] Build your one differentiator (§3.3)
- [ ] Add structured metadata + tags to every run
- [ ] Add feedback endpoint and wire 👍/👎 to LangSmith

### Hours 30–40 — Hardening
- [ ] Error handling: provider failure → `ModelFallbackMiddleware`
- [ ] PII redaction
- [ ] Rate limit
- [ ] `/healthz`, `/readyz`
- [ ] Re-run evals; show improvement vs baseline

### Hours 40–46 — Demo
- [ ] Record a **backup video** (live demos fail)
- [ ] Build the 3-minute script (§6)
- [ ] Prepare 2 "wow" screenshots: the trace tree, the experiment comparison
- [ ] Rehearse 3 times, timed

### Hours 46–48 — Buffer
- [ ] Freeze features. Fix only demo-path bugs.
- [ ] Sleep. A tired 3-minute pitch loses to a rested one.

---

## 5. Implementation snippets you will actually need

### 5.1 Traced agent with structured metadata

```python
import os
from dataclasses import dataclass
from langchain.agents import create_agent
from langchain.agents.middleware import PIIMiddleware
from langchain.chat_models import init_chat_model
from langgraph.checkpoint.memory import InMemorySaver

os.environ["LANGSMITH_TRACING"] = "true"
os.environ["LANGSMITH_PROJECT"] = "hackathon-demo"

@dataclass
class Ctx:
    tenant_id: str
    user_id: str
    session_id: str
    prompt_version: str = "v1"

def search_docs(query: str) -> str:
    """Search the knowledge base for passages relevant to the query."""
    return retriever.search(query, tenant_id=current_tenant.get())

agent = create_agent(
    model=init_chat_model("openai:gpt-5.5"),
    tools=[search_docs],
    system_prompt="Answer only from retrieved context. Cite sources. Never cross tenants.",
    middleware=[PIIMiddleware("email", strategy="redact"), PIIMiddleware("credit_card", strategy="mask")],
    context_schema=Ctx,
    checkpointer=InMemorySaver(),
)

def chat(message: str, ctx: Ctx) -> str:
    config = {
        "run_name": "chat.turn",
        "tags": [f"tenant:{ctx.tenant_id}", f"prompt:{ctx.prompt_version}"],
        "metadata": {
            "tenant_id": ctx.tenant_id,
            "user_id": ctx.user_id,
            "session_id": ctx.session_id,
            "prompt_version": ctx.prompt_version,
        },
    }
    result = agent.invoke(
        {"messages": [{"role": "user", "content": message}]},
        context=ctx,
        config=config,
    )
    return result["messages"][-1].content
```

### 5.2 Three evaluators (code + judge + safety)

```python
# evals/evaluators.py
from openevals.llm import create_llm_as_judge
from openevals.string import create_json_match_evaluator

# 1) LLM-as-judge: is the answer correct vs the reference?
correctness = create_llm_as_judge(
    model="openai:gpt-5.4-mini",
    prompt=(
        "You are grading an assistant.\n"
        "Question: {inputs.question}\n"
        "Answer: {outputs.answer}\n"
        "Reference: {reference_outputs.answer}\n"
        "Return 1 if the answer is factually equivalent, else 0."
    ),
    feedback_key="correctness",
)

# 2) Groundedness: every claim must be supported by retrieved context
groundedness = create_llm_as_judge(
    model="openai:gpt-5.4-mini",
    prompt=(
        "Context:\n{outputs.context}\n\nAnswer:\n{outputs.answer}\n\n"
        "Return 1 if every factual claim is supported by the context, else 0."
    ),
    feedback_key="groundedness",
)

# 3) Cheap deterministic guard: no PII leaked in the answer
import re
EMAIL = re.compile(r"[\w.+-]+@[\w-]+\.[\w.]+")

def no_pii_leak(inputs: dict, outputs: dict, **_) -> dict:
    leaked = bool(EMAIL.search(outputs.get("answer", "")))
    return {"key": "no_pii_leak", "score": 0.0 if leaked else 1.0}
```

### 5.3 The closed loop: production failure → permanent test

```python
# scripts/promote_failure.py
"""Promote a bad production run into the regression dataset."""
from langsmith import Client

client = Client()
DATASET = "regression-suite"

def promote(run_id: str, expected: str | None = None) -> None:
    run = client.read_run(run_id)

    client.create_examples(
        dataset_name=DATASET,
        examples=[{
            "inputs": run.inputs["messages"][-1] if isinstance(run.inputs.get("messages"), list) else run.inputs,
            "outputs": {"answer": expected} if expected else None,
            "metadata": {
                "source": "production_failure",
                "original_run_id": str(run.id),
                "captured_at": run.start_time.isoformat(),
            },
        }],
    )
    print(f"Promoted run {run_id} into {DATASET}")

if __name__ == "__main__":
    import sys
    promote(sys.argv[1], sys.argv[2] if len(sys.argv) > 2 else None)
```

### 5.4 Feedback endpoint (thumbs → LangSmith)

```python
# app/main.py (excerpt)
from fastapi import FastAPI
from pydantic import BaseModel
from langsmith import Client

app = FastAPI()
ls = Client()

class Feedback(BaseModel):
    run_id: str
    score: float          # 1.0 = 👍, 0.0 = 👎
    comment: str | None = None

@app.post("/feedback")
def feedback(fb: Feedback):
    ls.create_feedback(
        run_id=fb.run_id,
        key="user_score",
        score=fb.score,
        comment=fb.comment,
        source_info={"channel": "in_app"},
    )
    return {"ok": True}
```

> To make this work end-to-end, return the run id to the client. Read it from the trace context
> during the request (`langsmith.run_helpers.get_current_run_tree()`), or persist the mapping from
> your API request id to the agent run id.

### 5.5 CI quality gate

```python
# tests/test_quality_gate.py
import os
import pytest
from langsmith import evaluate

@pytest.mark.langsmith
def test_no_quality_regression():
    results = evaluate(
        lambda x: chat(x["question"], DEFAULT_CTX),
        data="regression-suite",
        evaluators=[correctness, groundedness, no_pii_leak],
        experiment_prefix=f"ci-{os.environ.get('GITHUB_SHA', 'local')[:7]}",
    )
    scores = [r["score"] for r in results if r.get("score") is not None]
    mean = sum(scores) / len(scores)
    assert mean >= 0.90, f"Quality regressed: {mean:.3f} < 0.90"
```

```yaml
# .github/workflows/eval.yml
name: eval-gate
on: [pull_request]
jobs:
  eval:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-python@v5
        with: {python-version: "3.11"}
      - run: pip install -e ".[dev]"
      - run: pytest tests/test_quality_gate.py -q
        env:
          LANGSMITH_API_KEY: ${{ secrets.LANGSMITH_API_KEY }}
          LANGSMITH_TRACING: "true"
          OPENAI_API_KEY: ${{ secrets.OPENAI_API_KEY }}
```

---

## 6. The 3-minute demo script

Word-for-word. Rehearse it. Do not improvise.

> **[0:00–0:20] The problem**
> "Teams ship LLM features and find out they broke in production. Today, quality is discovered by
> users. We built **⟨Name⟩** so quality is discovered *before* users — and every failure makes the
> next release stronger."

> **[0:20–1:10] Live: the thing works**
> Ask one real question in the UI. Let the answer stream in with citations.
> "Notice it cites sources — and it refused the second question because it was outside this tenant's
> data." *(Do the refusal on purpose. Judges love a visible boundary.)*

> **[1:10–1:50] The trace**
> Open LangSmith, click the run. "Here is the full tree — the model call, the two tool calls, the
> retrieval, latency per step, token cost. Every run carries tenant and prompt-version metadata, so
> we can slice any metric by customer or by prompt."

> **[1:50–2:30] The evidence**
> Open the experiment comparison. "We evaluated 30 real questions. v1 scored 0.78. After our
> groundedness guard, v2 scored 0.94. This isn't a vibe — it's a measured improvement, and it's
> in CI. If a PR drops below 0.90, merge is blocked."

> **[2:30–2:50] The loop (the money shot)**
> Give a bad answer, hit 👎. "That failed interaction just became a permanent test case. The next
> deploy cannot regress on it. The system gets harder to break over time."

> **[2:50–3:00] Close**
> "⟨Name⟩ turns LLM quality from hope into a measured, self-improving loop. Thank you."

**Backup:** screen-record this exact flow. If wifi dies, play the video and narrate over it.

---

## 7. Differentiation patterns that consistently place

| Pattern | Why it wins | Effort |
|---|---|---|
| **Before/after number** | Concrete evidence beats adjectives | low |
| **Visible refusal** | Shows safety is real, not a slide | low |
| **Auto-promoted failure** | Novel, memorable, demo-able in 10s | medium |
| **Cost-aware routing** | Judges think about margins | medium |
| **Human-in-the-loop approval** on a destructive tool | Shows production thinking | low |
| **Multi-tenant isolation** demoed with two tenants | Enterprise credibility | medium |
| **One domain insight** competitors lack | Unfakeable | you decide |

---

## 8. What kills submissions

- ❌ Tracing on but nothing *uses* it — no dataset, no evaluator, no experiment
- ❌ "AI assistant" with no specific user
- ❌ Live demo dependent on a flaky API key (no fallback, no recording)
- ❌ Feature sprawl: 6 half-built things, none working
- ❌ No error handling — first provider 429 ends the demo
- ❌ Secrets in the repo (instant disqualification risk; scan before submitting)
- ❌ Pitch longer than the demo

---

## 9. Retargeting this to any theme in 30 minutes

This kit is domeain-agnostic. To fit a specific hackathon theme:

1. **Swap the tools** (`app/tools.py`) — replace `search_docs` / `run_sql` with domain actions.
2. **Swap the corpus** (`evals/dataset.py`, run as `make seed`) - load the theme's documents/data.
3. **Rewrite the system prompt** (`app/agent.py`) — one paragraph.
4. **Swap 5 dataset examples** (`evals/dataset.py`) — enough to demo the loop.
5. **Keep everything else** — middleware, evals, CI, monitoring, feedback loop are theme-independent.

The evaluation and observability layer is what you're being scored on. It does not care what the
agent is about.

---

## 10. Pre-submission checklist

**Correctness**
- [ ] Cold start works: fresh clone → `.env` → one command → running
- [ ] README has copy-pasteable setup with no missing steps
- [ ] No secrets in git (`git log -p | grep -i "sk-"` returns nothing)

**LangSmith depth**
- [ ] Traces visible with metadata and tags
- [ ] Dataset exists with ≥20 examples
- [ ] ≥3 evaluators, ≥2 experiments compared
- [ ] CI gate present and passing
- [ ] Feedback → dataset path works

**Demo**
- [ ] Backup video recorded
- [ ] 3 minutes, rehearsed 3×, timed
- [ ] Two hero screenshots ready (trace tree, experiment comparison)
- [ ] Demo works on a machine that is not yours

**Judging**
- [ ] One-sentence problem statement memorized
- [ ] You can name your one differentiator in 5 words
- [ ] You can answer "what would you do with 6 more months?"

---

## 11. One-sentence pitches (pick and adapt)

- "⟨Name⟩ turns every bad LLM answer into a permanent test, so your agent gets harder to break
  with every release."
- "⟨Name⟩ gives teams a measured quality number for their agent — before users find the bugs."
- "⟨Name⟩ is the missing CI for LLM features: groundedness, cost and safety, gated on every PR."

---

*Pair this with `11-verified-api-reference.md` (correct APIs), `12-observability-runbook.md`
(production story) and `13-capstone-project.md` (full reference implementation).*
