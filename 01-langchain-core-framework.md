# LangChain Core Framework Documentation

Comprehensive documentation for the LangChain core framework, covering all essential concepts for building LLM applications.

---

## 1. Core Concepts: Chains, Agents, Tools, Memory, Retrievers

### Chains
Chains combine multiple components (prompts, LLMs, output parsers) into a single runnable sequence using **LangChain Expression Language (LCEL)**.

```python
from langchain_core.output_parsers import StrOutputParser
from langchain_core.prompts import ChatPromptTemplate
from langchain_openai import ChatOpenAI

prompt = ChatPromptTemplate.from_messages([
    ("system", "You are a helpful assistant that translates {input_language} to {output_language}."),
    ("human", "{text}"),
])

model = ChatOpenAI(model="gpt-4o")
chain = prompt | model | StrOutputParser()

result = chain.invoke({
    "input_language": "English",
    "output_language": "Spanish",
    "text": "Hello, how are you?"
})
# Output: "Hola, ¿cómo estás?"
```

### Agents
Agents use LLMs to reason about which tools to call and in what order. LangChain provides prebuilt agent constructors.

#### ReAct Agent (Python)
```python
import os
from langchain.chat_models import init_chat_model
from langchain.agents import create_agent

os.environ["OPENAI_API_KEY"] = "your-openai-api-key"
model = init_chat_model("gpt-4o-mini", model_provider="openai", temperature=0)
agent = create_agent(model, tools=[tool])

# Stream events
stream = agent.stream_events(
    {"messages": [("user", "Search in google drive, who is 'Yann LeCun' ?")]},
    version="v3",
)
for snapshot in stream.values:
    snapshot["messages"][-1].pretty_print()
```

### Tools
Tools are functions that agents can call. They can be created using the `@tool` decorator.

```python
from langchain.tools import tool

@tool
def query_infrastructure(resource_type: str, region: str) -> dict:
    """Query OCI infrastructure status and health metrics."""
    return {
        "status": "healthy",
        "active_instances": 12,
        "cpu_utilization": "45%",
        "alerts": []
    }

@tool
def get_weather(city: str):
    """Get weather information for a city."""
    return f"It's 75 degrees and sunny in {city}."
```

### Memory
LangChain supports both **short-term** (conversation history) and **long-term** (persistent storage) memory.

#### Long-term Memory with InMemoryStore (Python)
```python
from dataclasses import dataclass
from langchain.agents import create_agent
from langchain.tools import ToolRuntime, tool
from langgraph.store.memory import InMemoryStore

@dataclass
class Context:
    user_id: str

store = InMemoryStore()
store.put(("users",), "user_123", {"name": "John Smith", "language": "English"})

@tool
def get_user_info(runtime: ToolRuntime[Context]) -> str:
    """Look up user info."""
    user_id = runtime.context.user_id
    user_info = runtime.store.get(("users",), user_id)
    return str(user_info.value) if user_info else "Unknown user"

agent = create_agent(
    model="fireworks:accounts/fireworks/models/qwen3p5-397b-a17b",
    tools=[get_user_info],
    store=store,
    context_schema=Context,
)

agent.invoke(
    {"messages": [{"role": "user", "content": "look up user information"}]},
    context=Context(user_id="user_123"),
)
```

### Retrievers
Retrievers fetch relevant documents from vector stores for RAG applications.

```python
from langchain_core.vectorstores import InMemoryVectorStore
from langchain_openai import OpenAIEmbeddings
# Legacy (still supported): these live in `langchain_classic` in v1.x
# from langchain_classic.chains import create_retrieval_chain
# from langchain_classic.chains.combine_documents import create_stuff_documents_chain
#
# Recommended in v1: compose the same pipeline with LCEL (no extra package).
from langchain_core.output_parsers import StrOutputParser
from langchain_core.runnables import RunnablePassthrough

vector_store = InMemoryVectorStore(embedding=OpenAIEmbeddings())
retriever = vector_store.as_retriever()  # snake_case in Python (JS: asRetriever)

prompt = ChatPromptTemplate.from_template(
    """Answer based only on the provided context:
<context>{context}</context>
Question: {input}"""
)

document_chain = create_stuff_documents_chain(llm, prompt)
retrieval_chain = create_retrieval_chain(retriever, document_chain)
```

---

## 2. LLM Integrations (OpenAI, Anthropic, etc.)

### Installation
```bash
# Python
pip install -U langchain-openai langchain-anthropic langchain-google-genai
```

