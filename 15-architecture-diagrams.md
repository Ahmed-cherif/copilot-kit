# 15 — Architecture Diagrams

> All diagrams are **Mermaid sources** — they render natively on GitHub, GitLab, Obsidian, Notion
> and most IDEs. No image files to keep in sync.
>
> (The Mermaid MCP renderer needs a local Playwright/Chromium install, which is not available in
> this environment. The sources below are the source of truth; render them wherever you host docs.)

---

## 1. System architecture

```mermaid
flowchart TB
    subgraph Client
        UI["Web / Mobile / CLI"]
    end

    subgraph Edge["API Layer"]
        FA["FastAPI — /chat, /chat/stream"]
        RL["Auth + Rate Limit"]
    end

    subgraph AgentLayer["LangChain Agent — create_agent"]
        MW["Middleware Pipeline<br/>PII · Guardrails · HITL · Audit"]
        LLM["Model via init_chat_model<br/>gpt-5.5 / claude-sonnet-5"]
        TR["Tool Runtime"]
    end

    subgraph Tools["Tools & Data"]
        VS["Vector Store<br/>tenant-scoped namespaces"]
        SQL["Read-only SQL<br/>sqlglot guard"]
        MCP["MCP Servers<br/>via MCPAdapter"]
    end

    subgraph State["Persistence"]
        CP["Checkpointer<br/>Postgres / InMemory"]
        ST["Store<br/>user prefs & memory"]
    end

    subgraph Obs["LangSmith"]
        TRC["Traces & Runs"]
        DSH["Dashboards & Alerts"]
        EVAL["Datasets & Evaluations"]
    end

    UI --> FA --> RL --> MW --> LLM
    LLM --> TR
    TR --> VS
    TR --> SQL
    TR --> MCP
    MW --> CP
    MW --> ST
    LLM --> TRC
    TR --> TRC
    TRC --> DSH
    TRC --> EVAL
    EVAL -. "quality gate" .-> FA
```

**Reading it:** the only path from user input to a side-effecting tool passes through the
middleware chain. That is the security invariant — if middleware can be bypassed, tenant
isolation is broken.

---

## 2. Request lifecycle

```mermaid
sequenceDiagram
    autonumber
    participant U as User
    participant A as API (/chat)
    participant M as Middleware Chain
    participant G as Agent Graph
    participant T as Tool
    participant L as LLM
    participant S as LangSmith

    U->>A: POST /chat (tenant_id, message)
    A->>M: build Context(tenant, role, perms)
    M->>M: authz + rate limit + PII redact
    M->>G: invoke(messages, context=ctx)
    G->>L: model call (tools filtered by role)
    L-->>G: tool_calls
    G->>T: execute tool (tenant-scoped)
    T-->>G: result
    G->>L: final synthesis
    L-->>G: answer
    G-->>M: state
    M->>M: output filter + PII scan
    M-->>A: response
    A-->>U: answer + citations
    par tracing
        G->>S: run tree (metadata: tenant, user, model)
        M->>S: feedback / metrics
    end
```

---

## 3. Middleware ordering (order matters)

```mermaid
flowchart LR
    IN["request<br/>messages"] --> A1["1 · Tenant isolation<br/>wrap_model_call"]
    A1 --> A2["2 · AuthZ / tool filter<br/>wrap_model_call"]
    A2 --> A3["3 · PII redact (input)<br/>PIIMiddleware"]
    A3 --> A4["4 · Prompt-injection<br/>guardrail"]
    A4 --> A5["5 · Model call limit<br/>ModelCallLimitMiddleware"]
    A5 --> MODEL["LLM"]
    MODEL --> B1["6 · Human-in-the-loop<br/>HumanInTheLoopMiddleware"]
    B1 --> B2["7 · Tool retry / errors"]
    B2 --> B3["8 · PII redact (output)"]
    B3 --> B4["9 · Audit log"]
    B4 --> OUT["response"]
```

**Rules of thumb**

| Rule | Why |
|---|---|
| Isolation **first**, logging **last** | Never let untrusted content reach a tool before tenant checks |
| Redact input **before** the model | Prevents PII landing in provider logs |
| Redact output **after** tools | Tool results are the most likely PII source |
| Call limits **just before** the model | They must count every model call |
| HITL **after** tool selection | You need the concrete tool + args to approve |

---

## 4. LangGraph state machine for the agent loop

```mermaid
stateDiagram-v2
    [*] --> Model
    Model --> Tools: tool_calls present
    Model --> [*]: final answer
    Tools --> Model: tool results appended
    Tools --> Interrupt: approval required
    Interrupt --> Tools: approved
    Interrupt --> [*]: rejected
    Model --> Fallback: provider error
    Fallback --> Model
```

---

## 5. Multi-agent topology (supervisor)

```mermaid
flowchart TB
    SUP["Supervisor<br/>create_supervisor(...).compile()"]
    SUP -->|transfer_to_researcher| R["Researcher agent"]
    SUP -->|transfer_to_coder| C["Coder agent"]
    SUP -->|transfer_to_reviewer| V["Reviewer agent"]
    R --> RES["handoff back to supervisor"]
    C --> RES
    V --> RES
    RES --> SUP
```

> Handoff tools are auto-generated as `transfer_to_<agent_name>`. Supply your own with
> `create_handoff_tool(agent_name=..., name=...)` if you need custom names/descriptions.

---

## 6. Evaluation & CI quality gate

```mermaid
flowchart LR
    DEV["git push / PR"] --> CI["GitHub Actions"]
    CI --> UNIT["unit tests"]
    CI --> EVAL["langsmith.evaluate()<br/>on regression dataset"]
    EVAL --> GATE{"score >= 0.95?"}
    GATE -->|no| FAIL["block merge + comment"]
    GATE -->|yes| DEPLOY["Control Plane API deploy"]
    DEPLOY --> CANARY["canary 10%"]
    CANARY --> MON["LangSmith monitors"]
    MON -->|"error/cost spike"| ROLL["auto rollback"]
    MON -->|healthy| FULL["100% rollout"]
```

---

## 7. Observability data flow

```mermaid
flowchart TB
    subgraph App
        AG["Agent runs"]
        API["API spans"]
        TOOLS["Tool spans"]
    end
    subgraph LangSmith
        RUNS["Runs (traces)"]
        FB["Feedback"]
        EXP["Experiments"]
    end
    subgraph Consumers
        DASH["Dashboards"]
        ALERT["Alerting → Slack / PagerDuty"]
        REPORT["Compliance reports"]
    end
    AG --> RUNS
    API --> RUNS
    TOOLS --> RUNS
    RUNS --> FB
    RUNS --> EXP
    RUNS --> DASH --> ALERT
    FB --> DASH
    EXP --> REPORT
```

**Minimum metadata on every run** (so dashboards and compliance reports can slice it):

```python
config = {
    "run_name": "chat.turn",
    "tags": [f"tenant:{tenant_id}", f"env:{env}", f"model:{model_id}"],
    "metadata": {
        "tenant_id": tenant_id,
        "user_id": user_id,
        "session_id": session_id,
        "environment": env,
        "model": model_id,
        "prompt_version": prompt_version,
    },
}
result = agent.invoke({"messages": messages}, context=ctx, config=config)
```
