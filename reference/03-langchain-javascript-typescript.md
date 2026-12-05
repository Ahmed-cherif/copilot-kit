# LangChain JavaScript/TypeScript Documentation

Comprehensive guide covering installation, core packages, LCEL, agents, tools, vector stores, streaming, Next.js integration, edge runtime, and Vercel deployment.

---

## 1. Installation with npm/yarn/pnpm

### Basic Installation

```bash
# npm
npm install langchain @langchain/core
# Requires Node.js 22+

# yarn
yarn add langchain @langchain/core
# Requires Node.js 22+

# pnpm
pnpm add langchain @langchain/core
# Requires Node.js 22+

# bun
bun add langchain @langchain/core
# Requires Bun v1.0.0+
```

### Provider-Specific Packages

```bash
# OpenAI
npm install @langchain/openai @langchain/core
yarn add @langchain/openai @langchain/core
pnpm add @langchain/openai @langchain/core

# Anthropic
npm install @langchain/anthropic @langchain/core

# Google Vertex AI (Edge Runtime)
npm install @langchain/google-vertexai-web @langchain/core

# MongoDB Atlas Vector Store
npm install @langchain/mongodb mongodb @langchain/core @langchain/openai

# Pinecone Vector Store
npm install @langchain/pinecone @pinecone-database/pinecone @langchain/core @langchain/openai

# Memory Vector Store (Classic)
npm install @langchain/classic
```

---

## 2. Core Packages Overview

| Package | Description | Location |
|---------|-------------|----------|
| `langchain` | Main package with chains, agents, retrieval logic | `libs/langchain/` |
| `@langchain/core` | Base interfaces and core abstractions | `libs/langchain-core/` |
| `@langchain/openai` | OpenAI chat, embeddings, and completions | Integration package |
| `@langchain/anthropic` | Anthropic Claude integration | Integration package |
| `@langchain/community` | Community-maintained integrations | Community packages |
| `@langchain/langgraph` | Graph-based orchestration (agents, workflows) | Separate repo |

### Core Imports

```typescript
// Messages
import { HumanMessage, SystemMessage, AIMessage } from "@langchain/core/messages";

// Runnables (LCEL)
import { RunnableSequence, RunnablePassthrough } from "@langchain/core/runnables";

// Output Parsers
import { StringOutputParser } from "@langchain/core/output_parsers";

// Prompts
import { ChatPromptTemplate, PromptTemplate } from "@langchain/core/prompts";

// Documents
import { Document } from "@langchain/core/documents";

// Tools
import { tool } from "langchain";
import { StructuredTool } from "@langchain/core/tools";
```

---

## 3. LCEL (LangChain Expression Language) in TypeScript

LCEL enables composable chains using the `.pipe()` operator and `RunnableSequence`.

### Basic Chain Composition

```typescript
import { ChatPromptTemplate } from "@langchain/core/prompts";
import { ChatOpenAI } from "@langchain/openai";
import { StringOutputParser } from "@langchain/core/output_parsers";

const prompt = ChatPromptTemplate.fromTemplate(
  "How to say {input} in {output_language}:\n"
);

const model = new ChatOpenAI({ model: "gpt-4o-mini" });

// Simple pipe chain
const chain = prompt.pipe(model).pipe(new StringOutputParser());

const result = await chain.invoke({
  output_language: "German",
  input: "I love programming."
});
```

### RunnableSequence with Retrieval (RAG)

```typescript
import { ChatPromptTemplate } from "@langchain/core/prompts";
import { ChatOpenAI } from "@langchain/openai";
import { StringOutputParser } from "@langchain/core/output_parsers";
import { RunnablePassthrough, RunnableSequence } from "@langchain/core/runnables";
import { Document } from "@langchain/core/documents";
import { MemoryVectorStore } from "@langchain/classic/vectorstores/memory";
import { OpenAIEmbeddings } from "@langchain/openai";

const embeddings = new OpenAIEmbeddings();
const vectorStore = new MemoryVectorStore(embeddings);

// Add documents
await vectorStore.addDocuments([
  { pageContent: "LangChain is a framework for LLM applications", metadata: { source: "doc1" } },
  { pageContent: "LCEL enables composable chains", metadata: { source: "doc2" } },
]);

const retriever = vectorStore.asRetriever({ k: 2 });

const formatDocs = (docs: Document[]) =>
  docs.map((doc) => doc.pageContent).join("\n\n");

const prompt = ChatPromptTemplate.fromTemplate(`
Answer the question using the context below.