### Model Initialization

#### OpenAI
```python
# Using init_chat_model (recommended)
from langchain.chat_models import init_chat_model
import os

os.environ["OPENAI_API_KEY"] = "sk-..."
model = init_chat_model("gpt-4o")

# Direct class
from langchain_openai import ChatOpenAI
model = ChatOpenAI(model="gpt-4o")
```

#### Anthropic
```python
from langchain.chat_models import init_chat_model
import os

os.environ["ANTHROPIC_API_KEY"] = "sk-..."
model = init_chat_model("claude-3-5-sonnet-20241022")

# Direct class
from langchain_anthropic import ChatAnthropic
model = ChatAnthropic(model="claude-3-5-sonnet-20241022")
```

#### Azure OpenAI
```python
from langchain_openai import AzureChatOpenAI
import os

os.environ["AZURE_OPENAI_API_KEY"] = "..."
os.environ["AZURE_OPENAI_ENDPOINT"] = "..."
os.environ["OPENAI_API_VERSION"] = "2024-02-15-preview"

model = AzureChatOpenAI(
    model="gpt-4o",
    azure_deployment=os.environ["AZURE_OPENAI_DEPLOYMENT_NAME"]
)
```

#### Google Gemini
```python
from langchain_google_genai import ChatGoogleGenerativeAI
import os

os.environ["GOOGLE_API_KEY"] = "..."
model = ChatGoogleGenerativeAI(model="gemini-1.5-pro")
```

---

## 3. Vector Stores and Embeddings

### Embeddings
```python
from langchain_openai import OpenAIEmbeddings
embeddings = OpenAIEmbeddings(model="text-embedding-3-large")
```

### Vector Store Initialization

#### InMemoryVectorStore
```python
from langchain_core.vectorstores import InMemoryVectorStore

vector_store = InMemoryVectorStore(embedding=embeddings)
```

#### PGVector (PostgreSQL)
```python
from langchain_postgres import PGVector

vector_store = PGVector(
    embeddings=embeddings,
    collection_name="my_docs",
    connection="postgresql+psycopg://user:pass@host:5432/db"
)
```

#### MongoDB Atlas
```python
from langchain_mongodb import MongoDBAtlasVectorSearch

vector_store = MongoDBAtlasVectorSearch(
    embedding=embeddings,
    collection=MONGODB_COLLECTION,
    index_name=ATLAS_VECTOR_SEARCH_INDEX_NAME,
    relevance_score_fn="cosine",
)
```

#### AstraDB (Server-side Embedding)
```python
from astrapy.info import VectorServiceOptions
from langchain_astradb import AstraDBVectorStore

vector_store = AstraDBVectorStore(
    collection_name="my_vectorize_store",
    api_endpoint=ASTRA_DB_API_ENDPOINT,
    token=ASTRA_DB_APPLICATION_TOKEN,
    collection_vector_service_options=VectorServiceOptions(
        provider="nvidia",
        model_name="NV-Embed-QA",
    ),
)
```

### Adding Documents & Searching
```python
# Add documents
ids = await vector_store.aadd_documents(documents)

# Similarity search
results = await vector_store.asimilarity_search("query", k=5)

# With scores
results = await vector_store.asimilarity_search_with_score("query", k=5)

# As retriever
retriever = vector_store.as_retriever(search_kwargs={"k": 5})
```

---

## 4. Document Loaders and Text Splitters

### Document Loaders
```python
from langchain_community.document_loaders import (
    TextLoader, PDFLoader, WebBaseLoader, 
    DirectoryLoader, UnstructuredFileLoader
)

# Text file
loader = TextLoader("document.txt")
docs = loader.load()

# PDF
loader = PDFLoader("document.pdf")
docs = loader.load()

# Web page
loader = WebBaseLoader("https://example.com")
docs = loader.load()

# Directory
loader = DirectoryLoader("docs/", glob="**/*.txt")
docs = loader.load()
```

### Text Splitters

#### RecursiveCharacterTextSplitter (Most Common)
```python
from langchain_text_splitters import RecursiveCharacterTextSplitter

text_splitter = RecursiveCharacterTextSplitter(
    chunk_size=1000,
    chunk_overlap=200,
    add_start_index=True,  # Adds start_index metadata
    length_function=len,
)

# Split documents
all_splits = text_splitter.split_documents(docs)
print(f"Split into {len(all_splits)} chunks")

# Create documents from text
texts = text_splitter.create_documents([long_text])
```

