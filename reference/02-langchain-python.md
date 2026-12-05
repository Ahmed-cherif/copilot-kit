# LangChain Python Documentation - Comprehensive Guide

## 1. Installation and Setup

### Basic Installation with pip
```bash
# Install Python 3.11+ separately if needed.
pip install -U langchain
```

### Virtual Environment Setup
```bash
# Install Python 3.11+ separately if needed.
python3.11 -m venv .venv
source .venv/bin/activate
# Windows: .venv\Scripts\activate
pip install -U langchain
```

### Using uv (Modern Package Manager)
```bash
uv python pin 3.11
uv init
uv add langchain
uv sync
```

### Using conda
```bash
conda install langchain -c conda-forge
```

---

## 2. Core Modules

### Module Structure Overview
LangChain has been modularized into separate packages:

| Package | Purpose |
|---------|---------|
| `langchain` | Main package with high-level abstractions |
| `langchain-core` | Core interfaces, base classes, and runnables |
| `langchain-community` | Community-contributed integrations |
| `langchain-openai` | OpenAI-specific integrations |
| `langchain-anthropic` | Anthropic-specific integrations |

### Installing Core and Provider Packages
```bash
# Core packages
pip install -U langchain langchain-core

# Provider integrations
pip install -U langchain-openai
pip install -U langchain-anthropic
pip install -U langchain-google-genai
```

### Using Core Components
```python
from langchain_core.embeddings import DeterministicFakeEmbedding
from langchain_core.documents import Document
from langchain_core.runnables import chain
from langchain_core.output_parsers import PydanticOutputParser

# Example: Fake embeddings for testing
embeddings = DeterministicFakeEmbedding(size=4096)

# Example: Custom runnable with @chain decorator
@chain
def retriever(query: str) -> list[Document]:
    return vector_store.similarity_search(query, k=1)

retriever.batch([
    "How many distribution centers does Nike have in the US?",
    "When was Nike incorporated?",
])
```

---

## 3. Chain Composition with LCEL (LangChain Expression Language)

### Basic Pipe Composition
```python
from langchain.chat_models import init_chat_model
from langchain_core.prompts import ChatPromptTemplate
from langchain_core.output_parsers import PydanticOutputParser
from pydantic import BaseModel, Field

class ProductReview(BaseModel):
    rating: int = Field(description="The rating of the product (1-5)", ge=1, le=5)
    sentiment: str = Field(description="The sentiment of the review")

model = init_chat_model("gpt-4o")
parser = PydanticOutputParser(pydantic_object=ProductReview)

prompt = ChatPromptTemplate.from_messages([
    ("system", "Analyze the product review.\n{format_instructions}"),
    ("user", "{review}"),
]).partial(format_instructions=parser.get_format_instructions())

# LCEL chain composition using |
chain = prompt | model | parser

result = chain.invoke({"review": "Great product, 5 stars! Fast shipping, but expensive."})
# ProductReview(rating=5, sentiment='positive')
```

### Output Fixing Parser (Retry on Parse Failure)
```python
from langchain_classic.output_parsers import OutputFixingParser

base_parser = PydanticOutputParser(pydantic_object=ProductReview)
fixing_parser = OutputFixingParser.from_llm(
    parser=base_parser,
    llm=model,
    max_retries=3,
)

chain = prompt | model | fixing_parser
```

### RunnableGenerators for Complex Pipelines
```python
from langchain_core.runnables import RunnableGenerator

def transcribe_audio(audio_chunk):
    # Process audio chunk
    yield transcript_chunk

def agent_reasoning(transcript):
    # Agent reasoning
    yield response_chunk

def synthesize_speech(text):
    # TTS generation
    yield audio_chunk

# Compose with RunnableGenerator for concurrent streaming
pipeline = (
    RunnableGenerator(transcribe_audio)
    | RunnableGenerator(agent_reasoning)
    | RunnableGenerator(synthesize_speech)
)
```

---

## 4. Agent Creation and Customization

### Basic Agent Creation with `create_agent`
```python
from langchain.agents import create_agent
from langchain.chat_models import init_chat_model
from langchain.tools import tool

model = init_chat_model("openai:gpt-4o")

@tool
def search(query: str) -> str:
    """Search for information."""
    return f"Results for: {query}"

agent = create_agent(model=model, tools=[search])
result = agent.invoke({"messages": [{"role": "user", "content": "What is LangChain?"}]})
```