{context}

Question: {question}
`);

const chain = RunnableSequence.from([
  {
    context: retriever.pipe(formatDocs),
    question: new RunnablePassthrough(),
  },
  prompt,
  new ChatOpenAI({ model: "gpt-4o-mini" }),
  new StringOutputParser(),
]);

const answer = await chain.invoke("What is LCEL?");
```

### With Anthropic

```typescript
import { ChatPromptTemplate } from "@langchain/core/prompts";
import { ChatAnthropic } from "@langchain/anthropic";
import { StringOutputParser } from "@langchain/core/output_parsers";

const prompt = ChatPromptTemplate.fromTemplate(`
Answer based only on the context provided.

Context: {context}
Question: {question}
`);

const llm = new ChatAnthropic({ model: "claude-3-haiku-20240307" });

const ragChain = RunnableSequence.from([
  {
    context: retriever.pipe(formatDocs),
    question: new RunnablePassthrough(),
  },
  prompt,
  llm,
  new StringOutputParser(),
]);

await ragChain.invoke("Who won the most recent FIFA World Cup?");
```

---

## 4. Agent Creation

### createAgent (LangChain v1.0+ Standard)

```typescript
import { createAgent } from "langchain";
import { ChatOpenAI } from "@langchain/openai";
import { tool } from "langchain";
import { z } from "zod";

const getWeather = tool(
  async ({ location }) => `It's sunny in ${location}.`,
  {
    name: "get_weather",
    description: "Get the weather at a location.",
    schema: z.object({
      location: z.string().describe("The location to get the weather for"),
    }),
  }
);

const model = new ChatOpenAI({ model: "gpt-4o-mini" });

const agent = createAgent({
  model,
  tools: [getWeather],
  systemPrompt: "You are a helpful assistant with access to weather data.",
});

const result = await agent.invoke({
  messages: [{ role: "user", content: "What's the weather in Tokyo?" }],
});

console.log(result.content);
```

### createReactAgent (LangGraph Prebuilt)

```typescript
import { ChatOpenAI } from "@langchain/openai";
import { createReactAgent } from "@langchain/langgraph/prebuilt";
import { tool } from "langchain";
import { z } from "zod";

const searchWeb = tool(
  async ({ query }) => `Search results for: ${query}`,
  {
    name: "search_web",
    description: "Search the web for information.",
    schema: z.object({ query: z.string() }),
  }
);

const model = new ChatOpenAI({ model: "gpt-4o" });

const agent = createReactAgent({
  llm: model,
  tools: [searchWeb],
});

const result = await agent.invoke({
  messages: [{ role: "user", content: "What's the latest news on AI?" }],
});
```

### With Composio (GitHub Tools)

```typescript
import { ChatOpenAI } from '@langchain/openai';
import { createReactAgent } from '@langchain/langgraph/prebuilt';
import { Composio } from '@composio/core';
import { LangchainProvider } from '@composio/langchain';

const composio = new Composio({
    apiKey: process.env.COMPOSIO_API_KEY,
    provider: new LangchainProvider(),
});

const tools = await composio.tools.get('default', 'GITHUB');

const model = new ChatOpenAI({ model: 'gpt-4o' });

const agent = createReactAgent({
    llm: model,
    tools: tools,
});

const result = await agent.invoke({
    messages: [{ role: 'user', content: 'Star the repository composiohq/composio on GitHub' }]
});
```

### LangGraph StateGraph Agent (Full Control)

```typescript
import { StateGraph, START, END, MessagesState } from "@langchain/langgraph";
import { ChatOpenAI } from "@langchain/openai";
import { ToolNode } from "@langchain/langgraph/prebuilt";
import { tool } from "langchain";
import { z } from "zod";
import { HumanMessage } from "@langchain/core/messages";

const getWeather = tool(
  async ({ location }) => `Weather in ${location}: Sunny, 72°F`,
  {
    name: "get_weather",
    description: "Get current weather",
    schema: z.object({ location: z.string() }),
  }
);

