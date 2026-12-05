# LangSmith Platform Documentation

Comprehensive documentation for the LangSmith platform covering project setup, tracing, evaluation, datasets, prompt management, monitoring, A/B testing, human feedback, CI/CD integration, and enterprise features.

---

## 1. Project Setup and Configuration

### Environment Variables
```bash
# Required
LANGCHAIN_TRACING=true
LANGCHAIN_API_KEY=<your-api-key>
LANGCHAIN_ENDPOINT=https://api.smith.langchain.com
# For EU: LANGCHAIN_ENDPOINT=https://eu.api.smith.langchain.com

# Optional
LANGCHAIN_PROJECT=My Project Name  # Defaults to "default"
LANGCHAIN_WORKSPACE_ID=<workspace-id>  # Required for org-scoped API keys
```

### Python SDK Initialization
```python
from langsmith import Client

# Basic - uses env vars
client = Client()

# Explicit configuration
client = Client(
    api_url="https://api.smith.langchain.com",
    api_key="your-api-key",
    max_concurrency=10,
    max_retries=6,
)

# Async client
from langsmith import AsyncClient
async_client = AsyncClient(
    api_url="https://api.smith.langchain.com",
    api_key="your-api-key",
)
```

### TypeScript SDK Initialization
```typescript
import { Client } from "langsmith/client";

// Basic - uses env vars
const client = new Client();

// Explicit configuration
const client = new Client({
  apiUrl: "https://api.smith.langchain.com",
  apiKey: "your-api-key",
  callerOptions: {
    maxConcurrency: 10,
    maxRetries: 6,
  },
});
```

---

## 2. Tracing and Observability

### @traceable Decorator (Python)
```python
from langsmith import traceable
from langsmith.wrappers import wrap_openai
import openai

client = wrap_openai(openai.Client())

@traceable
def argument_generator(query: str, additional_description: str = "") -> str:
    return client.chat.completions.create(
        model="gpt-4",
        messages=[
            {"role": "system", "content": f"You are a debater. {additional_description}"},
            {"role": "user", "content": f"The topic is {query}"}
        ]
    ).choices[0].message.content

@traceable
def argument_chain(query: str) -> str:
    argument = argument_generator(query)
    return argument

# Usage with custom metadata/tags
argument_chain(
    "Why is blue better than orange?",
    langsmith_extra={
        "metadata": {"user_id": "123", "session": "abc"},
        "tags": ["debate", "test"],
        "project_name": "custom-project"
    }
)
```

### @traceable Decorator (TypeScript)
```typescript
import { traceable } from "langsmith";
import { wrapOpenAI } from "langsmith/wrappers";
import OpenAI from "openai";

const client = wrapOpenAI(new OpenAI());

const argumentGenerator = traceable(
  async (query: string, additionalDescription = "") => {
    const response = await client.chat.completions.create({
      model: "gpt-4",
      messages: [
        { role: "system", content: `You are a debater. ${additionalDescription}` },
        { role: "user", content: `The topic is ${query}` }
      ]
    });
    return response.choices[0].message.content;
  },
  { name: "argument_generator", run_type: "llm" }
);

const argumentChain = traceable(
  async (query: string) => {
    const argument = await argumentGenerator(query);
    return argument;
  },
  { name: "argument_chain", run_type: "chain" }
);
```