### Specialized Domain Agents
```python
from langchain.agents import create_agent
from langchain.chat_models import init_chat_model

model = init_chat_model("openai:gpt-4o")

github_agent = create_agent(
    model,
    tools=[search_code, search_issues, search_prs],
    system_prompt=(
        "You are a GitHub expert. Answer questions about code, "
        "API references, and implementation details by searching "
        "repositories, issues, and pull requests."
    ),
)

notion_agent = create_agent(
    model,
    tools=[search_notion, get_page],
    system_prompt=(
        "You are a Notion expert. Answer questions about internal "
        "processes, policies, and team documentation by searching "
        "the organization's Notion workspace."
    ),
)
```

### Sub-agents as Tools (Hierarchical Agents)
```python
from langchain.tools import tool
from langchain.agents import create_agent

# Create subagent
subagent = create_agent(model="google_genai:gemini-1.5-flash", tools=[search_web])

# Wrap as a tool
@tool("research", description="Research a topic and return findings")
def call_research_agent(query: str):
    result = subagent.invoke({"messages": [{"role": "user", "content": query}]})
    return result["messages"][-1].content

# Main agent with subagent as a tool
main_agent = create_agent(model="google_genai:gemini-1.5-flash", tools=[call_research_agent])
```

### SQL Agent Example
```python
from langchain.agents import create_agent

system_prompt = """You are a SQL expert. Generate SQL queries to answer user questions."""

agent = create_agent(
    model,
    tools=[execute_sql],
    system_prompt=system_prompt,
)
```

---

## 5. Tool Calling and Function Calling

### Defining Tools with `@tool` Decorator
```python
from langchain.tools import tool

@tool
def get_weather(location: str) -> str:
    """Get the weather at a location."""
    return f"It's sunny in {location}."

@tool
def search_web(query: str) -> str:
    """Search the web for information."""
    # Implementation here
    return f"Search results for: {query}"
```

### Binding Tools to Models
```python
from langchain.chat_models import init_chat_model

model = init_chat_model("gpt-5.4-nano")  # cheap/fast tier (gpt-4o-nano does not exist)

# Bind tools
model_with_tools = model.bind_tools([get_weather, search_web])

# Invoke - model may call tools
response = model_with_tools.invoke("What's the weather in Boston and Tokyo?")

# Inspect tool calls
for tool_call in response.tool_calls:
    print(f"Tool: {tool_call['name']}")
    print(f"Args: {tool_call['args']}")
    print(f"ID: {tool_call['id']}")
```

### Executing Tool Calls
```python
tools = [get_weather, search_web]
tools_by_name = {tool.name: tool for tool in tools}
model_with_tools = model.bind_tools(tools)

response = model_with_tools.invoke("What's the weather in Boston and Tokyo?")

# Execute all tools
results = []
for tool_call in response.tool_calls:
    tool = tools_by_name[tool_call["name"]]
    result = tool.invoke(tool_call)
    results.append(result)
```

### Full Tool Execution Loop
```python
tools = [get_weather]
tools_by_name = {tool.name: tool for tool in tools}
model_with_tools = model.bind_tools(tools)

# Step 1: Model generates tool calls
messages = [{"role": "user", "content": "What's the weather in Boston?"}]
ai_msg = model_with_tools.invoke(messages)
messages.append(ai_msg)

# Step 2: Execute tools and collect results
for tool_call in ai_msg.tool_calls:
    tool = tools_by_name[tool_call["name"]]
    tool_result = tool.invoke(tool_call)
    messages.append(tool_result)

# Step 3: Pass results back to model for final response
final_response = model_with_tools.invoke(messages)
print(final_response.text)
# "The current weather in Boston is 72°F and sunny."
```

### Parallel Tool Calls
```python
response = model_with_tools.invoke(
    "What's the weather in Boston, Tokyo, and Paris?"
)

# The model may generate multiple tool calls
print(response.tool_calls)
# [
#   {'name': 'get_weather', 'args': {'location': 'Boston'}, 'id': 'call_1'},
#   {'name': 'get_weather', 'args': {'location': 'Tokyo'}, 'id': 'call_2'},
#   {'name': 'get_weather', 'args': {'location': 'Paris'}, 'id': 'call_3'},
# ]

# Execute in parallel with async
import asyncio
async def execute_tools():
    tasks = []
    for tool_call in response.tool_calls:
        tool = tools_by_name[tool_call["name"]]
        tasks.append(tool.ainvoke(tool_call))
    return await asyncio.gather(*tasks)

results = asyncio.run(execute_tools())
```

