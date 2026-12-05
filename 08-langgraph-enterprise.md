# LangGraph Enterprise Documentation

Comprehensive documentation for LangGraph covering stateful agents, persistence, streaming, multi-agent patterns, and production deployment.

---

## 1. StateGraph and Graph Construction

### Basic StateGraph
```python
from langgraph.graph import StateGraph, START, END
from langgraph.graph.message import add_messages
from typing import Annotated, TypedDict
from langchain_core.messages import BaseMessage

class State(TypedDict):
    messages: Annotated[list[BaseMessage], add_messages]
    user_id: str
    session_id: str

def chatbot(state: State):
    response = model.invoke(state["messages"])
    return {"messages": [response]}

graph = StateGraph(State)
graph.add_node("chatbot", chatbot)
graph.add_edge(START, "chatbot")
graph.add_edge("chatbot", END)

app = graph.compile()
```

### Advanced State with Multiple Fields
```python
from typing import Annotated, TypedDict, List, Optional
from langgraph.graph.message import add_messages
from langchain_core.messages import BaseMessage
from langgraph.checkpoint.memory import InMemorySaver

class AgentState(TypedDict):
    messages: Annotated[list[BaseMessage], add_messages]
    user_id: str
    session_id: str
    context: dict
    tools_called: List[str]
    iterations: int
    metadata: dict

def should_continue(state: AgentState):
    if state["iterations"] > 5:
        return "end"
    return "continue"

graph = StateGraph(AgentState)
graph.add_node("agent", agent_node)
graph.add_node("tools", tool_node)
graph.add_conditional_edges(
    "agent",
    should_continue,
    {"continue": "tools", "end": END}
)
graph.add_edge("tools", "agent")
graph.add_edge(START, "agent")

checkpointer = InMemorySaver()
app = graph.compile(checkpointer=checkpointer)
```

---

## 2. Nodes, Edges, Conditional Edges

### Node Types
```python
# Simple function node
def process_node(state: State) -> dict:
    result = do_work(state)
    return {"output": result}

# Async node
async def async_node(state: State) -> dict:
    result = await async_work(state)
    return {"output": result}

# Generator node for streaming
def stream_node(state: State):
    for chunk in generate_chunks(state):
        yield {"chunk": chunk}

# Class-based node
class ProcessingNode:
    def __init__(self, config: dict):
        self.config = config
    
    def __call__(self, state: State) -> dict:
        return self.process(state)
    
    def process(self, state: State) -> dict:
        return {"result": "processed"}
```

### Edge Types
```python
from langgraph.graph import StateGraph, START, END

graph = StateGraph(State)

# Direct edge
graph.add_edge("node_a", "node_b")

# Conditional edge with router function
def router(state: State) -> str:
    if state.get("needs_human"):
        return "human"
    return "auto"

graph.add_conditional_edges(
    "decision_node",
    router,
    {"human": "human_review", "auto": "auto_process"}
)

# Multiple conditional edges
graph.add_conditional_edges(
    "classifier",
    lambda s: s["category"],
    {
        "support": "support_agent",
        "sales": "sales_agent",
        "technical": "tech_agent",
        "default": "general_agent"
    }
)
```

---

## 3. Checkpointers (MemorySaver, PostgresSaver)

### In-Memory (Development)
```python
from langgraph.checkpoint.memory import InMemorySaver

checkpointer = InMemorySaver()
app = graph.compile(checkpointer=checkpointer)

# Usage
config = {"configurable": {"thread_id": "session-123"}}
result = app.invoke({"messages": [HumanMessage("Hello")]}, config=config)
```

### PostgreSQL (Production)
```python
from langgraph.checkpoint.postgres import PostgresSaver
from psycopg_pool import ConnectionPool

# Connection pool
pool = ConnectionPool(
    conninfo="postgresql://user:pass@localhost:5432/langgraph",
    max_size=20,
    kwargs={"autocommit": True}
)

checkpointer = PostgresSaver(pool)
checkpointer.setup()  # Create tables

app = graph.compile(checkpointer=checkpointer)

# With thread_id for persistence
config = {"configurable": {"thread_id": "user-session-456"}}
result = app.invoke({"messages": [HumanMessage("Hello")]}, config=config)
```