### RunTree - Manual Tracing (Python)
```python
from langsmith.run_trees import RunTree

# Create parent run
parent_run = RunTree(
    name="My Chat Bot",
    run_type="chain",
    inputs={"text": "Summarize this morning's meetings."},
    project_name="my-project"
)
parent_run.post()

# Create child LLM run
child_llm_run = parent_run.create_child(
    name="My Proprietary LLM",
    run_type="llm",
    inputs={
        "prompts": [
            "You are an AI Assistant. Summarize this morning's meetings."
        ]
    },
)
child_llm_run.post()
child_llm_run.end(
    outputs={
        "generations": [
            "I should use the transcript_loader tool to fetch meeting_transcripts"
        ]
    }
)
child_llm_run.patch()

# Create child tool run
child_tool_run = parent_run.create_child(
    name="transcript_loader",
    run_type="tool",
    inputs={"date": "2024-01-15", "content_type": "meeting_transcripts"},
)
child_tool_run.post()
child_tool_run.end(outputs={"meetings": ["Meeting1 notes..."]})
child_tool_run.patch()

# Handle errors in child runs
child_chain_run = parent_run.create_child(
    name="Unreliable Component",
    run_type="tool",
    inputs={"input": "Summarize these notes..."},
)
child_chain_run.post()

try:
    # ... component work ...
    raise ValueError("Something went wrong")
    child_chain_run.end(outputs={"output": "foo"})
except Exception as e:
    child_chain_run.end(error=f"I errored: {e}")
child_chain_run.patch()

# End parent run
parent_run.end(outputs={"output": ["The meeting notes are as follows:..."]})
parent_run.patch().result()
```

### OpenTelemetry Integration (Python)
```python
from opentelemetry import trace
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import BatchSpanProcessor
from opentelemetry.exporter.otlp.proto.grpc.trace_exporter import OTLPSpanExporter
from langsmith.integrations.opentelemetry import LangSmithSpanExporter

# Set up tracer provider
provider = TracerProvider()
processor = BatchSpanProcessor(
    LangSmithSpanExporter(
        api_key="your-langsmith-api-key",
        project_name="my-project"
    )
)
provider.add_span_processor(processor)
trace.set_tracer_provider(provider)

# Get tracer
tracer = trace.get_tracer(__name__)

with tracer.start_as_current_span("my-operation") as span:
    span.set_attribute("user_id", "123")
    # Your code here
    result = do_something()
```

### OpenTelemetry Integration (TypeScript)
```typescript
import { trace } from "@opentelemetry/api";
import { NodeTracerProvider } from "@opentelemetry/sdk-trace-node";
import { BatchSpanProcessor } from "@opentelemetry/sdk-trace-base";
import { OTLPTraceExporter } from "@opentelemetry/exporter-trace-otlp-grpc";
import { LangSmithSpanExporter } from "langsmith/otel";

const provider = new NodeTracerProvider();
const exporter = new LangSmithSpanExporter({
  apiKey: "your-langsmith-api-key",
  projectName: "my-project",
});
provider.addSpanProcessor(new BatchSpanProcessor(exporter));
provider.register();

const tracer = trace.getTracer("my-service");

const span = tracer.startSpan("my-operation");
span.setAttribute("user_id", "123");
// Your code here
span.end();
```

### OpenAI Agents SDK Integration
```python
# Python - automatic tracing with OpenAI Agents SDK
from agents import Agent, Runner
from langsmith.wrappers import wrap_openai

# Just enable tracing
import os
os.environ["LANGCHAIN_TRACING_V2"] = "true"
os.environ["LANGCHAIN_API_KEY"] = "your-key"

agent = Agent(name="Assistant", instructions="You are helpful")
result = await Runner.run(agent, "Hello!")
```

### Vercel AI SDK Integration
```typescript
// TypeScript - automatic tracing with Vercel AI SDK
import { openai } from "@ai-sdk/openai";
import { streamText } from "ai";
import { LangSmithTracer } from "langsmith/vercel";

const tracer = new LangSmithTracer({
  apiKey: process.env.LANGSMITH_API_KEY,
  projectName: "my-project",
});

const result = await streamText({
  model: openai("gpt-4o"),
  prompt: "Hello!",
  // Tracing automatically enabled when LANGCHAIN_TRACING_V2=true
});
```

### Regional Endpoints
```bash
# US (default)
LANGCHAIN_ENDPOINT=https://api.smith.langchain.com

# EU
LANGCHAIN_ENDPOINT=https://eu.api.smith.langchain.com
```
```python
# Python - explicit endpoint
client = Client(api_url="https://eu.api.smith.langchain.com", api_key="key")
```

---

## 3. Evaluation Frameworks