const model = new ChatOpenAI({ model: "gpt-4o" });
const modelWithTools = model.bindTools([getWeather]);
const toolNode = new ToolNode([getWeather]);

const llmCall = async (state: MessagesState) => {
  const response = await modelWithTools.invoke(state.messages);
  return { messages: [response] };
};

const shouldContinue = (state: MessagesState) => {
  const lastMessage = state.messages[state.messages.length - 1];
  return lastMessage.tool_calls?.length ? "toolNode" : END;
};

const agent = new StateGraph(MessagesState)
  .addNode("llmCall", llmCall)
  .addNode("toolNode", toolNode)
  .addEdge(START, "llmCall")
  .addConditionalEdges("llmCall", shouldContinue, ["toolNode", END])
  .addEdge("toolNode", "llmCall")
  .compile();

const result = await agent.invoke({
  messages: [new HumanMessage("What's the weather in Boston?")],
});

for (const message of result.messages) {
  console.log(`[${message.type}]: ${message.content}`);
}
```

---

## 5. Tool Definitions with StructuredTool

### Using `tool()` Helper with Zod (Recommended)

```typescript
import { tool } from "langchain";
import { z } from "zod";

const createCalendarEvent = tool(
  async ({ title, startTime, endTime, attendees, location }) => {
    // In practice: call Google Calendar API, Outlook API, etc.
    return `Event created: ${title} from ${startTime} to ${endTime} with ${attendees.length} attendees`;
  },
  {
    name: "create_calendar_event",
    description: "Create a calendar event. Requires exact ISO datetime format.",
    schema: z.object({
      title: z.string(),
      startTime: z.string().describe("ISO format: '2024-01-15T14:00:00'"),
      endTime: z.string().describe("ISO format: '2024-01-15T15:00:00'"),
      attendees: z.array(z.string()).describe("email addresses"),
      location: z.string().optional(),
    }),
  }
);

const sendEmail = tool(
  async ({ to, subject, body, cc }) => {
    // In practice: call SendGrid, Gmail API, etc.
    return `Email sent to ${to.join(', ')} - Subject: ${subject}`;
  },
  {
    name: "send_email",
    description: "Send an email via email API.",
    schema: z.object({
      to: z.array(z.string()).describe("email addresses"),
      subject: z.string(),
      body: z.string(),
      cc: z.array(z.string()).optional(),
    }),
  }
);

const getAvailableTimeSlots = tool(
  async ({ attendees, date, durationMinutes }) => {
    // In practice: query calendar APIs
    return ["09:00", "14:00", "16:00"];
  },
  {
    name: "get_available_time_slots",
    description: "Check calendar availability for given attendees on a specific date.",
    schema: z.object({
      attendees: z.array(z.string()),
      date: z.string().describe("ISO format: '2024-01-15'"),
      durationMinutes: z.number(),
    }),
  }
);
```

### Binding Tools to Models

```typescript
import { ChatOpenAI } from "@langchain/openai";

const model = new ChatOpenAI({ model: "gpt-4o" });
const modelWithTools = model.bindTools([createCalendarEvent, sendEmail]);

const response = await modelWithTools.invoke(
  "Schedule a meeting with john@example.com for tomorrow at 2pm"
);

const toolCalls = response.tool_calls || [];
for (const tool_call of toolCalls) {
  console.log(`Tool: ${tool_call.name}`);
  console.log(`Args: ${JSON.stringify(tool_call.args)}`);
}
```

### GitHub/Notion/Slack Knowledge Tools

```typescript
import { tool } from "langchain";
import { z } from "zod";

const searchCode = tool(
  async ({ query, repo }) => `Found code matching '${query}' in ${repo || "main"}: auth middleware in src/auth.py`,
  {
    name: "search_code",
    description: "Search code in GitHub repositories.",
    schema: z.object({
      query: z.string(),
      repo: z.string().optional().default("main"),
    }),
  }
);

const searchNotion = tool(
  async ({ query }) => `Found documentation: 'API Authentication Guide' - covers OAuth2, API keys, JWT tokens`,
  {
    name: "search_notion",
    description: "Search Notion workspace for documentation.",
    schema: z.object({ query: z.string() }),
  }
);