---

## 6. Memory Management

### Short-term Memory with InMemorySaver
```python
from langchain.agents import create_agent
from langgraph.checkpoint.memory import InMemorySaver

def get_user_info() -> str:
    return "No user profile on file."

agent = create_agent(
    model="openai:gpt-4o",
    tools=[get_user_info],
    checkpointer=InMemorySaver(),
)

thread_config = {"configurable": {"thread_id": "1"}}

# First interaction
response = agent.invoke(
    {"messages": [{"role": "user", "content": "Hi! My name is Bob."}]},
    thread_config,
)["messages"][-1].content
print(response)  # "Hi Bob! Nice to see you here. How are you doing?"

# Second interaction - remembers name
response = agent.invoke(
    {"messages": [{"role": "user", "content": "What's my name?"}]},
    thread_config,
)["messages"][-1].content
print(response)  # "You are Bob!"
```

### Conversation Summarization Middleware
```python
from langchain.agents import create_agent
from langchain.agents.middleware import SummarizationMiddleware

agent = create_agent(
    model="openai:gpt-5.5",
    tools=[...],
    middleware=[
        SummarizationMiddleware(
            model="gpt-4o-mini",
            trigger={"tokens": 4000},  # Summarize when context exceeds 4000 tokens
            keep=("messages", 20),     # Keep last 20 messages intact
        ),
    ],
)
```

### Testing with Persistent Memory
```python
from langgraph.checkpoint.memory import InMemorySaver
from langchain.agents import create_agent
from langchain.messages import HumanMessage

agent = create_agent(
    model,
    tools=[],
    checkpointer=InMemorySaver()
)

# First invocation
agent.invoke(
    {"messages": [HumanMessage(content="I live in Sydney, Australia")]},
    config={"configurable": {"thread_id": "session-1"}}
)

# Second invocation: remembers Sydney location
agent.invoke(
    {"messages": [HumanMessage(content="What's my local time?")]},
    config={"configurable": {"thread_id": "session-1"}}
)
```

---

## 7. Vector Store Integrations

### Chroma
```bash
pip install -qU langchain-chroma
```
```python
from langchain_chroma import Chroma

vector_store = Chroma(
    collection_name="example_collection",
    embedding_function=embeddings,
    persist_directory="./chroma_langchain_db",  # Optional: persist locally
)
```

### FAISS (via langchain-community)
```bash
pip install -qU faiss-cpu langchain-community
```
```python
from langchain_community.vectorstores import FAISS

vector_store = FAISS.from_documents(documents, embeddings)
vector_store.save_local("./faiss_index")
# Later: FAISS.load_local("./faiss_index", embeddings)
```

### Pinecone
```bash
pip install -qU langchain-pinecone
```
```python
from langchain_pinecone import PineconeVectorStore
from pinecone import Pinecone

pc = Pinecone(api_key="your-api-key")
index = pc.Index("your-index-name")

vector_store = PineconeVectorStore(embedding=embeddings, index=index)
```

### Qdrant
```bash
pip install -qU langchain-qdrant
```
```python
from qdrant_client.models import Distance, VectorParams
from langchain_qdrant import QdrantVectorStore
from qdrant_client import QdrantClient

client = QdrantClient(":memory:")  # Or "localhost:6333" for persistent

vector_size = len(embeddings.embed_query("sample text"))

if not client.collection_exists("test"):
    client.create_collection(
        collection_name="test",
        vectors_config=VectorParams(size=vector_size, distance=Distance.COSINE)
    )

vector_store = QdrantVectorStore(
    client=client,
    collection_name="test",
    embedding=embeddings,
)
```

### MongoDB Atlas
```bash
pip install -qU langchain-mongodb
```
```python
from langchain_mongodb import MongoDBAtlasVectorSearch

vector_store = MongoDBAtlasVectorSearch(
    embedding=embeddings,
    collection=MONGODB_COLLECTION,
    index_name=ATLAS_VECTOR_SEARCH_INDEX_NAME,
    relevance_score_fn="cosine",
)
```

### Common Vector Store Operations
```python
# Add documents
vector_store.add_documents(documents)

# Similarity search
results = vector_store.similarity_search("query", k=5)

# With scores
results = vector_store.similarity_search_with_score("query", k=5)

# As retriever for RAG
retriever = vector_store.as_retriever(search_kwargs={"k": 5})
```

---

## 8. Document Processing Pipelines