### Custom LLM-as-Judge Evaluator
```python
from langsmith.evaluation import StringEvaluator

def custom_grader(inputs: dict, outputs: dict, reference_outputs: dict) -> dict:
    # Your custom grading logic
    prediction = outputs.get("output", "")
    reference = reference_outputs.get("answer", "")
    
    # Simple exact match
    score = 1.0 if prediction.strip() == reference.strip() else 0.0
    
    return {
        "score": score,
        "value": "CORRECT" if score == 1.0 else "INCORRECT",
        "comment": f"Expected: {reference}, Got: {prediction}"
    }

evaluator = StringEvaluator(
    evaluation_name="Custom Exact Match",
    grading_function=custom_grader,
)

# Use with evaluate()
results = evaluate(
    my_chain,
    data="my-dataset",
    evaluators=[evaluator],
)
```

### OpenEvals Integration
```python
# Using pre-built evaluators from openevals
from openevals.llm import create_llm_as_judge
from openevals.json import create_json_match_evaluator

# LLM-as-judge for open-ended questions
llm_judge = create_llm_as_judge(
    model="openai:gpt-4o",
    prompt="Evaluate if the answer correctly addresses the question.\n\nQuestion: {inputs.question}\nAnswer: {outputs.output}\nReference: {reference_outputs.answer}",
    feedback_key="accuracy",
)

# JSON structure matching
json_evaluator = create_json_match_evaluator(
    schema={"type": "object", "properties": {"name": {"type": "string"}}},
    feedback_key="json_validity",
)

results = evaluate(
    my_chain,
    data="my-dataset",
    evaluators=[llm_judge, json_evaluator],
)
```

### RAG Correctness Evaluator
```python
from openevals.rag import create_rag_correctness_evaluator

rag_evaluator = create_rag_correctness_evaluator(
    model="openai:gpt-4o",
    # Evaluates: answer_relevance, groundedness, context_relevance
)

results = evaluate(
    rag_chain,
    data="rag-dataset",
    evaluators=[rag_evaluator],
)
```

### Multiple Evaluator Signatures
```python
# Python - evaluators can accept different signatures
def grader_v1(run, example):
    """Legacy signature: (run, example)"""
    return {"score": 1.0}

def grader_v2(inputs, outputs, reference_outputs):
    """Current signature: (inputs, outputs, reference_outputs)"""
    return {"score": 1.0}

def grader_v3(run_input, run_output, reference_output):
    """Alternative: (run_input, run_output, reference_output)"""
    return {"score": 1.0}

# All work with evaluate()
evaluators = [grader_v1, grader_v2, grader_v3]
```

---

## 4. Datasets and Test Cases

### Create Dataset (Python)
```python
from langsmith import Client

client = Client()
dataset = client.create_dataset(
    "My QA Dataset",
    description="Question-answer pairs for testing",
    data_type="kv",  # or "llm", "chat", etc.
)
```

### Create Dataset (TypeScript)
```typescript
import { Client } from "langsmith/client";

const client = new Client();
const dataset = await client.createDataset("My QA Dataset", {
  description: "Question-answer pairs for testing",
  dataType: "kv",
});
```

### Add Examples (Python)
```python
# Bulk create examples
client.create_examples(
    dataset_id=dataset.id,
    examples=[
        {"inputs": {"question": "What is LangChain?"}, "outputs": {"answer": "A framework for LLM apps"}},
        {"inputs": {"question": "What is LangGraph?"}, "outputs": {"answer": "A library for stateful agents"}},
        {"inputs": {"question": "What is LangSmith?"}, "outputs": {"answer": "A platform for LLM observability"}},
    ],
    splits=["train", "test"],  # Optional splits
)
```

### Add Examples (TypeScript)
```typescript
await client.createExamples({
  datasetId: dataset.id,
  examples: [
    { inputs: { question: "What is LangChain?" }, outputs: { answer: "A framework for LLM apps" } },
    { inputs: { question: "What is LangGraph?" }, outputs: { answer: "A library for stateful agents" } },
    { inputs: { question: "What is LangSmith?" }, outputs: { answer: "A platform for LLM observability" } },
  ],
});
```