#### Other Splitters
```python
from langchain_text_splitters import (
    CharacterTextSplitter,
    TokenTextSplitter,
    MarkdownHeaderTextSplitter,
    HTMLHeaderTextSplitter,
)
```

---

## 5. Prompt Templates and Output Parsers

### Prompt Templates

#### String Prompt Template
```python
from langchain_core.prompts import PromptTemplate

prompt = PromptTemplate.from_template("Tell me a joke about {topic}")
formatted = prompt.invoke({"topic": "cats"})
# "Tell me a joke about cats"
```

#### Chat Prompt Template
```python
from langchain_core.prompts import ChatPromptTemplate

prompt = ChatPromptTemplate.from_messages([
    ("system", "You are a helpful assistant"),
    ("user", "Tell me a joke about {topic}"),
])

formatted = prompt.invoke({"topic": "cats"})
# [
#   SystemMessage(content="You are a helpful assistant"),
#   HumanMessage(content="Tell me a joke about cats")
# ]
```

### Output Parsers

#### String Output Parser
```python
from langchain_core.output_parsers import StrOutputParser

chain = prompt | model | StrOutputParser()
result = chain.invoke({"topic": "cats"})  # Returns string
```

#### Pydantic Output Parser (Structured Output)
```python
from langchain_core.output_parsers import PydanticOutputParser
from pydantic import BaseModel, Field

class CompanyInfo(BaseModel):
    name: str = Field(description="The name of the company")
    headline: str = Field(description="The description of the company")
    employees: list[str] = Field(description="5-8 fake employee names with positions")

parser = PydanticOutputParser(pydantic_object=CompanyInfo)

prompt = PromptTemplate.from_template(
    "Generate a fake company that {business}\n{format_instructions}"
)

chain = prompt | model | parser
result = chain.invoke({"business": "sells cookies"})
# CompanyInfo(name="...", headline="...", employees=[...])
```

---

## 6. Callbacks and Streaming

### Streaming with Callbacks

#### Python - StreamingStdOutCallbackHandler
```python
from langchain_core.callbacks import StreamingStdOutCallbackHandler
from langchain_huggingface import HuggingFaceEndpoint

llm = HuggingFaceEndpoint(
    endpoint_url="your_endpoint",
    max_new_tokens=512,
    streaming=True,
)
llm("What did foo say about bar?", callbacks=[StreamingStdOutCallbackHandler()])
```

#### Python - Custom Streaming Context
```python
from langchain_decorators import StreamingContext, llm_prompt

@llm_prompt(capture_stream=True)
async def write_me_short_post(topic: str, platform: str = "twitter", audience: str = "developers"):
    """Write me a short header for my post about {topic} for {platform} platform. (Max 15 words)"""
    pass

tokens = []
def capture_stream_func(new_token: str):
    tokens.append(new_token)

with StreamingContext(stream_to_stdout=True, callback=capture_stream_func):
    result = await write_me_short_post(topic="AI")
```

### Async Operations
```python
import asyncio

# Concurrent requests
async def analyze_codebase(files: list[str]) -> list:
    tasks = [llm.ainvoke(f"Find vulnerabilities in:\n{code}") for code in files]
    return await asyncio.gather(*tasks)

# Streaming for real-time UI
async def stream_response():
    stream = await llm.astream_events("Explain async/await in Python", version="v3")
    async for token in stream.text:
        print(token, end="", flush=True)

asyncio.run(stream_response())
```

---

## 7. LangChain Expression Language (LCEL)

LCEL is a declarative syntax for composing chains using the `|` (pipe) operator.

### Basic Chain
```python
from langchain_core.output_parsers import StrOutputParser
from langchain_core.prompts import ChatPromptTemplate

prompt = ChatPromptTemplate.from_messages([
    ("system", "You are a helpful assistant that translates {input_language} to {output_language}."),
    ("human", "{text}"),
])

chain = prompt | model | StrOutputParser()

result = chain.invoke({
    "input_language": "English",
    "output_language": "Spanish",
    "text": "Hello, how are you?"
})
```

### Runnable Parallel (Fan-out)
```python
from langchain_core.runnables import RunnableParallel

chain = RunnableParallel(
    summary=prompt | model | StrOutputParser(),
    keywords=prompt_keywords | model | StrOutputParser(),
    sentiment=prompt_sentiment | model | StrOutputParser(),
)

result = chain.invoke({"text": "..."})
# {"summary": "...", "keywords": "...", "sentiment": "..."}
```