### Loading PDFs
```bash
pip install pypdf
```
```python
import pypdf
from langchain_core.documents import Document

def load_pdf_pages(file_path: str) -> list[Document]:
    reader = pypdf.PdfReader(file_path)
    return [
        Document(
            page_content=page.extract_text() or "",
            metadata={"source": file_path, "page": i},
        )
        for i, page in enumerate(reader.pages)
    ]

file_path = "nke-10k-2023.pdf"
docs = load_pdf_pages(file_path)
print(len(docs))  # 107 pages
```

### Text Splitting
```python
from langchain_text_splitters import RecursiveCharacterTextSplitter

text_splitter = RecursiveCharacterTextSplitter(
    chunk_size=1000,
    chunk_overlap=200,
    add_start_index=True
)

all_splits = text_splitter.split_documents(docs)
print(len(all_splits))  # 516 chunks
```

### Other Text Splitters
```python
from langchain_text_splitters import (
    CharacterTextSplitter,
    TokenTextSplitter,
    MarkdownHeaderTextSplitter,
    HTMLHeaderTextSplitter,
)

# Character-based
splitter = CharacterTextSplitter(chunk_size=1000, chunk_overlap=200)

# Token-based (for precise token limits)
splitter = TokenTextSplitter(chunk_size=512, chunk_overlap=50)

# Markdown-aware
splitter = MarkdownHeaderTextSplitter(headers_to_split_on=[
    ("#", "Header 1"),
    ("##", "Header 2"),
])

# HTML-aware
splitter = HTMLHeaderTextSplitter(headers_to_split_on=[
    ("h1", "Header 1"),
    ("h2", "Header 2"),
])
```

### Document Loaders
```python
from langchain_community.document_loaders import (
    PyPDFLoader,
    TextLoader,
    CSVLoader,
    UnstructuredHTMLLoader,
    UnstructuredMarkdownLoader,
    WebBaseLoader,
    WikipediaLoader,
)

# PDF
loader = PyPDFLoader("document.pdf")
docs = loader.load()

# Web
loader = WebBaseLoader("https://example.com")
docs = loader.load()

# Wikipedia
loader = WikipediaLoader(query="LangChain", load_max_docs=5)
docs = loader.load()
```

### Complete RAG Pipeline
```python
from langchain_chroma import Chroma
from langchain_text_splitters import RecursiveCharacterTextSplitter
from langchain_community.document_loaders import PyPDFLoader

# 1. Load
loader = PyPDFLoader("document.pdf")
docs = loader.load()

# 2. Split
splitter = RecursiveCharacterTextSplitter(chunk_size=1000, chunk_overlap=200)
splits = splitter.split_documents(docs)

# 3. Embed and store
vector_store = Chroma.from_documents(
    documents=splits,
    embedding=embeddings,
    collection_name="rag_collection",
)

# 4. Create retriever
retriever = vector_store.as_retriever(search_kwargs={"k": 4})

# 5. Use in chain
from langchain_core.prompts import ChatPromptTemplate
from langchain.chat_models import init_chat_model

prompt = ChatPromptTemplate.from_template("""Answer based on context:
{context}

Question: {question}""")

model = init_chat_model("gpt-4o")

chain = (
    {"context": retriever, "question": lambda x: x["question"]}
    | prompt
    | model
)

result = chain.invoke({"question": "What is the main topic?"})
```

---

## 9. Streaming and Async Patterns

### Streaming with `astream_events` (v3)
```python
import asyncio
from langchain.agents import create_agent
from langgraph.checkpoint.memory import InMemorySaver
from langchain_core.utils.uuid import uuid7

def get_weather(city: str) -> str:
    return f"It's always sunny in {city}!"

agent = create_agent(
    model="google_genai:gemini-1.5-flash",
    tools=[get_weather],
    checkpointer=InMemorySaver()
)

config = {"configurable": {"thread_id": str(uuid7())}}

async def main():
    stream = await agent.astream_events(
        {"messages": [{"role": "user", "content": "What is the weather in SF?"}]},
        config=config,
        version="v3",
    )

    async def consume_messages():
        async for message in stream.messages:
            print(await message.text)

    async def consume_tool_calls():
        async for call in stream.tool_calls:
            print(call.tool_name, call.input)

    await asyncio.gather(consume_messages(), consume_tool_calls())

asyncio.run(main())
```