const searchSlack = tool(
  async ({ query }) => `Found discussion in #engineering: 'Use Bearer tokens for API auth'`,
  {
    name: "search_slack",
    description: "Search Slack messages and threads.",
    schema: z.object({ query: z.string() }),
  }
);
```

---

## 6. Vector Store Integrations

### MemoryVectorStore (In-Memory)

```bash
npm install @langchain/classic @langchain/openai
```

```typescript
import { MemoryVectorStore } from "@langchain/classic/vectorstores/memory";
import { OpenAIEmbeddings } from "@langchain/openai";

const embeddings = new OpenAIEmbeddings();
const vectorStore = new MemoryVectorStore(embeddings);

await vectorStore.addDocuments([
  { pageContent: "LangChain is a framework for LLM applications", metadata: { id: "1" } },
  { pageContent: "LCEL enables composable chains", metadata: { id: "2" } },
]);

const results = await vectorStore.similaritySearch("What is LCEL?", 2);
console.log(results);
```

### MongoDB Atlas Vector Search

```bash
npm install @langchain/mongodb mongodb @langchain/openai @langchain/core
```

```typescript
import { MongoDBAtlasVectorSearch } from "@langchain/mongodb";
import { MongoClient } from "mongodb";
import { OpenAIEmbeddings } from "@langchain/openai";

const embeddings = new OpenAIEmbeddings();

const client = new MongoClient(process.env.MONGODB_ATLAS_URI || "");
const collection = client
  .db(process.env.MONGODB_ATLAS_DB_NAME)
  .collection(process.env.MONGODB_ATLAS_COLLECTION_NAME);

const vectorStore = new MongoDBAtlasVectorSearch(embeddings, {
  collection: collection,
  indexName: "vector_index",
  textKey: "text",
  embeddingKey: "embedding",
});

await vectorStore.addDocuments([...]);

const results = await vectorStore.similaritySearch("query", 5);
```

> **Note**: MongoDB Atlas only works on Node.js runtime. In Next.js, set `export const runtime = "nodejs";`

### Pinecone Vector Store

```bash
npm install @langchain/pinecone @pinecone-database/pinecone @langchain/openai @langchain/core
```

```typescript
import { PineconeStore } from "@langchain/pinecone";
import { Pinecone as PineconeClient } from "@pinecone-database/pinecone";
import { OpenAIEmbeddings } from "@langchain/openai";

const embeddings = new OpenAIEmbeddings();

const pinecone = new PineconeClient({
  apiKey: process.env.PINECONE_API_KEY,
});
const pineconeIndex = pinecone.Index("your-index-name");

const vectorStore = new PineconeStore(embeddings, {
  pineconeIndex,
  maxConcurrency: 5,
});

await vectorStore.addDocuments([...]);

const results = await vectorStore.similaritySearch("query", 5);
```

---

## 7. Streaming Responses

### streamEvents() - Semantic Events

```typescript
import { ChatOpenAI } from "@langchain/openai";

const model = new ChatOpenAI({ model: "gpt-4o", streaming: true });

const stream = await model.streamEvents("Hello, world!");

for await (const event of stream) {
  if (event.event === "on_chat_model_start") {
    console.log(`Input: ${event.data.input}`);
  }
  if (event.event === "on_chat_model_stream") {
    console.log(`Token: ${event.data.chunk.text}`);
  }
  if (event.event === "on_chat_model_end") {
    console.log(`Full message: ${event.data.output.text}`);
  }
}
```

### Streaming with LangGraph Agents

```typescript
const stream = await agent.streamEvents(
  { messages: [{ role: "user", content: "Compare Python vs JavaScript for web development" }] },
  { version: "v3" }
);

for await (const message of stream.messages) {
  for await (const token of message.text) {
    process.stdout.write(token);
  }
}

const finalState = await stream.output;
```

### Streaming with Tool Calls

```typescript
const stream = await agent.streamEvents(
  { messages: [{ role: "user", content: "What's the weather in Boston?" }] },
  { version: "v3" }
);

await Promise.all([
  (async () => {
    for await (const message of stream.messages) {
      for await (const token of message.text) {
        process.stdout.write(token);
      }
    }
  })(),
  (async () => {
    for await (const call of stream.toolCalls) {
      console.log(`\nTool call: ${call.name}(${JSON.stringify(call.input)})`);
      console.log(`Tool result: ${await call.output}`);
    }
  })(),
]);