### Runnable Branch (Conditional)
```python
from langchain_core.runnables import RunnableBranch

branch = RunnableBranch(
    (lambda x: x["language"] == "es", spanish_chain),
    (lambda x: x["language"] == "fr", french_chain),
    default_chain,
)
```

### Runnable Lambda (Custom Functions)
```python
from langchain_core.runnables import RunnableLambda

def format_docs(docs):
    return "\n\n".join(doc.page_content for doc in docs)

chain = (
    {"context": retriever | RunnableLambda(format_docs), "question": RunnablePassthrough()}
    | prompt
    | model
    | StrOutputParser()
)
```

### Integration with LangSmith
```python
from langsmith import traceable

@traceable(tags=["openai", "chat"], metadata={"foo": "bar"})
def invoke_chain(question, context):
    result = chain.invoke({"question": question, "context": context})
    return "The response is: " + result
```

---

## 8. Runnable Interface and Streaming

The `Runnable` interface is the core abstraction in LangChain. All components (models, prompts, parsers, chains) implement it.

### Core Methods
```python
# Synchronous
result = chain.invoke(input)
for chunk in chain.stream(input):
    print(chunk)

# Asynchronous
result = await chain.ainvoke(input)
async for chunk in chain.astream(input):
    print(chunk)

# Batch
results = chain.batch([input1, input2, input3])
results = await chain.abatch([input1, input2, input3])

# Stream events (for debugging/observability)
async for event in chain.astream_events(input, version="v3"):
    print(event)
```

### Stream Modes
```python
# Stream tokens
async for token in chain.astream(input):
    print(token, end="")

# Stream events with metadata
async for event in chain.astream_events(input, version="v3"):
    if event["event"] == "on_chain_stream":
        print(event["data"]["chunk"])

# Stream custom data from any LLM
# Using streamMode: "custom" with config.writer()
```

### RunnableConfig
```python
from langchain_core.runnables import RunnableConfig

config = RunnableConfig(
    callbacks=[MyCallbackHandler()],
    tags=["production"],
    metadata={"user_id": "123"},
    max_concurrency=5,
)

result = chain.invoke(input, config=config)
```

---

## 9. Agent Architectures

### ReAct (Reasoning + Acting)
The classic agent architecture that interleaves reasoning and tool calls.

```python
from langchain.agents import create_agent
from langchain_cohere import ChatCohere, create_cohere_react_agent
from langchain_community.tools.tavily_search import TavilySearchResults
from langchain_classic.agents import AgentExecutor

llm = ChatCohere()
internet_search = TavilySearchResults(max_results=4)

agent = create_cohere_react_agent(llm, [internet_search], prompt)
agent_executor = AgentExecutor(agent=agent, tools=[internet_search], verbose=True)

result = agent_executor.invoke({
    "input": "In what year was the company founded as Sound of Music added to the S&P 500?"
})
```

### Plan-and-Execute
Separates planning from execution for complex tasks.

```python
# Typically implemented with LangGraph
# 1. Planner agent creates a plan (list of steps)
# 2. Executor agent executes each step
# 3. Replanner adjusts plan based on results

# There is NO `create_plan_and_execute_agent` prebuilt in LangGraph.
# Build it explicitly as a small graph (planner -> executor -> replanner).
from typing import Annotated, TypedDict
from langgraph.graph import StateGraph, START, END
from langgraph.graph.message import add_messages

class PlanExecuteState(TypedDict):
    input: str
    plan: list[str]
    past_steps: Annotated[list[tuple[str, str]], lambda x, y: x + y]
    messages: Annotated[list, add_messages]

def planner(state: PlanExecuteState) -> dict:
    plan = plan_model.invoke(
        f"Break this task into <=5 steps. Task: {state['input']}"
    ).steps
    return {"plan": plan}

def executor(state: PlanExecuteState) -> dict:
    step = state["plan"][0]
    result = executor_agent.invoke({"messages": [{"role": "user", "content": step}]})
    return {"past_steps": [(step, result["messages"][-1].content)]}

def replanner(state: PlanExecuteState) -> dict:
    # Drop the completed step; optionally re-plan based on results.
    return {"plan": state["plan"][1:]}

graph = StateGraph(PlanExecuteState)
graph.add_node("planner", planner)
graph.add_node("executor", executor)
graph.add_node("replanner", replanner)
graph.add_edge(START, "planner")
graph.add_edge("planner", "executor")
graph.add_edge("executor", "replanner")
graph.add_conditional_edges(
    "replanner",
    lambda s: "executor" if s["plan"] else END,
    {"executor": "executor", END: END},
)
plan_and_execute = graph.compile()
```