### Streaming with `stream_events` (Sync)
```python
from langchain.agents import create_agent
from langgraph.checkpoint.memory import InMemorySaver
from langchain_core.utils.uuid import uuid7

agent = create_agent(
    model="ollama:devstral-2",  # local coding model; any installed Ollama tag works
    tools=[get_weather],
    checkpointer=InMemorySaver()
)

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

### Model-Level Event Streaming
```python
from langchain.chat_models import init_chat_model

model = init_chat_model("gpt-5.4-nano")

async for event in model.astream_events("Hello", version="v2"):
    if event["event"] == "on_chat_model_start":
        print(f"Input: {event['data']['input']}")
    elif event["event"] == "on_chat_model_stream":
        print(f"Token: {event['data']['chunk'].text}")
    elif event["event"] == "on_chat_model_end":
        print(f"Full message: {event['data']['output'].text}")
```

### Async Agent Invocation
```python
# Async invoke
result = await agent.ainvoke(
    {"messages": [{"role": "user", "content": "Hello"}]},
    config={"configurable": {"thread_id": "1"}}
)

# Async batch
results = await agent.abatch([
    {"messages": [{"role": "user", "content": "Q1"}]},
    {"messages": [{"role": "user", "content": "Q2"}]},
], config={"configurable": {"thread_id": "1"}})
```

---

## 10. Production Deployment Patterns

### LangSmith Observability
```bash
pip install langsmith
```
```python
import os
os.environ["LANGCHAIN_TRACING_V2"] = "true"
os.environ["LANGCHAIN_API_KEY"] = "your-langsmith-api-key"
os.environ["LANGCHAIN_PROJECT"] = "my-project"
```
*Automatically traces all agent executions, tool calls, and model interactions.*

### Deploying with LangGraph SDK
```python
from langgraph_sdk import get_sync_client  # or get_client for async

client = get_sync_client(
    url="your-deployment-url",
    api_key="your-langsmith-api-key"
)

for chunk in client.runs.stream(
    None,    # Threadless run
    "agent", # Name of agent from langgraph.json
    input={
        "messages": [{
            "role": "human",
            "content": "What is LangGraph?",
        }],
    },
    stream_mode="updates",
):
    print(f"Receiving new event of type: {chunk.event}...")
    print(chunk.data)
```

### REST API Deployment (curl)
```bash
curl -s --request POST \
    --url <DEPLOYMENT_URL>/runs/stream \
    --header 'Content-Type: application/json' \
    --header "X-Api-Key: <LANGSMITH_API_KEY>" \
    --data "{
        \"assistant_id\": \"agent\",
        \"input\": {
            \"messages\": [
                {
                    \"role\": \"human\",
                    \"content\": \"What is LangGraph?\"
                }
            ]
        },
        \"stream_mode\": \"updates\"
    }"
```

### MCP (Model Context Protocol) Agent Deployment
```python
SERVERS = {
    "weather": "http://localhost:8001/mcp",
    "calc": "http://localhost:8002/mcp",
}

async def make_graph():
    """Graph factory for langgraph dev - called once per run."""
    config = {"mcpServers": {name: {"url": url} for name, url in SERVERS.items()}}
    
    # Reuses HTTP connection pool, caches tool list
    async with MCPAdapter(config) as adapter:
        tools = await adapter.list_tools(cache_mode="use")
        return create_agent("claude-sonnet-5", tools)
```

### Scaling Deployments
```python
# Use connection pooling and caching for high-throughput deployments
async with MCPAdapter(config) as adapter:
    # cache_mode="use" serves cached tool list within TTL
    tools = await adapter.list_tools(cache_mode="use")
    
    # Shared connection pool absorbs reconnection costs
    agent = create_agent("claude-sonnet-5", tools)
```

### Production Checklist
```python
# 1. Enable tracing
os.environ["LANGCHAIN_TRACING_V2"] = "true"

# 2. Use persistent checkpointer for production
from langgraph.checkpoint.postgres import PostgresSaver
checkpointer = PostgresSaver(connection_string)

# 3. Configure rate limiting
from langchain.rate_limiters import InMemoryRateLimiter
rate_limiter = InMemoryRateLimiter(requests_per_second=10)

# 4. Add structured logging
import logging
logging.basicConfig(level=logging.INFO)

# 5. Health checks
@app.get("/health")
async def health():
    return {"status": "healthy"}

# 6. Graceful shutdown
import signal
def shutdown():
    checkpointer.close()