### Convert Traces to Dataset
```python
# Python - export production traces as dataset
from langsmith import Client

client = Client()

# Get runs from production
runs = client.list_runs(
    project_name="production",
    execution_order=1,
    error=False,
    filter='eq(metadata.tenant_id, "tenant-123")',
    limit=1000,
)

# Create dataset from runs
dataset = client.create_dataset("Production QA", data_type="kv")
examples = []
for run in runs:
    examples.append({
        "inputs": run.inputs,
        "outputs": run.outputs,
        "metadata": run.extra,
    })

client.create_examples(dataset_id=dataset.id, examples=examples)
```

### Pytest Integration
```python
# tests/test_qa.py
import pytest
from langsmith import testing as t
from langsmith.evaluation import StringEvaluator
from my_app import qa_chain

def accuracy_evaluator(inputs, outputs, reference_outputs):
    return {"score": 1.0 if outputs["answer"] == reference_outputs["answer"] else 0.0}

@pytest.mark.langsmith
def test_qa_accuracy():
    # This will be run against a dataset in LangSmith
    pass

# Run with: pytest --langsmith --dataset-name="My QA Dataset"
```

---

## 5. Prompt Management and Versioning

### Push Prompt (Python)
```python
from langsmith import Client
from langchain_core.prompts import ChatPromptTemplate

client = Client()
prompt_template = ChatPromptTemplate.from_messages([
    ("system", "You are a helpful assistant."),
    ("human", "{question}"),
])

# Push with commit tags
url = client.push_prompt(
    "my-qa-prompt",
    object=prompt_template,
    commit_tags=["production", "v1.0"],
    commit_description="Initial production release",
    is_public=False,
    description="My QA prompt",
    readme="# My Prompt\n\nThis is a test prompt.",
    tags=["qa", "chat"],
)

# Update existing prompt
client.push_prompt(
    "my-qa-prompt",
    object=updated_prompt_template,
    commit_tags=["staging"],
)
```

### Push Prompt (TypeScript)
```typescript
import { Client } from "langsmith/client";

const client = new Client();

const url = await client.pushPrompt("my-qa-prompt", {
  object: promptTemplate,
  commitTags: ["production", "v1.0"],
  commitDescription: "Initial production release",
  isPublic: false,
  description: "My QA prompt",
  readme: "# My Prompt\n\nThis is a test prompt.",
  tags: ["qa", "chat"],
});
```

### Pull Prompt (Python)
```python
# Pull latest version
prompt = client.pull_prompt("my-qa-prompt")

# Pull specific commit
prompt = client.pull_prompt("my-qa-prompt:abc123def")

# Pull private prompt (owner = "-")
prompt = client.pull_prompt("-/my-qa-prompt")

# Pull with tenant handle
tenant_handle = client._get_settings().tenant_handle
prompt = client.pull_prompt(f"{tenant_handle}/my-qa-prompt", dangerously_pull_public_prompt=True)

# Pull with model config
prompt = client.pull_prompt("my-qa-prompt", include_model=True)
```

### Pull Prompt (TypeScript)
```typescript
// Pull latest
const prompt = await client.pullPrompt("my-qa-prompt");

// Pull specific commit
const prompt = await client.pullPrompt("my-qa-prompt:abc123def");

// Pull private prompt
const prompt = await client.pullPrompt("-/my-qa-prompt");

// Pull with tenant handle
const settings = await client.getSettings();
const prompt = await client.pullPrompt(
  `${settings.tenant_handle}/my-qa-prompt`,
  { dangerouslyPullPublicPrompt: true }
);

// Pull specific commit with model
const promptCommit = await client.pullPromptCommit(
  "my-qa-prompt:abc123def",
  { includeModel: true }
);
```

### Prompt Hub Integration
```python
# Use prompts from LangChain Hub
from langchain import hub

# Pull community prompt
prompt = hub.pull("rlm/rag-prompt")

# Or with LangSmith client
prompt = client.pull_prompt("rlm/rag-prompt")
```

---

## 6. Monitoring Dashboards and Alerts

### Dashboard Features (LangSmith UI)
- **Traces**: View all runs with filters (project, time, status, tags)
- **Metrics**: Latency, token usage, error rates, cost
- **Comparison**: Compare runs across experiments
- **Annotations**: Human feedback overlay on traces