### Custom Checkpointer
```python
from langgraph.checkpoint.base import BaseCheckpointSaver, Checkpoint, CheckpointMetadata
from typing import Optional, Iterator, Tuple
import json

class RedisCheckpointer(BaseCheckpointSaver):
    def __init__(self, redis_client, ttl: int = 86400):
        self.redis = redis_client
        self.ttl = ttl
    
    def put(self, config: dict, checkpoint: Checkpoint, metadata: CheckpointMetadata):
        key = f"checkpoint:{config['configurable']['thread_id']}"
        self.redis.setex(key, self.ttl, json.dumps({
            "checkpoint": checkpoint,
            "metadata": metadata
        }))
    
    def get(self, config: dict) -> Optional[Checkpoint]:
        key = f"checkpoint:{config['configurable']['thread_id']}"
        data = self.redis.get(key)
        if data:
            return json.loads(data)["checkpoint"]
        return None
    
    def list(self, config: dict) -> Iterator[Tuple[Checkpoint, CheckpointMetadata]]:
        # Implementation for listing checkpoints
        pass
```

---

## 4. Human-in-the-Loop (Interrupt, Command)

### Basic Interrupt Pattern
```python
from langgraph.graph import StateGraph, START, END
from langgraph.checkpoint.memory import InMemorySaver
from langgraph.types import interrupt, Command
from typing import TypedDict, Annotated
from langchain_core.messages import BaseMessage, HumanMessage
from langgraph.graph.message import add_messages

class HITLState(TypedDict):
    messages: Annotated[list[BaseMessage], add_messages]
    requires_approval: bool

def agent_node(state: HITLState):
    # Agent logic
    if needs_approval(state):
        # Pause execution and wait for human input
        human_input = interrupt("human_approval_required")
        return {"messages": [HumanMessage(content=human_input)], "requires_approval": False}
    return {"messages": [model.invoke(state["messages"])]}

graph = StateGraph(HITLState)
graph.add_node("agent", agent_node)
graph.add_edge(START, "agent")
graph.add_edge("agent", END)

checkpointer = InMemorySaver()
app = graph.compile(checkpointer=checkpointer)

# Execute - will pause at interrupt
config = {"configurable": {"thread_id": "hitl-session-1"}}
result = app.invoke({"messages": [HumanMessage("Send email to boss")]}, config=config)

# Resume with human input
result = app.invoke(Command(resume={"action": "approve"}), config=config)
```

### Multiple Interrupt Points
```python
def complex_workflow(state: State):
    # Step 1: Research
    research = do_research(state["topic"])
    
    # Step 2: Human review of research
    approval = interrupt({
        "type": "research_review",
        "research": research,
        "options": ["approve", "revise", "reject"]
    })
    
    if approval["action"] == "reject":
        return {"status": "rejected"}
    elif approval["action"] == "revise":
        research = do_research(state["topic"], feedback=approval["feedback"])
    
    # Step 3: Draft
    draft = write_draft(research)
    
    # Step 4: Human approval of draft
    approval = interrupt({
        "type": "draft_approval",
        "draft": draft
    })
    
    if not approval["approved"]:
        return {"status": "rejected"}
    
    # Step 5: Finalize
    final = finalize(draft)
    return {"final": final, "status": "completed"}
```

---

## 5. Streaming (stream_mode)

### Stream Modes
```python
from langgraph.graph import StateGraph
from langgraph.checkpoint.memory import InMemorySaver

app = graph.compile(checkpointer=InMemorySaver())

config = {"configurable": {"thread_id": "stream-session"}}

# 1. values - Stream full state after each node
for chunk in app.stream({"messages": [HumanMessage("Hello")]}, config, stream_mode="values"):
    print("State:", chunk)

# 2. updates - Stream only node outputs
for chunk in app.stream({"messages": [HumanMessage("Hello")]}, config, stream_mode="updates"):
    print("Update:", chunk)

# 3. messages - Stream LLM tokens
for chunk in app.stream({"messages": [HumanMessage("Hello")]}, config, stream_mode="messages"):
    print("Token:", chunk)

# 4. debug - Stream all internal events
for chunk in app.stream({"messages": [HumanMessage("Hello")]}, config, stream_mode="debug"):
    print("Debug:", chunk)
```

