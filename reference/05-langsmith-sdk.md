# LangSmith SDK Documentation Reference

## 1. Client Initialization

### Python

```python
# Basic initialization - uses LANGSMITH_ENDPOINT and LANGSMITH_API_KEY from environment
from langsmith import Client

client = Client()

# Explicit configuration
client = Client(
    api_url="https://api.smith.langchain.com",  # or "https://eu.api.smith.langchain.com" for EU
    api_key="your-api-key",
    max_concurrency=10,  # Max concurrent requests
    max_retries=6,       # Max retries for transient failures
)

# Async client
from langsmith import AsyncClient

async_client = AsyncClient(
    api_url="https://api.smith.langchain.com",
    api_key="your-api-key",
)
```

### TypeScript

```typescript
import { Client } from "langsmith/client";

// Basic initialization - uses LANGSMITH_ENDPOINT and LANGSMITH_API_KEY from environment
const client = new Client();

// Explicit configuration
const client = new Client({
  apiUrl: "https://api.smith.langchain.com",  // or "https://eu.api.smith.langchain.com" for EU
  apiKey: "your-api-key",
  callerOptions: {
    maxConcurrency: 10,   // Max concurrent requests (default: Infinity)
    maxRetries: 6,        // Max retries (default: 4)
  },
});
```

### Environment Variables (Both Languages)

```bash
# Required
LANGSMITH_TRACING=true
LANGSMITH_API_KEY=<your-api-key>
LANGSMITH_ENDPOINT=https://api.smith.langchain.com
# For EU: LANGSMITH_ENDPOINT=https://eu.api.smith.langchain.com

# Optional
LANGSMITH_PROJECT=My Project Name  # Defaults to "default"
LANGSMITH_WORKSPACE_ID=<workspace-id>  # Required for org-scoped API keys
```

### Resolution Order (for self-hosted)
1. Constructor arguments (`api_url`/`apiUrl`, `workspace_id`/`workspaceId`)
2. `LANGSMITH_ENDPOINT` / `LANGSMITH_WORKSPACE_ID`
3. Legacy `LANGCHAIN_ENDPOINT` / `LANGCHAIN_WORKSPACE_ID`
4. Profile settings
5. Default: `https://api.smith.langchain.com`

---

## 2. Tracing API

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

### RunTree - Manual Tracing (TypeScript)

```typescript
import { RunTree, RunTreeConfig } from "langsmith";

const parentRunConfig: RunTreeConfig = {
  name: "My Chat Bot",
  run_type: "chain",
  inputs: { text: "Summarize this morning's meetings." },
  project_name: "my-project"
};

const parentRun = new RunTree(parentRunConfig);
await parentRun.postRun();

const childLlmRun = await parentRun.createChild({
  name: "My Proprietary LLM",
  run_type: "llm",
  inputs: {
    prompts: ["You are an AI Assistant. Summarize this morning's meetings."],
  },
});
await childLlmRun.postRun();
await childLlmRun.end({
  outputs: {
    generations: ["I should use the transcript_loader tool..."],
  },
});
await childLlmRun.patchRun();

const childToolRun = await parentRun.createChild({
  name: "transcript_loader",
  run_type: "tool",
  inputs: { date: "2024-01-15", content_type: "meeting_transcripts" },
});
await childToolRun.postRun();
await childToolRun.end({ outputs: { meetings: ["Meeting1 notes.."] } });
await childToolRun.patchRun();

const childChainRun = await parentRun.createChild({
  name: "Unreliable Component",
  run_type: "tool",
  inputs: { input: "Summarize these notes..." },
});
await childChainRun.postRun();

try {
  throw new Error("Something went wrong");
} catch (e) {
  await childChainRun.end({ error: `I errored again ${e.message}` });
  await childChainRun.patchRun();
}

await parentRun.end({ outputs: { output: ["The meeting notes are..."] } });
await parentRun.patchRun();
```

### client.create_run (Python)