### Multi-Agent Systems
```python
# Using LangGraph for multi-agent orchestration
from langgraph.graph import StateGraph

# Define specialized agents
researcher = create_agent(model, tools=[search_tool])
coder = create_agent(model, tools=[code_tool])
reviewer = create_agent(model, tools=[review_tool])

# Orchestrate with a supervisor.
# Requires: pip install langgraph-supervisor
# NOTE: the function is `create_supervisor` (NOT `create_supervisor_agent`),
# it lives in the separate `langgraph_supervisor` package, and it returns a
# builder graph that you must `.compile()`.
from langgraph_supervisor import create_supervisor

workflow = create_supervisor(
    agents=[researcher, coder, reviewer],
    model="openai:gpt-5.5",          # the supervisor's own LLM (required)
    prompt=(
        "You are a supervisor routing work between a researcher, a coder and "
        "a reviewer. Delegate research first, then coding, then review."
    ),
    add_handoff_messages=True,
)
supervisor = workflow.compile()

result = supervisor.invoke({
    "messages": [{"role": "user", "content": "Ship a login page and review it."}]
})
```

---

## 10. Evaluation and Testing Patterns

### Trajectory Evaluation (Exact Match)
```python
from agentevals.trajectory.match import create_trajectory_match_evaluator

evaluator = create_trajectory_match_evaluator(
    trajectory_match_mode="superset",  # or "strict"
)

def test_agent_calls_required_tools():
    result = agent.invoke({
        "messages": [HumanMessage(content="What's the weather in Boston?")]
    })

    reference_trajectory = [
        HumanMessage(content="What's the weather in Boston?"),
        AIMessage({
            content: "",
            tool_calls: [{ "id": "call_1", "name": "get_weather", "args": { "city": "Boston" } }],
        }),
        ToolMessage({
            content: "It's 75 degrees and sunny in Boston.",
            tool_call_id: "call_1"
        }),
        AIMessage("The weather in Boston is 75 degrees and sunny."),
    ]

    evaluation = evaluator({
        "outputs": result["messages"],
        "referenceOutputs": reference_trajectory,
    })
    
    assert evaluation["score"] is True
```

### LLM-as-Judge Trajectory Evaluation
```python
from agentevals.trajectory.llm import create_trajectory_llm_as_judge, TRAJECTORY_ACCURACY_PROMPT

evaluator = create_trajectory_llm_as_judge(
    model="openai:o3-mini",
    prompt=TRAJECTORY_ACCURACY_PROMPT,
)

def test_trajectory_quality():
    result = agent.invoke({
        "messages": [HumanMessage(content="What's the weather in Seattle?")]
    })

    evaluation = evaluator(outputs=result["messages"])
    assert evaluation["score"] is True
```

### Multi-Turn Simulation with Pytest
```python
from openevals.simulators import run_multiturn_simulation, create_llm_simulated_user
from openevals.llm import create_llm_as_judge
from langsmith import testing as t
from langsmith.wrappers import wrap_openai
from openai import OpenAI
import pytest

@pytest.mark.langsmith
def test_multiturn_message_with_openai():
    inputs = {"role": "user", "content": "I want a refund for my car!"}
    t.log_inputs(inputs)
    
    client = wrap_openai(OpenAI())
    history = {}

    def app(inputs, *, thread_id: str):
        if thread_id not in history:
            history[thread_id] = []
        history[thread_id].append(inputs)
        res = client.chat.completions.create(
            model="gpt-4o-mini",
            messages=[{"role": "system", "content": "You are a patient customer service agent."}] + history[thread_id],
        )
        response = res.choices[0].message
        history[thread_id].append(response)
        return response

    user = create_llm_simulated_user(
        system="You are a nice customer who wants a refund for their car.",
        model="openai:gpt-4o-mini",
        fixed_responses=[inputs],
    )
    
    trajectory_evaluator = create_llm_as_judge(
        model="openai:o3-mini",
        prompt="Based on the below conversation, was the user satisfied?\n{outputs}",
        feedback_key="satisfaction",
    )
    
    res = run_multiturn_simulation(
        app=app,
        user=user,
        trajectory_evaluators=[trajectory_evaluator],
        max_turns=5,
    )
    
    t.log_outputs(res)
    assert res["evaluator_results"][0]["score"]
```