### Async Streaming
```python
import asyncio

async def stream_response():
    async for chunk in app.astream(
        {"messages": [HumanMessage("Tell me a story")]},
        config,
        stream_mode="messages"
    ):
        if chunk[0].type == "AIMessageChunk":
            print(chunk[0].content, end="", flush=True)

asyncio.run(stream_response())
```

### Custom Streaming with Writer
```python
from langgraph.graph import StateGraph
from langchain_core.runnables import RunnableConfig

def streaming_node(state: State, config: RunnableConfig):
    writer = config.get("writer")
    if writer:
        for token in generate_tokens(state):
            writer({"custom_token": token})
    return {"result": "done"}
```

---

## 6. Multi-Agent Patterns

### Supervisor Pattern
```python
from langgraph.graph import StateGraph, START, END
from langgraph.types import Command
from typing import Literal

class MultiAgentState(TypedDict):
    messages: Annotated[list[BaseMessage], add_messages]
    next_agent: str

def supervisor(state: MultiAgentState) -> Command[Literal["researcher", "coder", "reviewer", "end"]]:
    last_msg = state["messages"][-1]
    decision = classify_task(last_msg.content)
    return Command(
        goto=decision,
        update={"next_agent": decision}
    )

def researcher(state: MultiAgentState):
    result = research_agent.invoke(state)
    return {"messages": [result], "next_agent": "supervisor"}

def coder(state: MultiAgentState):
    result = coder_agent.invoke(state)
    return {"messages": [result], "next_agent": "supervisor"}

def reviewer(state: MultiAgentState):
    result = reviewer_agent.invoke(state)
    return {"messages": [result], "next_agent": "supervisor"}

graph = StateGraph(MultiAgentState)
graph.add_node("supervisor", supervisor)
graph.add_node("researcher", researcher)
graph.add_node("coder", coder)
graph.add_node("reviewer", reviewer)

graph.add_edge(START, "supervisor")
graph.add_edge("researcher", "supervisor")
graph.add_edge("coder", "supervisor")
graph.add_edge("reviewer", "supervisor")
```

### Swarm Pattern
```python
from langgraph.graph import StateGraph
from typing import List

class SwarmState(TypedDict):
    messages: Annotated[list[BaseMessage], add_messages]
    agents: List[str]
    current_agent: str
    results: dict

def swarm_coordinator(state: SwarmState) -> Command:
    # Round-robin or dynamic assignment
    next_agent = state["agents"][0]
    remaining = state["agents"][1:]
    return Command(
        goto=next_agent,
        update={"current_agent": next_agent, "agents": remaining}
    )

def agent_a(state: SwarmState):
    result = agent_a_executor.invoke(state)
    return {"results": {**state["results"], "agent_a": result}}

def agent_b(state: SwarmState):
    result = agent_b_executor.invoke(state)
    return {"results": {**state["results"], "agent_b": result}}
```

---

## 7. Persistence and State Management

### State Persistence Patterns
```python
# Long-running conversations
config = {"configurable": {"thread_id": "user-123"}}
result = app.invoke({"messages": [HumanMessage("Hi")]}, config=config)

# Later - continues from checkpoint
result = app.invoke({"messages": [HumanMessage("What did I say?")]}, config=config)

# Time travel - get state at specific point
history = list(app.get_state_history(config))
state_at_step = history[2].values  # Get state after 2nd step

# Resume from specific checkpoint
app.invoke(None, config={"configurable": {"thread_id": "user-123", "checkpoint_id": history[2].config["configurable"]["checkpoint_id"]}})
```

### Custom State Reducers
```python
from typing import Annotated
from langgraph.graph.message import add_messages
from operator import add

class CustomState(TypedDict):
    messages: Annotated[list[BaseMessage], add_messages]
    # Custom reducer for counters
    tool_calls_count: Annotated[int, add]
    # Custom reducer for merging dicts
    context: Annotated[dict, lambda x, y: {**x, **y}]
    # Custom reducer for list union
    unique_tools: Annotated[list[str], lambda x, y: list(set(x) | set(y))]
```

---

## 8. Time Travel and Replay