```python
from langsmith import Client

client = Client()

# Create a run directly (returns None)
client.create_run(
    name="My Custom Run",
    inputs={"query": "What is the weather?"},
    run_type="chain",
    project_name="my-project",
    # Optional fields:
    revision_id="abc123",
    extra={"metadata": {"user_id": "123"}},
)
```

---

## 3. Evaluation API

### Basic Evaluation (Python)

```python
from langsmith.evaluation import StringEvaluator
from langsmith import Client

client = Client()

def jaccard_chars(output: str, answer: str) -> float:
    """Naive Jaccard similarity between two strings."""
    prediction_chars = set(output.strip().lower())
    answer_chars = set(answer.strip().lower())
    intersection = prediction_chars.intersection(answer_chars)
    union = prediction_chars.union(answer_chars)
    return len(intersection) / len(union)

def grader(run_input: str, run_output: str, answer: str = None) -> dict:
    if answer is None:
        return {"score": 0.5, "value": "AMBIGUOUS"}
    score = jaccard_chars(run_output, answer)
    return {
        "score": score,
        "value": "CORRECT" if score > 0.9 else "INCORRECT"
    }

evaluator = StringEvaluator(
    evaluation_name="Jaccard",
    grading_function=grader
)

# Evaluate runs
runs = client.list_runs(
    project_name="my_project",
    execution_order=1,
    error=False,
)
for run in runs:
    client.evaluate_run(run, evaluator)
```

### evaluate() Function (Python)

```python
from langsmith import evaluate
from langsmith.evaluation import RunEvaluator

# Using a callable target with a dataset
def my_llm_chain(input: dict) -> dict:
    # Your LLM chain logic here
    return {"output": "response"}

results = evaluate(
    my_llm_chain,
    data="my-dataset-name",
    # Pass evaluator callables (see 04-langsmith-platform.md for grader examples)
    evaluators=[accuracy_evaluator, safety_evaluator],
    experiment_prefix="my-experiment",
    metadata={"version": "1.0"},
    max_concurrency=5,
)
```

### evaluate() Function (TypeScript)

```typescript
import { evaluate } from "langsmith/evaluation";

const results = await evaluate({
  target: async (input) => {
    // Your LLM chain logic
    return { output: "response" };
  },
  data: "my-dataset-name",
  evaluators: [
    {
      name: "accuracy",
      // evaluator config
    }
  ],
  experimentPrefix: "my-experiment",
  metadata: { version: "1.0" },
  maxConcurrency: 5,
});
```

### Existing Experiment Evaluation

```python
# Evaluate existing experiment (no new predictions)
from langsmith import evaluate

results = evaluate(
    existing_experiment="experiment-name-or-id",
    evaluators=[...],
    load_nested=True,  # Include child runs
)
```

### Experiment Class

```python
from langsmith.evaluation import Experiment

# Create experiment manually
experiment = Experiment(
    name="my-experiment",
    dataset_name="my-dataset",
    description="Test experiment",
    metadata={"model": "gpt-4"},
)

# Run evaluators on experiment
experiment.add_evaluator(my_evaluator)
await experiment.run()
```

---

## 4. Dataset API

### Create Dataset

```python
# Python
from langsmith import Client

client = Client()
dataset = client.create_dataset(
    "My Dataset",
    description="A test dataset",
    data_type="kv",  # or "llm", "chat", etc.
)
```

```typescript
// TypeScript
import { Client } from "langsmith/client";

const client = new Client();
const dataset = await client.createDataset("My Dataset", {
  description: "A test dataset",
  dataType: "kv",
});
```

### Create Examples

```python
# Python - Using create_examples (batch)
client.create_examples(
    dataset_id=dataset.id,
    examples=[
        {"inputs": {"question": "Q1"}, "outputs": {"answer": "A1"}},
        {"inputs": {"question": "Q2"}, "outputs": {"answer": "A2"}},
    ],
    splits=["train", "test"],  # Optional splits
)

# Python - Legacy create_example (single)
for i in range(10):
    client.create_example(
        inputs={"question": f"Q{i}"},
        outputs={"answer": f"A{i}"},
        dataset_id=dataset.id,
        metadata={"source": "synthetic"},
    )
```