### Programmatic Metrics Access
```python
# Python - export runs for analysis
import pandas as pd

runs = client.list_runs(
    project_name="production",
    start_time="2024-01-01",
    end_time="2024-01-31",
    limit=10000,
)

df = pd.DataFrame([{
    "id": r.id,
    "name": r.name,
    "latency_ms": r.latency_ms,
    "total_tokens": r.total_tokens,
    "error": r.error,
    "tags": r.tags,
    "metadata": r.extra,
} for r in runs])

# Analyze latency percentiles
print(df["latency_ms"].describe())
print(df["latency_ms"].quantile([0.5, 0.95, 0.99]))
```

### Prometheus/JSON Metrics API
```bash
# Get metrics in Prometheus format
curl -H "X-Api-Key: $LANGSMITH_API_KEY" \
     https://api.smith.langchain.com/v1/metrics/prometheus

# Get metrics as JSON
curl -H "X-Api-Key: $LANGSMITH_API_KEY" \
     https://api.smith.langchain.com/v1/metrics/json
```

### Alerting with Slack
```python
# Configure alerts in LangSmith UI or via API
# Alert on: error rate > 5%, p99 latency > 10s, cost > $100/day
# Notifications: Slack, PagerDuty, Email, Webhook
```

---

## 7. A/B Testing and Experimentation

### Comparative Experiments API
```python
from langsmith import evaluate

# Run two variants
results_a = evaluate(
    chain_a,
    data="test-dataset",
    evaluators=[accuracy_evaluator],
    experiment_prefix="variant-a",
)

results_b = evaluate(
    chain_b,
    data="test-dataset",
    evaluators=[accuracy_evaluator],
    experiment_prefix="variant-b",
)

# Compare in LangSmith UI: Experiments tab -> Compare
```

### Pairwise Evaluation
```python
from openevals.pairwise import create_pairwise_evaluator

pairwise = create_pairwise_evaluator(
    model="openai:gpt-4o",
    prompt="Which answer is better?\n\nQuestion: {inputs.question}\nAnswer A: {outputs_a.answer}\nAnswer B: {outputs_b.answer}",
    feedback_key="preference",
)

# Compare two experiment runs
comparison = pairwise(
    outputs_a=results_a,
    outputs_b=results_b,
)
```

### Annotation Queues
```python
# Create annotation queue for human review
queue = client.create_annotation_queue(
    name="QA Review Queue",
    description="Review model outputs for quality",
    rubric="""
Rate each response:
1. Accuracy (1-5)
2. Helpfulness (1-5)
3. Tone (1-5)
""",
    data="test-dataset",
)

# Annotators review in LangSmith UI
# Results fed back as feedback for training
```

### UI Comparison View
In LangSmith UI:
1. Go to **Experiments** tab
2. Select multiple experiments
3. Click **Compare** to see side-by-side diff
4. Filter by evaluator scores, latency, cost

---

## 8. Human Feedback Collection

### Feedback Configuration Types
```python
from langsmith.schemas import FeedbackConfig, FeedbackSourceType

# Continuous (1-5 stars, thumbs up/down)
continuous_config = FeedbackConfig(
    type="continuous",
    min_value=1,
    max_value=5,
    description="Rate helpfulness 1-5",
)

# Categorical (correct/incorrect/partial)
categorical_config = FeedbackConfig(
    type="categorical",
    categories=[
        {"value": 1.0, "label": "CORRECT"},
        {"value": 0.5, "label": "PARTIAL"},
        {"value": 0.0, "label": "INCORRECT"},
    ],
)

# Freeform text
freeform_config = FeedbackConfig(
    type="freeform",
    description="Any comments?",
)
```

### Annotation Queues with Rubrics
```python
queue = client.create_annotation_queue(
    name="Code Review",
    description="Review generated code for correctness",
    rubric="""
## Code Review Rubric

### Correctness (Required)
- [ ] Compiles without errors
- [ ] Passes all test cases
- [ ] Handles edge cases

### Style (Optional)
- [ ] Follows style guide
- [ ] Good variable names
- [ ] Adequate comments

### Security (Required)
- [ ] No SQL injection vulnerabilities
- [ ] No hardcoded secrets
- [ ] Proper input validation
""",
    data="code-generation-dataset",
)
```