### Replay from Checkpoint
```python
# Get all checkpoints
history = list(app.get_state_history(config))

# Replay from specific checkpoint
for state in history:
    print(f"Step: {state.metadata['step']}, Messages: {len(state.values['messages'])}")

# Resume from checkpoint
checkpoint_config = {
    "configurable": {
        "thread_id": "user-123",
        "checkpoint_id": history[5].config["configurable"]["checkpoint_id"]
    }
}
result = app.invoke(None, config=checkpoint_config)
```

### Debugging with Replay
```python
# Replay with modified input
original_state = history[3].values
modified_state = {**original_state, "messages": original_state["messages"] + [HumanMessage("Actually, let me rephrase...")]}

# Create new thread from replayed state
new_config = {"configurable": {"thread_id": "replay-session"}}
app.update_state(new_config, modified_state)
result = app.invoke(None, config=new_config)
```

---

## 9. Subgraphs and Modular Composition

### Subgraph Definition
```python
# Subgraph for research phase
research_graph = StateGraph(ResearchState)
research_graph.add_node("search", search_node)
research_graph.add_node("summarize", summarize_node)
research_graph.add_edge(START, "search")
research_graph.add_edge("search", "summarize")
research_graph.add_edge("summarize", END)

research_subgraph = research_graph.compile()

# Main graph with subgraph
main_graph = StateGraph(MainState)
main_graph.add_node("research", research_subgraph)
main_graph.add_node("write", write_node)
main_graph.add_node("review", review_node)

main_graph.add_edge(START, "research")
main_graph.add_edge("research", "write")
main_graph.add_edge("write", "review")
main_graph.add_edge("review", END)

app = main_graph.compile()
```

### Dynamic Subgraph Invocation
```python
from langgraph.types import Send

def route_to_subgraph(state: State) -> List[Send]:
    tasks = state["tasks"]
    return [
        Send("subgraph", {"task": task, "shared_context": state["context"]})
        for task in tasks
    ]

main_graph = StateGraph(State)
main_graph.add_node("subgraph", subgraph)
main_graph.add_conditional_edges(START, route_to_subgraph, ["subgraph"])
main_graph.add_edge("subgraph", "aggregate")
```

---

## 10. Production Deployment Patterns

### LangGraph Server Deployment
```python
# langgraph.json
{
  "dependencies": ["."],
  "graphs": {
    "agent": "./agent.py:graph",
    "chatbot": "./chatbot.py:app"
  },
  "env": ".env.production",
  "python_version": "3.11"
}
```

### Docker Deployment
```dockerfile
FROM python:3.11-slim

WORKDIR /app
COPY requirements.txt .
RUN pip install -r requirements.txt

COPY . .
CMD ["langgraph", "up", "--host", "0.0.0.0", "--port", "8000"]
```

### Kubernetes Deployment
```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: langgraph-agent
spec:
  replicas: 3
  selector:
    matchLabels:
      app: langgraph-agent
  template:
    metadata:
      labels:
        app: langgraph-agent
    spec:
      containers:
      - name: agent
        image: your-registry/langgraph-agent:latest
        ports:
        - containerPort: 8000
        envFrom:
        - secretRef:
            name: langgraph-secrets
        resources:
          requests:
            memory: "512Mi"
            cpu: "250m"
          limits:
            memory: "1Gi"
            cpu: "1000m"
---
apiVersion: v1
kind: Service
metadata:
  name: langgraph-agent
spec:
  selector:
    app: langgraph-agent
  ports:
  - port: 80
    targetPort: 8000
  type: ClusterIP
```

### Health Checks
```python
from fastapi import FastAPI
from langgraph.graph import StateGraph

app = FastAPI()

@app.get("/health")
async def health():
    return {"status": "healthy", "version": "1.0.0"}

@app.get("/ready")
async def ready():
    # Check dependencies (DB, Redis, etc.)
    return {"status": "ready"}

# Run with: uvicorn main:app --host 0.0.0.0 --port 8000
```

### Monitoring Integration
```python
from langsmith import traceable
from opentelemetry import trace

tracer = trace.get_tracer(__name__)

@traceable(name="production_agent")
def production_agent(state: State):
    with tracer.start_as_current_span("agent_execution") as span:
        span.set_attribute("user_id", state.get("user_id"))
        span.set_attribute("thread_id", state.get("thread_id"))
        return agent_node(state)
```