const finalState = await stream.output;
```

### Raw Protocol Events (LangGraph)

```typescript
const stream = await graph.streamEvents(
  { messages: [{ role: "user", content: "What is 42 * 17?" }] },
  { version: "v3" }
);

for await (const event of stream) {
  const namespace = event.params.namespace;
  console.log(namespace, event.method, event.params.data);
}
```

---

## 8. Next.js Integration Patterns

### API Route with Agent (Pages Router)

```typescript
// pages/api/agent.ts
import type { NextApiRequest, NextApiResponse } from 'next';
import { ChatOpenAI } from "@langchain/openai";
import { createReactAgent } from "@langchain/langgraph/prebuilt";
import { tool } from "langchain";
import { z } from "zod";

const searchWeb = tool(
  async ({ query }) => `Search results for: ${query}`,
  { name: "search_web", description: "Search the web", schema: z.object({ query: z.string() }) }
);

const model = new ChatOpenAI({ model: "gpt-4o", streaming: true });
const agent = createReactAgent({ llm: model, tools: [searchWeb] });

export default async function handler(req: NextApiRequest, res: NextApiResponse) {
  if (req.method !== 'POST') {
    return res.status(405).json({ error: 'Method not allowed' });
  }

  try {
    const { message } = req.body;

    const stream = await agent.streamEvents(
      { messages: [{ role: "user", content: message }] },
      { version: "v3" }
    );

    res.setHeader('Content-Type', 'text/event-stream');
    res.setHeader('Cache-Control', 'no-cache');
    res.setHeader('Connection', 'keep-alive');

    for await (const message of stream.messages) {
      for await (const token of message.text) {
        res.write(`data: ${JSON.stringify({ token })}\n\n`);
      }
    }

    res.write(`data: ${JSON.stringify({ done: true })}\n\n`);
    res.end();
  } catch (error) {
    console.error('Error:', error);
    res.status(500).json({ error: 'Internal server error' });
  }
}
```

### App Router (Next.js 13+) - Route Handler

```typescript
// app/api/agent/route.ts
import { NextRequest, NextResponse } from 'next/server';
import { ChatOpenAI } from "@langchain/openai";
import { createReactAgent } from "@langchain/langgraph/prebuilt";
import { tool } from "langchain";
import { z } from "zod";

const searchWeb = tool(
  async ({ query }) => `Results for: ${query}`,
  { name: "search_web", description: "Search the web", schema: z.object({ query: z.string() }) }
);

const model = new ChatOpenAI({ model: "gpt-4o", streaming: true });
const agent = createReactAgent({ llm: model, tools: [searchWeb] });

export async function POST(req: NextRequest) {
  try {
    const { message } = await req.json();

    const stream = await agent.streamEvents(
      { messages: [{ role: "user", content: message }] },
      { version: "v3" }
    );

    const encoder = new TextEncoder();
    const readable = new ReadableStream({
      async start(controller) {
        for await (const message of stream.messages) {
          for await (const token of message.text) {
            controller.enqueue(encoder.encode(`data: ${JSON.stringify({ token })}\n\n`));
          }
        }
        controller.enqueue(encoder.encode(`data: ${JSON.stringify({ done: true })}\n\n`));
        controller.close();
      }
    });

    return new NextResponse(readable, {
      headers: {
        'Content-Type': 'text/event-stream',
        'Cache-Control': 'no-cache',
        'Connection': 'keep-alive',
      },
    });
  } catch (error) {
    return NextResponse.json({ error: 'Internal server error' }, { status: 500 });
  }
}
```

### Webhook Handler (Composio Example)

```typescript
// pages/api/webhook.ts or app/api/webhook/route.ts
import type { NextApiRequest, NextApiResponse } from 'next';