### Feedback API
```python
# Submit feedback programmatically
client.create_feedback(
    run_id="run-uuid",
    key="helpfulness",
    score=4.0,
    comment="Good but could be more concise",
    feedback_source_type=FeedbackSourceType.API,
    source_info={"user_id": "user-123"},
    feedback_config=continuous_config,
)
```

---

## 9. CI/CD Integration

### GitHub Actions Workflow
```yaml
# .github/workflows/eval.yml
name: LLM Evaluation

on:
  push:
    branches: [main]
  pull_request:
    branches: [main]

jobs:
  evaluate:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      
      - name: Set up Python
        uses: actions/setup-python@v5
        with:
          python-version: '3.11'
      
      - name: Install dependencies
        run: |
          pip install -r requirements.txt
          pip install langsmith
      
      - name: Run evaluation
        env:
          LANGSMITH_API_KEY: ${{ secrets.LANGSMITH_API_KEY }}
          LANGSMITH_PROJECT: ${{ github.repository }}-pr-${{ github.event.number }}
        run: |
          python -m pytest tests/ --langsmith --dataset-name="regression-test"
      
      - name: Comment PR with results
        if: github.event_name == 'pull_request'
        uses: actions/github-script@v7
        with:
          script: |
            // Post evaluation summary to PR
```

### LangSmith Control Plane API for Deployment
```python
# Trigger deployment after successful eval
import requests

def deploy_to_production(experiment_id: str):
    """Deploy best model from experiment"""
    # Get best run from experiment
    runs = client.list_runs(project_name=experiment_id)
    best_run = max(runs, key=lambda r: r.feedback_stats.get("accuracy", 0))
    
    # Deploy via Control Plane API
    response = requests.post(
        "https://api.host.langchain.com/v2/deployments",
        headers={
            "X-Api-Key": os.environ["LANGSMITH_API_KEY"],
            "X-Tenant-Id": os.environ["LANGSMITH_WORKSPACE_ID"],
        },
        json={
            "name": f"prod-{experiment_id}",
            "source": "github",
            "source_config": {
                "repo_url": "https://github.com/org/repo",
                "deployment_type": "prod",
            },
            "secrets": [{"name": "MODEL_VERSION", "value": best_run.id}],
        },
    )
    return response.json()
```

---

## 10. Enterprise Features

### RBAC (Role-Based Access Control)
| Role | Organization Level | Workspace Level |
|------|-------------------|-----------------|
| Owner | Full access, billing | Full access |
| Admin | Manage members, settings | Manage members, settings |
| Developer | Create projects, runs | Create projects, runs |
| Viewer | Read-only | Read-only |

### SAML/OIDC SSO Configuration
```yaml
# Configure in LangSmith UI: Settings -> SSO
# Supported providers: Okta, Azure AD, Google Workspace, Auth0, custom SAML/OIDC

# Example SAML config:
sso:
  provider: "saml"
  entity_id: "https://your-org.okta.com"
  sso_url: "https://your-org.okta.com/app/sso/saml"
  certificate: "-----BEGIN CERTIFICATE-----..."
  attribute_mapping:
    email: "email"
    name: "displayName"
    groups: "groups"
```

### Data Residency Regions
| Region | Control Plane | Data Storage |
|--------|---------------|--------------|
| US (Virginia) | `api.smith.langchain.com` | US East |
| EU (Frankfurt) | `eu.api.smith.langchain.com` | EU Central |
| Self-hosted | Your infrastructure | Your choice |

### Audit Logging
```python
# Access audit logs via API
audit_logs = client.list_audit_logs(
    start_time="2024-01-01",
    end_time="2024-01-31",
    actor_id="user-123",  # Optional filter
    action="create_dataset",  # Optional filter
)
```