signal.signal(signal.SIGTERM, shutdown)
```

---

## Summary of Key Patterns

| Pattern | Use Case |
|---------|----------|
| `prompt \| model \| parser` | Simple LCEL chains |
| `create_agent(model, tools)` | ReAct-style agents |
| `model.bind_tools([tools])` | Direct tool calling |
| `InMemorySaver()` | Short-term conversation memory |
| `SummarizationMiddleware` | Long conversation management |
| `Chroma/FAISS/Pinecone/Qdrant` | Vector storage for RAG |
| `RecursiveCharacterTextSplitter` | Document chunking |
| `astream_events(version="v3")` | Real-time streaming |
| `LangGraph + LangSmith` | Production deployment |

## Official documentation refresh (verified 2026)

| Topic | Official page (full URL) | What changed / what it authorises |
|---|---|---|
| Installation | https://docs.langchain.com/oss/python/langchain/install | `pip install -U langchain` requires Python 3.11 or later; provider integrations stay in separate packages such as `langchain-openai` and `langchain-anthropic`. |
| Models | https://docs.langchain.com/oss/python/langchain/models | `init_chat_model` is the documented entry point; examples use identifiers such as `gpt-6.1-sol`, `claude-sonnet-4-6` and `google_genai:gemini-4-hydrogen`. |
| Agents | https://docs.langchain.com/oss/python/langchain/agents | `create_agent` accepts `model`, `tools`, `system_prompt`, `middleware`, `checkpointer` and `response_format`; the validated structured result is placed in `structured_response`. |
| Prebuilt middleware | https://docs.langchain.com/oss/python/langchain/middleware/built-in | Retry, error handling, call limits and PII detection are available as production-ready middleware; `ToolErrorMiddleware` requires `langchain>=1.3.14`. |
| MCP | https://docs.langchain.com/oss/python/langchain/mcp | `MCPAdapter` lives in `langchain.mcp`, requires `langchain[mcp]>=1.4.0`, is in beta, and accepts a URL, a script path, a FastMCP server or an `MCPConfig` dictionary. |
| Streaming | https://docs.langchain.com/oss/python/langchain/streaming | Agents stream with `stream_events(..., version="v3")` and `stream(..., version="v2")`; the latter yields `StreamPart` dictionaries with `type` and `data` keys. |
| Changelog | https://docs.langchain.com/oss/python/releases/changelog | `langchain` 1.5 and `langchain-core` 1.8 drop Python 3.10; `langchain-core` 1.7 introduces `tool-call-delta` events. |

### Corrections and current facts

- The MCP section should install the extra explicitly: `pip install "langchain[mcp]"`, which pulls in FastMCP and raises a `LangChainBetaWarning` on import.
- The documented tool discovery call is `await adapter.list_tools()`. The `cache_mode="use"` argument in this file is not part of the fetched page, so treat it as unverified and check the MCP connections page before relying on it.
- The dictionary form `{"mcpServers": {...}}` is confirmed as an `MCPConfig` target, but a plain string must be an `http` or `https` URL, otherwise FastMCP may try to launch it as a script.
- Model identifiers used in this file (`gpt-4o`, `gpt-5.4-nano`, `google_genai:gemini-1.5-flash`) are not the identifiers used in current documentation, which shows `gpt-6.1-sol`, `gpt-5-nano`, `claude-sonnet-4-6` and `google_genai:gemini-4-hydrogen`. Confirm each name against your provider account.
- `create_agent("claude-sonnet-5", tools)` matches the current documentation, including the positional model argument.
- Persisting a conversation needs both a `thread_id` in the config and a checkpointer; on LangSmith Agent Server the checkpointer is provisioned for you.
- Middleware order matters: place retry middleware later in the list than error middleware so that exceptions reach the error handler after retries are exhausted.

### What to change in your code

- Change the MCP install and discovery calls to the documented form: `pip install "langchain[mcp]"` and `await adapter.list_tools()`.
- Move retries, call limits and error trapping to the prebuilt middleware instead of bespoke wrappers, keeping the documented ordering.
- Add a `response_format` argument where a typed result is expected and read `result["structured_response"]`.
- Update model strings to identifiers confirmed by your provider, and keep `thread_id` plus a checkpointer in every stateful example.

```python
from langchain.agents import create_agent
from langchain.agents.middleware import ToolErrorMiddleware, ToolRetryMiddleware

agent = create_agent(
    model="openai:gpt-6.1-sol",
    tools=[get_weather],
    middleware=[
        ToolErrorMiddleware(on_error=lambda exc, request: f"{request.tool_call['name']} failed."),
        ToolRetryMiddleware(max_retries=3, on_failure="error"),
    ],
)
```