```typescript
// TypeScript
await client.createExamples({
  datasetId: dataset.id,
  examples: [
    { inputs: { question: "Q1" }, outputs: { answer: "A1" } },
    { inputs: { question: "Q2" }, outputs: { answer: "A2" } },
  ],
});
```

### List Examples

```python
# Python
examples = client.list_examples(
    dataset_id=dataset.id,
    # Or by name: dataset_name="My Dataset"
    splits=["train", "test"],
    offset=0,
    limit=100,
    metadata={"source": "synthetic"},
    filter='and(not(has(metadata, \'{"foo": "bar"}\')), exists(metadata, "tenant_id"))',
    include_attachments=True,
    as_of="2024-01-01T00:00:00Z",  # Version at timestamp
)

# Iterate (returns iterator)
for example in examples:
    print(example.inputs, example.outputs)
```

```typescript
// TypeScript
const examples = await client.listExamples({
  datasetId: dataset.id,
  splits: ["train", "test"],
  limit: 100,
  offset: 0,
});
```

---

## 5. Prompt API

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
    "my-prompt-name",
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
    "my-prompt-name",
    object=updated_prompt_template,
    commit_tags=["staging"],
)
```

### Push Prompt (TypeScript)

```typescript
import { Client } from "langsmith/client";

const client = new Client();