### Workspace Isolation
```python
# Create isolated workspace for team/project
workspace = client.create_workspace(
    name="ml-team-prod",
    description="Production workspace for ML team",
)

# Scoped API key for workspace
api_key = client.create_api_key(
    workspace_id=workspace.id,
    name="ml-team-prod-key",
    scopes=["traces:write", "datasets:read", "experiments:write"],
)
```

## Official documentation refresh (verified 2026)

| Topic | Official page (full URL) | What changed / what it authorises |
|---|---|---|
| Tracing setup | https://docs.langchain.com/langsmith/annotate-code | Tracing is enabled with `LANGSMITH_TRACING=true` and `LANGSMITH_API_KEY`; `tracing_context(enabled=...)` in Python or `tracingEnabled` in JavaScript overrides it at runtime. |
| Conditional tracing | https://docs.langchain.com/langsmith/conditional-tracing | Priority is `tracing_context(enabled=...)`, then `ls.configure(enabled=...)`, then environment variables; `RunTree` posts regardless of these switches. |
| Evaluation | https://docs.langchain.com/langsmith/evaluation | LangSmith distinguishes offline evaluation on curated datasets from online evaluation on production traces. |
| Datasets | https://docs.langchain.com/langsmith/manage-datasets | Datasets are versioned, and examples are added to a specific dataset version. |
| Prompt and Context Hub | https://docs.langchain.com/langsmith/prompt-context-hub | Prompts and versioned contexts are managed together with environments and the public prompt hub; the `langchainhub` package is deprecated in favour of the `langsmith` package. |
| Dashboards | https://docs.langchain.com/langsmith/dashboards | Prebuilt dashboards are generated per agent environment; custom dashboards depend on the region and on whether the install queries SmithDB or ClickHouse. |
| Cost tracking | https://docs.langchain.com/langsmith/cost-tracking | Cost is derived from token counts and model prices automatically, or submitted manually on any run; the breakdown separates input, output and other costs. |

### Corrections and current facts

- The environment variable block at the top of this file should use the `LANGSMITH_` prefix. Current documentation uses `LANGSMITH_TRACING`, `LANGSMITH_API_KEY`, `LANGSMITH_ENDPOINT`, `LANGSMITH_PROJECT` and `LANGSMITH_WORKSPACE_ID`, plus `LANGSMITH_AGENT_ID` and `LANGSMITH_AGENT_ENVIRONMENT` when traces are routed to an agent environment.
- `LANGCHAIN_TRACING_V2` appears in the OpenAI Agents SDK and Vercel AI SDK sections and is not the name used in the current documentation.
- Regional endpoints are set with `LANGSMITH_ENDPOINT`; the values themselves are unchanged, for example `https://api.smith.langchain.com` and `https://eu.api.smith.langchain.com`.
- Prompt retrieval through `from langchain import hub` is the deprecated `langchainhub` path. The documented route is the `langsmith` package with `client.push_prompt(...)` and `client.pull_prompt(...)`, and prompts now live alongside versioned contexts.
- Evaluation is presented here only as a single offline flow. The platform documentation separates offline experiments from online evaluators that run automatically on production traces, with failing traces added back to a dataset to close the loop.
- Datasets are versioned objects in the current platform, so a regression suite should pin a dataset version rather than the dataset name alone.
- Cost data is available per run and per thread. Thread-level token and cost totals require the thread metadata on child runs, not only on the root run.

### What to change in your code

- Replace every `LANGCHAIN_*` tracing variable with the documented `LANGSMITH_*` names and add `LANGSMITH_AGENT_ID` and `LANGSMITH_AGENT_ENVIRONMENT` where traces belong to an agent environment.
- Replace `from langchain import hub` with the `langsmith` client prompt calls, and state that `langchainhub` is deprecated.
- Mark the evaluation section as offline, and add a short online-evaluation subsection describing evaluators that run on live traffic.
- Pin dataset versions in regression suites and note the thread-metadata requirement for thread-level cost and token reporting.

```python
import os
from langsmith import Client

os.environ["LANGSMITH_TRACING"] = "true"
os.environ["LANGSMITH_API_KEY"] = os.environ["SM_LANGSMITH_KEY"]

client = Client()
prompt = client.pull_prompt("my-qa-prompt")
```