export default async function handler(req: NextApiRequest, res: NextApiResponse) {
    if (req.method !== 'POST') {
        return res.status(405).json({ error: 'Method not allowed' });
    }

    try {
        const payload = req.body;
        console.log('Received trigger event:', payload);

        if (payload.triggerSlug === 'GITHUB_COMMIT_EVENT') {
            const commitData = payload.payload;
            // Invoke your agent with commitData
        }

        res.status(200).json({ status: 'success' });
    } catch (error) {
        console.error('Error processing webhook:', error);
        res.status(500).json({ error: 'Internal server error' });
    }
}
```

---

## 9. Edge Runtime Compatibility

### Supported Packages for Edge Runtime

| Package | Edge Compatible | Notes |
|---------|----------------|-------|
| `@langchain/core` | ✅ | Core abstractions |
| `@langchain/openai` | ✅ | Standard package works |
| `@langchain/anthropic` | ✅ | Standard package works |
| `@langchain/google-vertexai-web` | ✅ | **Web variant required** |
| `@langchain/mongodb` | ❌ | Node.js only |
| `@langchain/pinecone` | ✅ | Works in Edge |
| `@langchain/classic` | ❌ | Node.js only |

### Using Web Variants for Edge

```bash
# Google Vertex AI for Edge/Vercel Edge Functions
npm install @langchain/google-vertexai-web @langchain/core
# or
pnpm add @langchain/google-vertexai-web @langchain/core
# or
yarn add @langchain/google-vertexai-web @langchain/core
```

```typescript
// Edge-compatible imports
import { ChatVertexAI } from "@langchain/google-vertexai-web";
import { ChatOpenAI } from "@langchain/openai";  // Works in Edge
import { ChatAnthropic } from "@langchain/anthropic";  // Works in Edge

const model = new ChatVertexAI({ model: "gemini-1.5-pro" });
const model2 = new ChatOpenAI({ model: "gpt-4o" });
const model3 = new ChatAnthropic({ model: "claude-3-haiku-20240307" });
```

### Next.js Edge Runtime Configuration

```typescript
// app/api/edge-agent/route.ts
export const runtime = 'edge';  // Enable Edge Runtime

import { NextRequest, NextResponse } from 'next/server';
import { ChatOpenAI } from "@langchain/openai";
import { createReactAgent } from "@langchain/langgraph/prebuilt";

// Edge-compatible agent
const model = new ChatOpenAI({ model: "gpt-4o-mini", streaming: true });
const agent = createReactAgent({ llm: model, tools: [] });

export async function POST(req: NextRequest) {
  // Edge-compatible streaming
}
```

### Node.js Runtime for MongoDB/Classic

```typescript
// app/api/node-agent/route.ts
export const runtime = 'nodejs';  // Required for MongoDB Atlas

import { MongoDBAtlasVectorSearch } from "@langchain/mongodb";
// ... MongoDB code
```

---

## 10. Production Deployment with Vercel

### Vercel Configuration

```json
// vercel.json
{
  "functions": {
    "app/api/**/*.ts": {
      "maxDuration": 60
    }
  },
  "regions": ["iad1"],
  "env": {
    "OPENAI_API_KEY": "@openai-api-key",
    "PINECONE_API_KEY": "@pinecone-api-key",
    "MONGODB_ATLAS_URI": "@mongodb-uri"
  }
}
```

### Environment Variables

```bash
# Vercel Dashboard > Settings > Environment Variables
OPENAI_API_KEY=sk-...
ANTHROPIC_API_KEY=sk-ant-...
PINECONE_API_KEY=...
PINECONE_ENVIRONMENT=...
MONGODB_ATLAS_URI=mongodb+srv://...
MONGODB_ATLAS_DB_NAME=langchain
MONGODB_ATLAS_COLLECTION_NAME=documents
COMPOSIO_API_KEY=...
LANGCHAIN_API_KEY=...  # For LangSmith tracing
LANGCHAIN_PROJECT=production
LANGCHAIN_TRACING_V2=true
```

### Streaming Response with Vercel

```typescript
// app/api/chat/route.ts
import { NextRequest, NextResponse } from 'next/server';
import { ChatOpenAI } from "@langchain/openai";
import { createReactAgent } from "@langchain/langgraph/prebuilt";

export const runtime = 'nodejs';  // Or 'edge' for Edge runtime
export const maxDuration = 60;  // Vercel function timeout

const model = new ChatOpenAI({ model: "gpt-4o", streaming: true });
const agent = createReactAgent({ llm: model, tools: [] });