const url = await client.pushPrompt("my-prompt-name", {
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
prompt = client.pull_prompt("my-prompt-name")

# Pull specific commit
prompt = client.pull_prompt("my-prompt-name:abc123def")

# Pull private prompt (owner = "-")
prompt = client.pull_prompt("-/my-prompt-name")

# Pull with tenant handle
tenant_handle = client._get_settings().tenant_handle
prompt = client.pull_prompt(f"{tenant_handle}/my-prompt-name", dangerously_pull_public_prompt=True)

# Pull with model config
prompt = client.pull_prompt("my-prompt-name", include_model=True)
```

### Pull Prompt (TypeScript)

```typescript
// Pull latest
const prompt = await client.pullPrompt("my-prompt-name");

// Pull specific commit
const prompt = await client.pullPrompt("my-prompt-name:abc123def");

// Pull private prompt
const prompt = await client.pullPrompt("-/my-prompt-name");

// Pull with tenant handle
const settings = await client.getSettings();
const prompt = await client.pullPrompt(
  `${settings.tenant_handle}/my-prompt-name`,
  { dangerouslyPullPublicPrompt: true }
);

// Pull specific commit
const promptCommit = await client.pullPromptCommit(
  "my-prompt-name:abc123def",
  { includeModel: true }
);
```

### Delete Prompt

```python
client.delete_prompt("my-prompt-name")
```

---

## 6. Feedback API

### Create Feedback (Python)

```python
from langsmith import Client
from langsmith.schemas import FeedbackSourceType

client = Client()

# Basic feedback
client.create_feedback(
    run_id="run-uuid",
    key="correctness",
    score=1.0,  # or 0.0-1.0
    comment="Correct answer",
    feedback_source_type=FeedbackSourceType.API,  # or MODEL
    source_info={"user_id": "123"},
)

# Feedback with correction
client.create_feedback(
    run_id="run-uuid",
    key="accuracy",
    score=0.5,
    correction="The correct answer is X",
    value="PARTIAL",
    feedback_config={
        "type": "categorical",
        "categories": [
            {"value": 1.0, "label": "CORRECT"},
            {"value": 0.5, "label": "PARTIAL"},
            {"value": 0.0, "label": "INCORRECT"},
        ],
    },
    feedback_source_type=FeedbackSourceType.MODEL,
    source_info={"model": "gpt-4", "eval_run_id": "eval-run-uuid"},
    session_id="project-uuid",
)

# Idempotent creation with feedback_id
client.create_feedback(
    run_id="run-uuid",
    key="helpfulness",
    score=0.8,
    feedback_id="fixed-uuid-for-idempotency",  # Same ID = update
)
```

### Create Feedback (TypeScript)

```typescript
import { Client, FeedbackSourceType } from "langsmith/client";

const client = new Client();

await client.createFeedback({
  runId: "run-uuid",
  key: "correctness",
  score: 1.0,
  comment: "Correct answer",
  feedbackSourceType: FeedbackSourceType.API,
  sourceInfo: { userId: "123" },
});

// With correction and config
await client.createFeedback({
  runId: "run-uuid",
  key: "accuracy",
  score: 0.5,
  correction: "The correct answer is X",
  value: "PARTIAL",
  feedbackConfig: {
    type: "categorical",
    categories: [
      { value: 1.0, label: "CORRECT" },
      { value: 0.5, label: "PARTIAL" },
      { value: 0.0, label: "INCORRECT" },
    ],
  },
  feedbackSourceType: FeedbackSourceType.MODEL,
  sourceInfo: { model: "gpt-4" },
});
```

### List/Read Feedback

```python
# Python - List feedback
feedbacks = client.list_feedback(
    run_ids=["run-uuid-1", "run-uuid-2"],
    feedback_key=["correctness", "accuracy"],
    feedback_source_type=[FeedbackSourceType.API, FeedbackSourceType.MODEL],
    limit=100,
)

# Read single feedback
feedback = client.read_feedback("feedback-uuid")
```

```typescript
// TypeScript - List feedback
const feedbacks = await client.listFeedback({
  runIds: ["run-uuid-1", "run-uuid-2"],
  feedbackKey: ["correctness", "accuracy"],
  feedbackSourceType: [FeedbackSourceType.API, FeedbackSourceType.MODEL],
  limit: 100,
});

// Read single
const feedback = await client.readFeedback("feedback-uuid");
```

### Feedback Stats (Evaluation Context)

```python
from langsmith.evaluation import StringEvaluator

def grader(run_input, run_output, reference_output) -> dict:
    # ... compute score ...
    return {"score": score, "value": label}

evaluator = StringEvaluator(
    evaluation_name="My Evaluator",
    grading_function=grader
)

# Evaluator results automatically create feedback
# Feedback is linked to the evaluator run via source_run_id
```

---

## 7. Batch Operations & Async Patterns

### Async Client (Python)

```python
from langsmith import AsyncClient
import asyncio

async_client = AsyncClient()

# Async operations
dataset = await async_client.create_dataset("Async Dataset")
examples = await async_client.create_examples(
    dataset_id=dataset.id,
    examples=[...],
)

# Async evaluation
from langsmith import aevaluate

results = await aevaluate(
    my_chain,
    data="my-dataset",
    evaluators=[...],
)
```

### Async Client (TypeScript)

```typescript
import { Client } from "langsmith/client";

// TypeScript Client is async by default
const client = new Client();

const dataset = await client.createDataset("Async Dataset");
await client.createExamples({ datasetId: dataset.id, examples: [...] });

// awaitPendingTraceBatches - flush pending traces (useful in serverless)
await client.awaitPendingTraceBatches();
```

### Batch Operations

```python
# Python - Batch create examples (single API call)
client.create_examples(
    dataset_id=dataset.id,
    examples=[
        {"inputs": {"q": f"Q{i}"}, "outputs": {"a": f"A{i}"}}
        for i in range(1000)
    ],
    max_concurrency=3,  # Control parallelism
)

# Python - Batch create runs
runs = [
    {"name": f"Run {i}", "inputs": {"q": f"Q{i}"}, "run_type": "chain"}
    for i in range(100)
]
# Use create_run in a loop with concurrency control
```

```typescript
// TypeScript - Batch operations handled automatically
await client.createExamples({
  datasetId: dataset.id,
  examples: Array.from({ length: 1000 }, (_, i) => ({
    inputs: { q: `Q${i}` },
    outputs: { a: `A${i}` }
  }))
});
```

### Streaming Output (Sandbox)

```python
# Python - Async streaming
from langsmith.sandbox import AsyncSandboxClient

async with AsyncSandboxClient() as client:
    async with await client.sandbox(snapshot_id=snapshot.id) as sb:
        handle = await sb.run("python train.py", timeout=600, wait=False)
        async for chunk in handle:
            print(chunk.data, end="")
        result = await handle.result
```

```typescript
// TypeScript - Streaming with CommandHandle
const handle = await sandbox.run("python train.py", {
  wait: false,
  timeout: 600,
});

for await (const chunk of handle) {
  if (chunk.stream === "stdout") {
    process.stdout.write(chunk.data);
  } else {
    process.stderr.write(chunk.data);
  }
}

const result = await handle.result;
console.log(`Exit code: ${result.exit_code}`);
```

---

## 8. Error Handling & Retries

### Retry Configuration

```python
# Python - Client level
client = Client(
    max_retries=6,  # Default: 3
)

# Python - AsyncClient
async_client = AsyncClient(
    max_retries=6,
    timeout=30.0,  # or (connect_timeout, read_timeout)
)
```

```typescript
// TypeScript - Client level
const client = new Client({
  callerOptions: {
    maxRetries: 6,  // Default: 4
    maxConcurrency: 10,
  },
});

// Sandbox client
import { SandboxClient } from "langsmith/sandbox";
const sandboxClient = new SandboxClient({
  maxRetries: 3,
  maxConcurrency: 10,
});
```

### Retry Behavior

- **Retryable statuses**: 408, 425, 429, 500, 502, 503, 504
- **Backoff**: Randomized exponential backoff
- **Non-retryable**: Cancellation, timeout/abort errors, non-retryable HTTP statuses
- **Trace ingestion**: Separate caller with rate-limit hook and concurrency limits
- **Exhausted batches**: Logged and swallowed (not requeued forever)

### Error Handling in RunTree

```python
from langsmith.run_trees import RunTree

child_run = parent_run.create_child(name="risky", run_type="tool", inputs={})
child_run.post()

try:
    # risky operation
    result = do_something_risky()
    child_run.end(outputs={"result": result})
except Exception as e:
    child_run.end(error=str(e))
    # Optionally re-raise
    raise
finally:
    child_run.patch()
```

---

## 9. Custom Metadata & Tags

### RunTree Metadata & Tags

```python
from langsmith.run_trees import RunTree

run = RunTree(name="My Run", run_type="chain", inputs={})

# Add tags
run.add_tags("tag1")
run.add_tags(["tag2", "tag3"])

# Add metadata
run.add_metadata({"user_id": "123", "session": "abc"})
run.add_metadata({"custom_field": "value"})

# Metadata lives under extra.metadata
# Tags are simple strings
```

### traceable Decorator Metadata

```python
@traceable
def my_function(input: str) -> str:
    return process(input)

# Pass metadata/tags at call time
my_function(
    "test input",
    langsmith_extra={
        "metadata": {"user_id": "123", "request_id": "req-456"},
        "tags": ["production", "api"],
        "project_name": "custom-project",
        "client": custom_client,  # Override client
    }
)
```

### Inheritance Behavior

- **Metadata**: Parent metadata merged first, child keys overwrite parent
- **Tags**: Accumulated by tracing wrappers (not automatically inherited in direct child creation)
- **Distributed tracing**: `dotted_order` extended for child runs

---

## 10. Self-Hosted Deployment Configuration

### Environment Variables

```bash
# Required
export LANGSMITH_TRACING=true
export LANGSMITH_API_KEY=<your-api-key>
export LANGSMITH_ENDPOINT=https://your-self-hosted-instance.com
# For EU cloud: export LANGSMITH_ENDPOINT=https://eu.api.smith.langchain.com

# Optional
export LANGSMITH_PROJECT=my-project
export LANGSMITH_WORKSPACE_ID=<workspace-id>  # For org-scoped keys
```

### Client Configuration (Explicit)

```python
# Python
client = Client(
    api_url="https://your-self-hosted-instance.com",
    api_key="your-api-key",
    # workspace_id="your-workspace-id",  # If needed
)

async_client = AsyncClient(
    api_url="https://your-self-hosted-instance.com",
    api_key="your-api-key",
)
```

```typescript
// TypeScript
const client = new Client({
  apiUrl: "https://your-self-hosted-instance.com",
  apiKey: "your-api-key",
  // workspaceId: "your-workspace-id",
});
```

### Sandbox Client (Self-Hosted)

```python
# Python
from langsmith.sandbox import SandboxClient

client = SandboxClient(
    api_endpoint="https://your-self-hosted-instance.com/v2/sandboxes",
    api_key="your-api-key",
    timeout=30.0,
)
```

```typescript
// TypeScript
import { SandboxClient } from "langsmith/sandbox";

const client = new SandboxClient({
  apiEndpoint: "https://your-self-hosted-instance.com/v2/sandboxes",
  apiKey: "your-api-key",
  maxRetries: 3,
  maxConcurrency: 10,
});
```

### Configuration Priority

1. **Constructor arguments** - Cleanest for per-client self-hosted targeting
2. **LANGSMITH_ENDPOINT** / **LANGSMITH_WORKSPACE_ID**
3. Legacy **LANGCHAIN_ENDPOINT** / **LANGCHAIN_WORKSPACE_ID**
4. Profile settings
5. Default: `https://api.smith.langchain.com`

---

## Quick Reference: Key Imports

```python
# Python
from langsmith import Client, AsyncClient, traceable, evaluate, aevaluate
from langsmith.run_trees import RunTree
from langsmith.evaluation import StringEvaluator, RunEvaluator, Experiment
from langsmith.schemas import FeedbackSourceType, FeedbackConfig
from langsmith.wrappers import wrap_openai
from langsmith.sandbox import SandboxClient, AsyncSandboxClient
```

```typescript
// TypeScript
import { 
  Client, 
  traceable, 
  evaluate,
  RunTree, 
  RunTreeConfig,
  FeedbackSourceType,
  FeedbackConfig,
  SandboxClient 
} from "langsmith/client";
import { wrapOpenAI } from "langsmith/wrappers";
```

---

## Common Patterns

### Tracing a Custom Chain
```python
@traceable(run_type="chain", name="My Custom Chain")
def my_chain(input: dict) -> dict:
    # Step 1: Retrieve
    docs = retrieve(input["question"])
    
    # Step 2: Generate
    answer = generate(docs, input["question"])
    
    return {"answer": answer, "sources": docs}
```

### Evaluation Pipeline
```python
# 1. Create dataset
dataset = client.create_dataset("QA Dataset")

# 2. Add examples
client.create_examples(dataset_id=dataset.id, examples=qa_pairs)

# 3. Define evaluators
evaluators = [
    StringEvaluator(name="accuracy", grading_function=accuracy_grader),
    StringEvaluator(name="hallucination", grading_function=hallucination_grader),
]

# 4. Run evaluation
results = evaluate(my_chain, data=dataset.id, evaluators=evaluators)

# 5. View in LangSmith UI or analyze results
print(results)
```

### Production Feedback Loop
```python
# Log user feedback
def log_user_feedback(run_id: str, helpful: bool, comment: str = ""):
    client.create_feedback(
        run_id=run_id,
        key="helpfulness",
        score=1.0 if helpful else 0.0,
        comment=comment,
        feedback_source_type=FeedbackSourceType.API,
        source_info={"source": "user_feedback"},
    )

# Use feedback for model improvement
feedback = list(client.list_feedback(feedback_key=["helpfulness"], feedback_source_type=[FeedbackSourceType.API]))
```

## Official documentation refresh (verified 2026)

| Topic | Official page (full URL) | What changed / what it authorises |
|---|---|---|
| SDK reference index | https://docs.langchain.com/langsmith/reference.md | The authoritative SDK references now live on `reference.langchain.com`, split into Python, JavaScript/TypeScript, Go and Java, alongside LangGraph SDK and deployment API references. |
| Python SDK reference | https://reference.langchain.com/python/langsmith | Public classes include `Client`, `AsyncClient`, `RunTree`, `LangSmithSecret`, `AgentAddress`, `DatasetVersion` and the typed error hierarchy such as `LangSmithRateLimitError` and `LangSmithAuthError`. |
| JavaScript SDK reference | https://reference.langchain.com/javascript/langsmith | The TypeScript package exposes `Client`, `RunTree`, `AgentAddress`, `StringEvaluator` and `Sandbox`, alongside the API error classes. |
| Conditional tracing | https://docs.langchain.com/langsmith/conditional-tracing | `tracing_context(enabled=...)` overrides the global setting in Python, and `tracingEnabled` does the same per function in TypeScript. |
| Secret redaction | https://docs.langchain.com/langsmith/redact-secrets | `LangSmithSecret` marks a credential for redaction and `create_secret_anonymizer` detects common secret formats before upload. |
| Prompt management | https://docs.langchain.com/langsmith/manage-prompts-programmatically | Prompts are pushed and pulled with the `langsmith` client; the separate `langchainhub` package is deprecated. |

### Corrections and current facts

- The `Client` constructor accepts `workspace_id`, and the documentation states it must be supplied for API keys scoped to multiple workspaces. This file mentions the argument only in a commented line.
- The error handling section lists HTTP statuses but not the typed exceptions the SDK now exposes, including `LangSmithRateLimitError`, `LangSmithAuthError`, `LangSmithNotFoundError`, `LangSmithConflictError` and `LangSmithConnectionError`. Catching these is more precise than matching on status codes.
- `RunTree` is listed as a public class of the `langsmith` package in the current reference, so the import style in this file should be checked against `reference.langchain.com/python/langsmith` rather than assumed.
- Tracing can be switched per call site with the `tracing_context` context manager in Python and the `tracingEnabled` option in TypeScript, which this file does not mention. `RunTree` objects are not affected by those switches and always post.
- New redaction primitives are available: `LangSmithSecret` for individual credentials and `create_secret_anonymizer` for pattern-based detection. Masking applies only to LangSmith uploads, so values logged elsewhere remain in the clear.
- Agent addressing is now part of the SDK surface, with `AgentAddress` in both SDKs and the `LANGSMITH_AGENT_ID` and `LANGSMITH_AGENT_ENVIRONMENT` environment variables selecting the destination environment.
- `DatasetVersion` appears in the Python reference, matching the platform behaviour where datasets are versioned.

### What to change in your code

- Pass `workspace_id` explicitly to `Client` and `AsyncClient` when the API key covers more than one workspace.
- Replace status-code matching in the retry section with the typed SDK exceptions, keeping the exponential backoff configuration as it is.
- Add a scoped-tracing subsection showing `tracing_context(enabled=False)` around sensitive calls and the TypeScript `tracingEnabled` equivalent.
- Use `LangSmithSecret` for credentials passed through traced functions, and note that `create_secret_anonymizer` requires `langsmith>=0.9.0` in Python or `0.7.11` in TypeScript.

```python
import os
from langsmith import Client, LangSmithSecret, traceable

client = Client(api_key=os.environ["SM_LANGSMITH_KEY"], workspace_id=os.environ["SM_WORKSPACE_ID"])
vendor_key = LangSmithSecret(os.environ["VENDOR_API_KEY"])

@traceable
def call_vendor(api_key: str, prompt: str) -> str:
    return vendor_call(api_key, prompt)
```