### Production Checklist
- [ ] PostgreSQL checkpointer configured
- [ ] Connection pooling enabled
- [ ] Health endpoints implemented
- [ ] Logging structured (JSON)
- [ ] Metrics exported (Prometheus)
- [ ] Tracing enabled (LangSmith + OpenTelemetry)
- [ ] Rate limiting configured
- [ ] Secrets from secret manager
- [ ] TLS termination at ingress
- [ ] Horizontal pod autoscaling
- [ ] Backup/restore tested
- [ ] Chaos engineering validated

## Official documentation refresh (verified 2026)

| Topic | Official page (full URL) | What changed / what it authorises |
|---|---|---|
| Persistence | https://docs.langchain.com/oss/python/langgraph/persistence | Checkpointers hold thread-scoped graph state and stores hold cross-thread application data; both are passed at `graph.compile(checkpointer=..., store=...)`. |
| Interrupts | https://docs.langchain.com/oss/python/langgraph/interrupts | `interrupt()` pauses a node and `Command(resume=...)` continues it; with `version="v2"` the result exposes `.interrupts` and `.value`. |
| Streaming | https://docs.langchain.com/oss/python/langgraph/streaming | `graph.stream(..., stream_mode=[...], version="v2")` yields a uniform `StreamPart` dictionary with `type`, `ns` and `data` keys, and requires LangGraph 1.1 or later. |
| Agent Server | https://docs.langchain.com/langsmith/agent-server | The runtime provisions persistence and a task queue, and prefers an exported compiled graph over a factory function that runs on every invocation. |
| Threads | https://docs.langchain.com/langsmith/use-threads | Threads are the persistent conversation container; assistants supply the configuration, threads hold state, and runs combine both. |
| Cloud environment variables | https://docs.langchain.com/langsmith/env-var-cloud | Background job and pool settings are documented, including `BG_JOB_MAX_RETRIES`, `BG_JOB_TIMEOUT_SECS` and `LANGGRAPH_POSTGRES_POOL_MAX_SIZE`. |

### Corrections and current facts

- The persistence section presents the checkpointer as the only persistence mechanism. The current documentation distinguishes checkpointers for thread-scoped state from stores for cross-thread data, and most applications use both.
- `graph.invoke(...)` without `version="v2"` surfaces interrupts under `result["__interrupt__"]`. With `version="v2"` the same call returns a `GraphOutput` whose `interrupts` field holds the payloads and whose `value` field holds the graph state.
- `Command(resume=...)` is the only `Command` pattern intended as input to `invoke()`, `stream()` and `stream_events()`. Passing `Command(update=...)` as input is not a supported way to continue a multi-turn conversation.
- A node restarts from the beginning of the node where `interrupt()` was called when the run resumes, so any side effects before the interrupt happen again. This is not stated in this file and is a common source of duplicated actions.
- `interrupt()` accepts a `response_schema`, which lets clients render typed input forms. Typed response schemas require `langgraph>=1.2.12`.
- The production checklist in this file assumes a self-managed deployment with PostgreSQL and connection pooling. When the graph runs on Agent Server, persistence is handled by the server and the checkpointer does not need to be configured by the application. For `PostgresSaver`, the `thread_id` column has a limited length, so identifiers should stay under 255 characters, and `InMemorySaver` and `MemorySaver` keep checkpoints in RAM and lose them on restart.
- Graph streaming has two output shapes. The default returns raw data for a single mode and tuples for multiple modes, while `version="v2"` always returns the same `StreamPart` structure.

### What to change in your code

- Add a store alongside the checkpointer where the application needs cross-thread memory, and compile with both arguments.
- Use `Command(resume=...)` for every resume, and pass `version="v2"` when reading `.interrupts` and `.value` from the result.
- Make the code before `interrupt()` idempotent, because the node re-runs from its start on resume.
- Shorten `thread_id` values for `PostgresSaver`, and replace `InMemorySaver` with a durable checkpointer outside local development.

```python
from langgraph.checkpoint.memory import InMemorySaver
from langgraph.store.memory import InMemoryStore
from langgraph.types import Command, interrupt

def approval_node(state):
    approved = interrupt("Do you approve this action?")
    return {"approved": approved}

graph = builder.compile(checkpointer=InMemorySaver(), store=InMemoryStore())
config = {"configurable": {"thread_id": "thread-1"}}
result = graph.invoke(Command(resume=True), config=config, version="v2")
```