export async function POST(req: NextRequest) {
  const { messages } = await req.json();

  const stream = await agent.streamEvents(
    { messages },
    { version: "v3" }
  );

  const encoder = new TextEncoder();
  const readable = new ReadableStream({
    async start(controller) {
      try {
        for await (const message of stream.messages) {
          for await (const token of message.text) {
            controller.enqueue(encoder.encode(
              `data: ${JSON.stringify({ type: 'token', content: token })}\n\n`
            ));
          }
        }
        controller.enqueue(encoder.encode(
          `data: ${JSON.stringify({ type: 'done' })}\n\n`
        ));
      } catch (error) {
        controller.enqueue(encoder.encode(
          `data: ${JSON.stringify({ type: 'error', error: error.message })}\n\n`
        ));
      } finally {
        controller.close();
      }
    }
  });

  return new NextResponse(readable, {
    headers: {
      'Content-Type': 'text/event-stream',
      'Cache-Control': 'no-cache, no-transform',
      'Connection': 'keep-alive',
      'X-Accel-Buffering': 'no',  // Disable Nginx buffering
    },
  });
}
```

### Client-Side Consumption

```typescript
// components/Chat.tsx
'use client';

import { useState, useRef } from 'react';

export function Chat() {
  const [messages, setMessages] = useState<Array<{ role: string; content: string }>>([]);
  const [input, setInput] = useState('');
  const eventSourceRef = useRef<EventSource | null>(null);

  const sendMessage = async () => {
    if (!input.trim()) return;

    const userMessage = { role: 'user', content: input };
    setMessages(prev => [...prev, userMessage]);
    setInput('');

    const response = await fetch('/api/chat', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ messages: [...messages, userMessage] }),
    });

    const reader = response.body?.getReader();
    const decoder = new TextDecoder();
    let assistantMessage = '';

    if (reader) {
      while (true) {
        const { done, value } = await reader.read();
        if (done) break;

        const chunk = decoder.decode(value);
        const lines = chunk.split('\n\n');

        for (const line of lines) {
          if (line.startsWith('data: ')) {
            try {
              const data = JSON.parse(line.slice(6));
              if (data.type === 'token') {
                assistantMessage += data.content;
                setMessages(prev => {
                  const last = prev[prev.length - 1];
                  if (last.role === 'assistant') {
                    return [...prev.slice(0, -1), { ...last, content: assistantMessage }];
                  }
                  return [...prev, { role: 'assistant', content: assistantMessage }];
                });
              }
            } catch (e) {
              // Ignore parse errors
            }
          }
        }
      }
    }
  };

  return (
    <div>
      <div>
        {messages.map((msg, i) => (
          <div key={i} style={{ marginBottom: '1rem' }}>
            <strong>{msg.role}:</strong> {msg.content}
          </div>
        ))}
      </div>
      <div>
        <input
          value={input}
          onChange={e => setInput(e.target.value)}
          onKeyDown={e => e.key === 'Enter' && sendMessage()}
          placeholder="Type a message..."
        />
        <button onClick={sendMessage}>Send</button>
      </div>
    </div>
  );
}
```

### Vercel Deployment Checklist

| Item | Configuration |
|------|---------------|
| **Runtime** | `nodejs` (default) or `edge` for Edge functions |
| **Max Duration** | 60s (Pro), 300s (Enterprise) |
| **Memory** | 1024MB default, configurable |
| **Regions** | Deploy close to users/database |
| **Environment Variables** | Set in Vercel Dashboard, not `.env` |
| **Streaming** | Use `text/event-stream` with proper headers |
| **LangSmith** | Enable tracing with `LANGCHAIN_TRACING_V2=true` |
| **Cold Starts** | Minimize bundle size, use Edge runtime for faster starts |

---

## Summary: Key Package Matrix

| Use Case | Packages | Runtime |
|----------|----------|---------|
| **Basic Chat** | `langchain`, `@langchain/openai`, `@langchain/core` | Node.js / Edge |
| **RAG with Pinecone** | `@langchain/pinecone`, `@pinecone-database/pinecone`, `@langchain/openai` | Node.js / Edge |
| **RAG with MongoDB** | `@langchain/mongodb`, `mongodb`, `@langchain/openai` | Node.js only |
| **Agents (LangGraph)** | `@langchain/langgraph`, `@langchain/openai` | Node.js / Edge |
| **Vertex AI on Edge** | `@langchain/google-vertexai-web`, `@langchain/core` | Edge only |
| **Multi-Agent** | `langchain` (v1.0+), `@langchain/langgraph` | Node.js / Edge |

---

## Migration Notes (v1.0+)

```typescript
// Old (deprecated)
import { createReactAgent } from "@langchain/langgraph/prebuilt";
const agent = createReactAgent({ llm: model, tools, prompt: "You are helpful." });