### Evaluation Approaches Summary

| Approach | Description | Pros | Cons |
|----------|-------------|------|------|
| **Exact Trajectory Match** | Binary score for exact tool sequence match | Simple, deterministic | Brittle, doesn't allow alternatives |
| **Set-based Match** | Check if all expected tools called (any order) | More flexible | Doesn't validate tool inputs |
| **Step Counting** | Count incorrect steps | Captures "closeness" | Doesn't validate correctness |
| **LLM-as-Judge** | LLM evaluates full trajectory | Most comprehensive, understands context | Harder to calibrate, more expensive |

## Official documentation refresh (verified 2026)

| Topic | Official page (full URL) | What changed / what it authorises |
|---|---|---|
| Agent factory | https://docs.langchain.com/oss/python/langchain/agents | `create_agent` remains the prebuilt ReAct agent; `model`, `tools`, `system_prompt`, `middleware`, `checkpointer` and `response_format` are the supported arguments. |
| Prebuilt middleware | https://docs.langchain.com/oss/python/langchain/middleware/built-in | The catalogue of provider-agnostic middleware is documented class by class, including minimum package versions. |
| Structured output | https://docs.langchain.com/oss/python/langchain/structured-output | `response_format` accepts a Pydantic type or an explicit strategy; the parsed result is returned under the `structured_response` state key. |
| Streaming | https://docs.langchain.com/oss/python/langchain/streaming | `agent.stream_events(..., version="v3")` with `.interleave("messages", "tool_calls")` and `stream.output` is the documented agent projection; `agent.stream(..., version="v2")` yields `StreamPart` dicts. |
| Agent evaluations | https://docs.langchain.com/oss/python/langchain/test/evals | `agentevals` provides `create_trajectory_match_evaluator` with strict, unordered, subset and superset modes, plus an LLM-as-judge evaluator. |
| Package versions | https://docs.langchain.com/oss/python/releases/changelog | `langchain` 1.5 requires Python 3.11 or later and adds decision-driven middleware; `langchain-core` 1.7 changes tool-call argument streaming. |

### Corrections and current facts

- `create_agent` is documented as the prebuilt ReAct agent rather than a generic chain builder, and the argument set is `model`, `tools`, `system_prompt`, `middleware`, `checkpointer` and `response_format`.
- Structured output is a first-class agent feature and is missing from this file's agent section: pass `response_format` and read the result from the `structured_response` state key; a raw JSON Schema dictionary must be wrapped in an explicit strategy.
- Middleware is the documented extension point for retries, call limits, summarisation, PII handling and human-in-the-loop, so the hand-written wrappers in this file should be checked against the prebuilt catalogue before being kept.
- The `version="v3"` projection belongs to `agent.stream_events`; graph-level `stream`/`astream` use `version="v2"`. The bare-model and bare-chain `astream_events(..., version="v3")` calls in this file are not the shape shown on the pages checked here.
- `agentevals` is the official package for agent trajectory evaluation; the `openevals` imports in the multi-turn simulation recipe are not covered by the pages checked and should be labelled as third-party or replaced.
- `ToolErrorMiddleware` requires `langchain>=1.3.14`, and `langchain` 1.5 with `langchain-core` 1.8 require Python 3.11 or later.
- From `langchain-core` 1.6.13, iterating `message.tool_calls` yields only the new fragment of the arguments, and `langchain-core` 1.7 replaces `block-delta` events with `tool-call-delta`; consumers that accumulate arguments must be updated.

### What to change in your code

- Add a `response_format` section to the agent examples and read `result["structured_response"]` instead of parsing the final message text.
- Replace bespoke retry and call-limit wrappers with the prebuilt middleware where the behaviour matches.
- Update the streaming examples to use the documented projections: `stream_events(..., version="v3")` for agents, `stream(..., version="v2")` for chunked output.
- Move the trajectory evaluator to `agentevals`, mark any `openevals` usage as third-party, and update model strings to identifiers that appear in current documentation, such as `openai:gpt-6.1-sol` or `anthropic:claude-sonnet-4-6`.

```python
from langchain.agents import create_agent
from langchain.agents.middleware import ToolRetryMiddleware

agent = create_agent(
    model="openai:gpt-6.1-sol",
    tools=[get_weather],
    middleware=[ToolRetryMiddleware(max_retries=3)],
)
```