// New (v1.0+)
import { createAgent } from "langchain";
const agent = createAgent({
  model,
  tools,
  systemPrompt: "You are a helpful assistant.",  // Replaces 'prompt'
});
```

## Official documentation refresh (verified 2026)

| Topic | Official page (full URL) | What changed / what it authorises |
|---|---|---|
| Agents | https://docs.langchain.com/oss/javascript/langchain/agents | `createAgent` from `langchain` is the documented factory; the harness is `model`, `tools` and `systemPrompt`, and the model accepts a `"provider:model"` string. |
| Middleware | https://docs.langchain.com/oss/javascript/langchain/middleware | Middleware is added through the `middleware` array on `createAgent`; built-ins are exported as camelCase functions such as `summarizationMiddleware` and `humanInTheLoopMiddleware`. |
| Structured output | https://docs.langchain.com/oss/javascript/langchain/structured-output | `responseFormat` accepts a Zod schema, any Standard Schema, or a JSON Schema object, and the parsed value is returned in the `structuredResponse` key of the final state. |
| Models | https://docs.langchain.com/oss/javascript/langchain/models | Model identifiers are passed as `"provider:model"` strings; current examples include `openai:gpt-6.1-sol` and `anthropic:claude-sonnet-5`. |
| Quickstart | https://docs.langchain.com/oss/javascript/langchain/quickstart | The quickstart keeps `createAgent` in scope, avoids hardcoded keys, and enables tracing through `LANGSMITH_TRACING`, `LANGSMITH_AGENT_ID` and `LANGSMITH_AGENT_ENVIRONMENT`. |
| Changelog | https://docs.langchain.com/oss/python/releases/changelog | `langchain-core` 1.7 replaces `block-delta` tool-call events with `tool-call-delta`, so JavaScript clients must be upgraded before a server upgrade. |

### Corrections and current facts

- The canonical agent factory is `createAgent` from `langchain`; the `createReactAgent` examples imported from `@langchain/langgraph/prebuilt` are the older pattern and should be presented as legacy.
- The property is `systemPrompt`, and middleware is passed as `middleware: [...]`, which matches the migration note already present in this file.
- Built-in middleware is exported in camelCase for JavaScript, for example `humanInTheLoopMiddleware({ interruptOn: { send_email: true } })` and `summarizationMiddleware`, rather than the Python class names.
- Structured output uses `responseFormat`, and the parsed result lives in `structuredResponse`, not `structured_response`. A JSON Schema object is accepted directly; use `toolStrategy(...)` or `providerStrategy(...)` to control the strategy explicitly.
- The tracing variable to set is `LANGSMITH_TRACING=true` with `LANGSMITH_API_KEY`; `LANGCHAIN_TRACING_V2` appears twice in this file and is not the name used in the current documentation.
- Tool definitions take a Zod schema through the `tool(...)` helper with an explicit `name`, `description` and `schema`.
- For non-serverless LangChain.js deployments the documentation recommends setting `LANGCHAIN_CALLBACKS_BACKGROUND=true`, and the opposite in serverless environments, so traces flush before the function returns.

### What to change in your code

- Replace `LANGCHAIN_TRACING_V2=true` with `LANGSMITH_TRACING=true` in the deployment checklist and environment sections.
- Convert the remaining `createReactAgent` examples to `createAgent` from `langchain`, keeping `systemPrompt` and `middleware` in camelCase.
- Add a `responseFormat` section using `toolStrategy` or `providerStrategy` and read `result.structuredResponse`.
- Update model identifiers to ones confirmed by your provider, such as `openai:gpt-6.1-sol`, and upgrade `@langchain/react`, `@langchain/vue`, `@langchain/svelte` or `@langchain/angular` to 1.2.6 or later before adopting a `langchain-core` 1.7 server.

```typescript
import { createAgent, toolStrategy } from "langchain";
import * as z from "zod";

const agent = createAgent({
  model: "openai:gpt-6.1-sol",
  tools: [],
  responseFormat: toolStrategy(z.object({ answer: z.string() })),
});
```