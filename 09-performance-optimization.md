# Performance Optimization for LangChain/LangGraph Applications

Comprehensive guide for optimizing LLM application performance including caching, concurrency, token optimization, streaming, batching, and profiling.

---

## 1. Caching Strategies

### Multi-Level Caching Architecture
```python
from functools import lru_cache
from typing import Any, Optional
import hashlib
import json
import time
import asyncio
from dataclasses import dataclass
from abc import ABC, abstractmethod

@dataclass
class CacheEntry:
    value: Any
    expires_at: float
    hits: int = 0

class CacheBackend(ABC):
    @abstractmethod
    async def get(self, key: str) -> Optional[Any]: ...
    @abstractmethod
    async def set(self, key: str, value: Any, ttl: int): ...
    @abstractmethod
    async def delete(self, key: str): ...
    @abstractmethod
    async def clear(self): ...

class InMemoryCache(CacheBackend):
    def __init__(self, max_size: int = 10000):
        self._cache: dict[str, CacheEntry] = {}
        self._max_size = max_size
        self._lock = asyncio.Lock()
    
    async def get(self, key: str) -> Optional[Any]:
        async with self._lock:
            entry = self._cache.get(key)
            if entry and entry.expires_at > time.time():
                entry.hits += 1
                return entry.value
            elif entry:
                del self._cache[key]
            return None
    
    async def set(self, key: str, value: Any, ttl: int):
        async with self._lock:
            if len(self._cache) >= self._max_size:
                # Evict least used
                lru_key = min(self._cache, key=lambda k: self._cache[k].hits)
                del self._cache[lru_key]
            self._cache[key] = CacheEntry(value, time.time() + ttl)
    
    async def delete(self, key: str):
        async with self._lock:
            self._cache.pop(key, None)
    
    async def clear(self):
        async with self._lock:
            self._cache.clear()

class RedisCache(CacheBackend):
    def __init__(self, redis_client, prefix: str = "llm_cache:"):
        self.redis = redis_client
        self.prefix = prefix
    
    async def get(self, key: str) -> Optional[Any]:
        data = await self.redis.get(f"{self.prefix}{key}")
        if data:
            return json.loads(data)
        return None
    
    async def set(self, key: str, value: Any, ttl: int):
        await self.redis.setex(f"{self.prefix}{key}", ttl, json.dumps(value))
    
    async def delete(self, key: str):
        await self.redis.delete(f"{self.prefix}{key}")
    
    async def clear(self):
        keys = await self.redis.keys(f"{self.prefix}*")
        if keys:
            await self.redis.delete(*keys)

class TieredCache:
    """L1 (memory) + L2 (Redis) cache with automatic promotion."""
    
    def __init__(self, l1: InMemoryCache, l2: RedisCache):
        self.l1 = l1
        self.l2 = l2
    
    async def get(self, key: str) -> Optional[Any]:
        # Try L1 first
        value = await self.l1.get(key)
        if value is not None:
            return value
        
        # Try L2
        value = await self.l2.get(key)
        if value is not None:
            # Promote to L1
            await self.l1.set(key, value, ttl=300)
            return value
        
        return None
    
    async def set(self, key: str, value: Any, ttl: int = 3600):
        await asyncio.gather(
            self.l1.set(key, value, min(ttl, 300)),  # L1 shorter TTL
            self.l2.set(key, value, ttl)
        )
    
    async def delete(self, key: str):
        await asyncio.gather(self.l1.delete(key), self.l2.delete(key))

# Usage with LangChain
cache = TieredCache(
    InMemoryCache(max_size=5000),
    RedisCache(redis_client)
)

def cache_key(*args, **kwargs) -> str:
    """Generate deterministic cache key."""
    content = json.dumps({"args": args, "kwargs": kwargs}, sort_keys=True)
    return hashlib.sha256(content.encode()).hexdigest()[:32]

async def cached_llm_call(prompt: str, model: str, **kwargs) -> str:
    key = cache_key(prompt, model, **kwargs)
    
    # Check cache
    cached = await cache.get(key)
    if cached:
        return cached
    
    # Call LLM
    result = await llm.ainvoke(prompt, **kwargs)
    
    # Cache result
    await cache.set(key, result, ttl=3600)
    return result
```

### Semantic Caching (Embedding-based)
```python
from langchain.embeddings import OpenAIEmbeddings
from langchain.vectorstores import FAISS
import numpy as np

class SemanticCache:
    """Cache based on semantic similarity of prompts."""
    
    def __init__(self, similarity_threshold: float = 0.95, max_entries: int = 10000):
        self.embeddings = OpenAIEmbeddings()
        self.threshold = similarity_threshold
        self.max_entries = max_entries
        self._store = FAISS.from_texts(
            ["__init__"], 
            self.embeddings,
            metadatas=[{"response": "", "timestamp": time.time()}]
        )
        self._init = True
    
    async def get(self, prompt: str) -> Optional[str]:
        if self._init:
            self._init = False
            return None
        
        # Search for similar prompts
        results = self._store.similarity_search_with_score(prompt, k=1)
        if results:
            doc, score = results[0]
            if score >= self.threshold:
                return doc.metadata["response"]
        return None
    
    async def set(self, prompt: str, response: str):
        self._store.add_texts(
            [prompt],
            metadatas=[{"response": response, "timestamp": time.time()}]
        )
        
        # Trim if too large
        if self._store.index.ntotal > self.max_entries:
            # Remove oldest entries
            pass
```

### SQLite Persistent Cache
```python
import sqlite3
import aiosqlite
from contextlib import asynccontextmanager

class SQLiteCache:
    """Persistent cache with SQLite."""
    
    def __init__(self, db_path: str = "llm_cache.db"):
        self.db_path = db_path
        self._init_db()
    
    def _init_db(self):
        with sqlite3.connect(self.db_path) as conn:
            conn.execute("""
                CREATE TABLE IF NOT EXISTS cache (
                    key TEXT PRIMARY KEY,
                    value TEXT NOT NULL,
                    expires_at REAL NOT NULL,
                    hits INTEGER DEFAULT 0,
                    created_at REAL DEFAULT (strftime('%s', 'now'))
                )
            """)
            conn.execute("CREATE INDEX IF NOT EXISTS idx_expires ON cache(expires_at)")
    
    @asynccontextmanager
    async def _conn(self):
        async with aiosqlite.connect(self.db_path) as conn:
            yield conn
    
    async def get(self, key: str) -> Optional[str]:
        async with self._conn() as conn:
            cursor = await conn.execute(
                "SELECT value FROM cache WHERE key = ? AND expires_at > ?",
                (key, time.time())
            )
            row = await cursor.fetchone()
            if row:
                await conn.execute(
                    "UPDATE cache SET hits = hits + 1 WHERE key = ?", (key,)
                )
                await conn.commit()
                return row[0]
            return None
    
    async def set(self, key: str, value: str, ttl: int):
        expires = time.time() + ttl
        async with self._conn() as conn:
            await conn.execute(
                """INSERT OR REPLACE INTO cache (key, value, expires_at) VALUES (?, ?, ?)""",
                (key, value, expires)
            )
            await conn.commit()
    
    async def cleanup_expired(self):
        async with self._conn() as conn:
            await conn.execute("DELETE FROM cache WHERE expires_at < ?", (time.time(),))
            await conn.commit()
```

---

## 2. Connection Pooling

### LLM Client Pooling
```python
from langchain.chat_models import init_chat_model
from typing import Dict, Optional
import asyncio
from dataclasses import dataclass

@dataclass
class PooledClient:
    client: Any
    in_use: bool = False
    last_used: float = 0

class LLMClientPool:
    """Connection pool for LLM clients."""
    
    def __init__(self, model_configs: Dict[str, dict], pool_size: int = 10):
        self.pools: Dict[str, list[PooledClient]] = {}
        self.model_configs = model_configs
        self.pool_size = pool_size
        self._locks: Dict[str, asyncio.Lock] = {}
        self._init_pools()
    
    def _init_pools(self):
        for model_name, config in self.model_configs.items():
            self.pools[model_name] = []
            self._locks[model_name] = asyncio.Lock()
            for _ in range(self.pool_size):
                client = init_chat_model(model_name, **config)
                self.pools[model_name].append(PooledClient(client=client))
    
    async def acquire(self, model_name: str) -> Any:
        lock = self._locks[model_name]
        async with lock:
            pool = self.pools[model_name]
            for pooled in pool:
                if not pooled.in_use:
                    pooled.in_use = True
                    pooled.last_used = time.time()
                    return pooled.client
            
            # Pool exhausted - create overflow (with warning)
            import logging
            logging.warning(f"Pool exhausted for {model_name}, creating overflow")
            config = self.model_configs[model_name]
            client = init_chat_model(model_name, **config)
            return client
    
    def release(self, model_name: str, client: Any):
        pool = self.pools[model_name]
        for pooled in pool:
            if pooled.client is client:
                pooled.in_use = False
                pooled.last_used = time.time()
                break
    
    async def __aenter__(self):
        return self
    
    async def __aexit__(self, *args):
        pass  # Clients don't need explicit cleanup

# Usage
pool = LLMClientPool({
    "gpt-4o-mini": {"temperature": 0, "max_tokens": 1000},
    "gpt-4o": {"temperature": 0.7, "max_tokens": 2000},
}, pool_size=20)

async def pooled_llm_call(model: str, prompt: str):
    client = await pool.acquire(model)
    try:
        return await client.ainvoke(prompt)
    finally:
        pool.release(model, client)
```

### Database Connection Pooling
```python
from psycopg_pool import AsyncConnectionPool
from langgraph.checkpoint.postgres import PostgresSaver

# Async pool for high concurrency
pool = AsyncConnectionPool(
    conninfo="postgresql://user:pass@host:5432/db",
    min_size=5,
    max_size=50,
    max_waiting=100,
    max_idle=300,  # 5 min idle timeout
    kwargs={
        "autocommit": True,
        "prepare_threshold": 0,  # Disable prepared statements for pool
    }
)

# LangGraph checkpointer with pool
checkpointer = PostgresSaver(pool)

# Ensure pool is ready
await pool.open()
await pool.wait()

# Graceful shutdown
async def shutdown():
    await pool.close()
```

### HTTP Client Pooling
```python
import httpx
from typing import Optional

class HTTPClientPool:
    """Shared HTTP client pool for external API calls."""
    
    def __init__(self, max_connections: int = 100, max_keepalive: int = 20):
        self._client: Optional[httpx.AsyncClient] = None
        self.max_connections = max_connections
        self.max_keepalive = max_keepalive
    
    async def get_client(self) -> httpx.AsyncClient:
        if self._client is None:
            self._client = httpx.AsyncClient(
                limits=httpx.Limits(
                    max_connections=self.max_connections,
                    max_keepalive_connections=self.max_keepalive,
                ),
                timeout=httpx.Timeout(30.0, connect=10.0),
                http2=True,
            )
        return self._client
    
    async def close(self):
        if self._client:
            await self._client.aclose()
            self._client = None

# Singleton instance
http_pool = HTTPClientPool()

async def call_external_api(url: str, payload: dict) -> dict:
    client = await http_pool.get_client()
    response = await client.post(url, json=payload)
    response.raise_for_status()
    return response.json()
```

---

## 3. Async Patterns and Concurrency Control

### Structured Concurrency
```python
import asyncio
from typing import List, TypeVar, Callable, Awaitable
from dataclasses import dataclass

T = TypeVar('T')

@dataclass
class ConcurrencyConfig:
    max_concurrent: int = 10
    timeout: float = 30.0
    retry_attempts: int = 3
    retry_delay: float = 1.0

async def run_with_concurrency(
    tasks: List[Callable[[], Awaitable[T]]],
    config: ConcurrencyConfig
) -> List[T]:
    """Run tasks with controlled concurrency."""
    semaphore = asyncio.Semaphore(config.max_concurrent)
    
    async def bounded_task(task: Callable[[], Awaitable[T]]) -> T:
        async with semaphore:
            for attempt in range(config.retry_attempts):
                try:
                    return await asyncio.wait_for(task(), timeout=config.timeout)
                except asyncio.TimeoutError:
                    if attempt == config.retry_attempts - 1:
                        raise
                    await asyncio.sleep(config.retry_delay * (attempt + 1))
                except Exception:
                    if attempt == config.retry_attempts - 1:
                        raise
                    await asyncio.sleep(config.retry_delay * (attempt + 1))
    
    return await asyncio.gather(*[bounded_task(t) for t in tasks])

# Usage
async def process_batch(items: List[str]) -> List[str]:
    config = ConcurrencyConfig(max_concurrent=20, timeout=60.0)
    
    async def process_item(item: str) -> str:
        return await llm.ainvoke(f"Process: {item}")
    
    tasks = [lambda i=item: process_item(i) for item in items]
    return await run_with_concurrency(tasks, config)
```

### Async Pipeline with Backpressure
```python
import asyncio
from asyncio import Queue
from typing import AsyncGenerator, TypeVar

T = TypeVar('T')
U = TypeVar('U')

class AsyncPipeline:
    """Async pipeline with backpressure control."""
    
    def __init__(
        self,
        stages: List[Callable[[T], Awaitable[U]]],
        buffer_size: int = 100
    ):
        self.stages = stages
        self.queues = [Queue(maxsize=buffer_size) for _ in range(len(stages) + 1)]
        self._tasks: List[asyncio.Task] = []
    
    async def process(self, items: AsyncGenerator[T, None]) -> AsyncGenerator[U, None]:
        # Start pipeline stages
        for i, stage in enumerate(self.stages):
            task = asyncio.create_task(self._run_stage(i, stage))
            self._tasks.append(task)
        
        # Feed input
        async for item in items:
            await self.queues[0].put(item)
        
        # Signal completion
        await self.queues[0].put(None)
        
        # Collect results
        while True:
            result = await self.queues[-1].get()
            if result is None:
                break
            yield result
        
        # Wait for stages
        await asyncio.gather(*self._tasks)
    
    async def _run_stage(self, index: int, stage: Callable):
        while True:
            item = await self.queues[index].get()
            if item is None:
                await self.queues[index + 1].put(None)
                break
            try:
                result = await stage(item)
                await self.queues[index + 1].put(result)
            except Exception as e:
                # Handle errors
                await self.queues[index + 1].put(e)
```

---

## 4. Token Optimization

### Prompt Compression
```python
from langchain.text_splitter import RecursiveCharacterTextSplitter
from langchain.embeddings import OpenAIEmbeddings
from langchain.vectorstores import FAISS
import tiktoken

class PromptCompressor:
    """Compress prompts while preserving semantic content."""
    
    def __init__(self, model: str = "gpt-4o"):
        self.encoding = tiktoken.encoding_for_model(model)
        self.embeddings = OpenAIEmbeddings()
    
    def count_tokens(self, text: str) -> int:
        return len(self.encoding.encode(text))
    
    def compress_context(self, context: str, max_tokens: int) -> str:
        """Compress context to fit token budget."""
        tokens = self.count_tokens(context)
        if tokens <= max_tokens:
            return context
        
        # Split into chunks
        splitter = RecursiveCharacterTextSplitter(
            chunk_size=500,
            chunk_overlap=50
        )
        chunks = splitter.split_text(context)
        
        # Embed and rank by relevance to query (if available)
        # For now, keep most recent/relevant chunks
        compressed = ""
        for chunk in chunks:
            if self.count_tokens(compressed + chunk) > max_tokens:
                break
            compressed += chunk + "\n\n"
        
        return compressed.strip()
    
    def extract_key_sentences(self, text: str, ratio: float = 0.3) -> str:
        """Extract key sentences using TextRank-like approach."""
        sentences = text.split(". ")
        if len(sentences) <= 3:
            return text
        
        # Simple heuristic: keep first, last, and longest sentences
        keep_count = max(3, int(len(sentences) * ratio))
        scored = [(i, len(s), s) for i, s in enumerate(sentences)]
        scored.sort(key=lambda x: (x[0] == 0, x[0] == len(sentences)-1, x[1]), reverse=True)
        kept = sorted(scored[:keep_count], key=lambda x: x[0])
        return ". ".join(s for _, _, s in kept) + "."
```

### Token-Efficient Chain Design
```python
from langchain_core.runnables import RunnableLambda, RunnableParallel
from langchain_core.prompts import ChatPromptTemplate

def create_token_efficient_chain():
    """Chain that minimizes token usage."""
    
    # 1. Summarize long inputs first
    summarizer = ChatPromptTemplate.from_template(
        "Summarize in 100 words: {text}"
    ) | model | StrOutputParser()
    
    # 2. Process with compressed context
    processor = ChatPromptTemplate.from_template(
        """Context: {summary}
        
        Question: {question}
        
        Answer concisely:"""
    ) | model | StrOutputParser()
    
    # 3. Compose with summarization only when needed
    chain = RunnableParallel(
        summary=lambda x: summarizer.invoke({"text": x["context"]}) 
                          if len(x["context"]) > 2000 
                          else x["context"],
        question=lambda x: x["question"]
    ) | processor
    
    return chain
```

### Caching Token Counts
```python
from functools import lru_cache

@lru_cache(maxsize=10000)
def count_tokens_cached(text: str, model: str = "gpt-4o") -> int:
    encoding = tiktoken.encoding_for_model(model)
    return len(encoding.encode(text))

def estimate_cost(prompt_tokens: int, completion_tokens: int, model: str = "gpt-4o") -> float:
    pricing = {
        "gpt-4o": {"prompt": 0.005, "completion": 0.015},
        "gpt-4o-mini": {"prompt": 0.00015, "completion": 0.0006},
    }
    p = pricing.get(model, pricing["gpt-4o-mini"])
    return (prompt_tokens * p["prompt"] + completion_tokens * p["completion"]) / 1000
```

---

## 5. Streaming Optimization

### Low-Latency Streaming
```python
from langchain_core.callbacks import AsyncCallbackHandler
from typing import AsyncGenerator
import asyncio

class StreamingCollector:
    """Collect streaming tokens with minimal latency."""
    
    def __init__(self):
        self.queue: asyncio.Queue = asyncio.Queue()
        self.done = False
    
    def on_llm_new_token(self, token: str, **kwargs):
        self.queue.put_nowait(token)
    
    def on_llm_end(self, *args, **kwargs):
        self.done = True
        self.queue.put_nowait(None)
    
    async def tokens(self) -> AsyncGenerator[str, None]:
        while True:
            token = await self.queue.get()
            if token is None:
                break
            yield token

# Usage with minimal buffering
async def stream_with_low_latency(prompt: str):
    collector = StreamingCollector()
    
    # Start generation
    task = asyncio.create_task(llm.ainvoke(prompt, callbacks=[collector]))
    
    # Stream tokens as they arrive
    async for token in collector.tokens():
        yield token  # Send immediately to client
    
    await task  # Ensure completion

# WebSocket streaming endpoint
async def websocket_stream(websocket, prompt: str):
    collector = StreamingCollector()
    task = asyncio.create_task(llm.ainvoke(prompt, callbacks=[collector]))
    
    try:
        async for token in collector.tokens():
            await websocket.send_text(token)
    finally:
        await task
```

### Streaming with Cancellation
```python
class CancellableStream:
    """Stream that supports cancellation."""
    
    def __init__(self):
        self._cancelled = False
        self._task: asyncio.Task = None
    
    async def stream(self, prompt: str) -> AsyncGenerator[str, None]:
        self._cancelled = False
        queue = asyncio.Queue()
        
        async def generator():
            try:
                async for token in llm.astream(prompt):
                    if self._cancelled:
                        break
                    await queue.put(token)
            finally:
                await queue.put(None)
        
        self._task = asyncio.create_task(generator())
        
        while True:
            if self._cancelled:
                break
            token = await queue.get()
            if token is None:
                break
            yield token
    
    def cancel(self):
        self._cancelled = True
        if self._task:
            self._task.cancel()
```

---

## 6. Batch Processing

### High-Throughput Batch Pipeline
```python
from langchain_core.runnables import RunnableBatch
import asyncio
from typing import List, TypeVar
from dataclasses import dataclass

T = TypeVar('T')
R = TypeVar('R')

@dataclass
class BatchConfig:
    max_batch_size: int = 100
    max_wait_time: float = 0.1  # seconds
    max_concurrent_batches: int = 10

class BatchProcessor:
    """High-throughput batch processor with dynamic batching."""
    
    def __init__(self, process_fn: Callable[[List[T]], Awaitable[List[R]]], config: BatchConfig):
        self.process_fn = process_fn
        self.config = config
        self._queue: asyncio.Queue = asyncio.Queue()
        self._results: dict[int, asyncio.Future] = {}
        self._task: asyncio.Task = None
        self._counter = 0
    
    async def start(self):
        self._task = asyncio.create_task(self._run())
    
    async def stop(self):
        if self._task:
            self._task.cancel()
            try:
                await self._task
            except asyncio.CancelledError:
                pass
    
    async def process(self, item: T) -> R:
        future = asyncio.Future()
        request_id = self._counter
        self._counter += 1
        
        await self._queue.put((request_id, item, future))
        self._results[request_id] = future
        
        return await future
    
    async def _run(self):
        while True:
            batch = []
            request_ids = []
            
            # Collect batch
            try:
                # Get first item with timeout
                item = await asyncio.wait_for(
                    self._queue.get(), 
                    timeout=self.config.max_wait_time
                )
                batch.append(item[1])
                request_ids.append(item[0])
                
                # Collect more items up to batch size
                while len(batch) < self.config.max_batch_size:
                    try:
                        item = self._queue.get_nowait()
                        batch.append(item[1])
                        request_ids.append(item[0])
                    except asyncio.QueueEmpty:
                        break
            except asyncio.TimeoutError:
                continue
            
            if not batch:
                continue
            
            # Process batch
            try:
                results = await self.process_fn(batch)
                for req_id, result in zip(request_ids, results):
                    if req_id in self._results:
                        self._results[req_id].set_result(result)
                        del self._results[req_id]
            except Exception as e:
                for req_id in request_ids:
                    if req_id in self._results:
                        self._results[req_id].set_exception(e)
                        del self._results[req_id]

# Usage
async def batch_llm_call(prompts: List[str]) -> List[str]:
    # Single API call for multiple prompts
    responses = await llm.abatch(prompts)
    return [r.content for r in responses]

processor = BatchProcessor(batch_llm_call, BatchConfig(max_batch_size=50))
await processor.start()

# Process items with automatic batching
results = await asyncio.gather(*[processor.process(p) for p in prompts])
```

---

## 7. Model Selection and Routing

### Intelligent Model Router
```python
from enum import Enum
from dataclasses import dataclass
from typing import Dict, Callable, Awaitable

class TaskComplexity(Enum):
    SIMPLE = "simple"
    MODERATE = "moderate"
    COMPLEX = "complex"

@dataclass
class ModelConfig:
    name: str
    cost_per_1k: float
    latency_ms: int
    max_tokens: int
    capabilities: list[str]

MODEL_REGISTRY = {
    "gpt-4o-mini": ModelConfig("gpt-4o-mini", 0.00015, 500, 4096, ["chat", "simple_reasoning"]),
    "gpt-4o": ModelConfig("gpt-4o", 0.005, 1500, 4096, ["chat", "reasoning", "coding"]),
    "gpt-4o-turbo": ModelConfig("gpt-4o-turbo", 0.01, 1000, 4096, ["chat", "reasoning", "coding"]),
    "claude-3-5-sonnet": ModelConfig("claude-3-5-sonnet", 0.003, 2000, 4096, ["chat", "reasoning", "analysis"]),
}

class ModelRouter:
    """Route requests to optimal model based on task analysis."""
    
    def __init__(self):
        self.classifier = self._build_classifier()
    
    def _build_classifier(self):
        # Simple rule-based classifier
        def classify(prompt: str) -> TaskComplexity:
            # Check for complexity indicators
            complex_keywords = ["analyze", "compare", "design", "architect", "debug", "optimize"]
            moderate_keywords = ["explain", "summarize", "write", "create", "generate"]
            
            prompt_lower = prompt.lower()
            if any(k in prompt_lower for k in complex_keywords):
                return TaskComplexity.COMPLEX
            elif any(k in prompt_lower for k in moderate_keywords):
                return TaskComplexity.MODERATE
            return TaskComplexity.SIMPLE
        
        return classify
    
    def select_model(self, prompt: str, required_capabilities: list[str] = None) -> str:
        complexity = self.classifier(prompt)
        
        # Filter by capabilities
        candidates = [
            (name, config) for name, config in MODEL_REGISTRY.items()
            if not required_capabilities or all(c in config.capabilities for c in required_capabilities)
        ]
        
        if not candidates:
            # Fallback to most capable
            return max(MODEL_REGISTRY.items(), key=lambda x: len(x[1].capabilities))[0]
        
        # Select based on complexity
        if complexity == TaskComplexity.SIMPLE:
            # Cheapest model
            return min(candidates, key=lambda x: x[1].cost_per_1k)[0]
        elif complexity == TaskComplexity.MODERATE:
            # Balance cost/performance
            return min(candidates, key=lambda x: x[1].cost_per_1k * x[1].latency_ms)[0]
        else:
            # Most capable
            return max(candidates, key=lambda x: len(x[1].capabilities))[0]
    
    async def route_and_execute(self, prompt: str, **kwargs) -> str:
        model_name = self.select_model(prompt)
        model = init_chat_model(model_name)
        return await model.ainvoke(prompt, **kwargs)

# Usage
router = ModelRouter()

# Automatically selects best model
result = await router.route_and_execute("Write a Python function to sort a list")
# Uses gpt-4o-mini (simple)

result = await router.route_and_execute("Design a distributed system architecture for...")
# Uses gpt-4o or claude-3-5-sonnet (complex)
```

---

## 8. Quantization and Distillation

### Model Distillation Pipeline
```python
from langsmith import evaluate
from langchain.chat_models import init_chat_model

async def distill_model(teacher_model: str, student_model: str, dataset_name: str):
    """Distill knowledge from teacher to student model."""
    
    teacher = init_chat_model(teacher_model)
    student = init_chat_model(student_model)
    
    # Generate teacher responses for dataset
    teacher_chain = teacher | StrOutputParser()
    
    # Evaluate student against teacher
    def distillation_grader(inputs, outputs, reference_outputs):
        # Compare student output to teacher output
        student_out = outputs.get("output", "")
        teacher_out = reference_outputs.get("teacher_output", "")
        
        # Semantic similarity
        from sentence_transformers import SentenceTransformer
        encoder = SentenceTransformer("all-MiniLM-L6-v2")
        
        emb_student = encoder.encode(student_out)
        emb_teacher = encoder.encode(teacher_out)
        
        similarity = np.dot(emb_student, emb_teacher) / (
            np.linalg.norm(emb_student) * np.linalg.norm(emb_teacher)
        )
        
        return {"score": float(similarity), "value": "PASS" if similarity > 0.85 else "NEEDS_TRAINING"}
    
    # Create distillation dataset with teacher outputs
    distillation_data = []
    examples = client.list_examples(dataset_name=dataset_name)
    for ex in examples:
        teacher_response = await teacher_chain.ainvoke(ex.inputs)
        distillation_data.append({
            "inputs": ex.inputs,
            "outputs": {"teacher_output": teacher_response}
        })
    
    # Evaluate student
    results = evaluate(
        student | StrOutputParser(),
        data=distillation_data,
        evaluators=[distillation_grader],
        experiment_prefix=f"distillation-{teacher_model}-to-{student_model}",
    )
    
    return results
```

---

## 9. Profiling and Bottleneck Identification

### Comprehensive Profiler
```python
import cProfile
import pstats
import asyncio
from contextlib import asynccontextmanager
from typing import Dict, Any
from dataclasses import dataclass, field
import time

@dataclass
class ProfileResult:
    function: str
    calls: int
    total_time: float
    cumulative_time: float
    per_call: float

class AsyncProfiler:
    """Profile async code execution."""
    
    def __init__(self):
        self.profiler = cProfile.Profile()
        self.start_time = 0
    
    @asynccontextmanager
    async def profile(self):
        self.start_time = time.time()
        self.profiler.enable()
        try:
            yield self
        finally:
            self.profiler.disable()
    
    def get_stats(self, top_n: int = 20) -> list[ProfileResult]:
        stats = pstats.Stats(self.profiler)
        stats.sort_stats('cumulative')
        
        results = []
        for func, (cc, nc, tt, ct, callers) in stats.stats.items():
            if nc > 0:
                results.append(ProfileResult(
                    function=f"{func[0]}:{func[1]}({func[2]})",
                    calls=nc,
                    total_time=tt,
                    cumulative_time=ct,
                    per_call=tt/nc if nc > 0 else 0
                ))
        
        results.sort(key=lambda x: x.cumulative_time, reverse=True)
        return results[:top_n]
    
    def print_stats(self, top_n: int = 20):
        for r in self.get_stats(top_n):
            print(f"{r.function}: {r.calls} calls, {r.total_time:.4f}s total, {r.cumulative_time:.4f}s cumulative")

# Usage
profiler = AsyncProfiler()

async def profiled_chain(prompt: str):
    async with profiler.profile():
        result = await chain.ainvoke(prompt)
    return result

# Profile multiple runs
for prompt in test_prompts:
    await profiled_chain(prompt)

profiler.print_stats(30)
```

### LangSmith-Based Performance Analysis
```python
def analyze_performance_from_langsmith(project_name: str, hours: int = 24):
    """Analyze performance using LangSmith traces."""
    
    from datetime import datetime, timedelta
    
    end_time = datetime.utcnow()
    start_time = end_time - timedelta(hours=hours)
    
    runs = client.list_runs(
        project_name=project_name,
        start_time=start_time.isoformat() + "Z",
        end_time=end_time.isoformat() + "Z",
        run_type="llm",
        limit=10000,
    )
    
    df = pd.DataFrame([{
        "model": r.extra.get("metadata", {}).get("model", "unknown"),
        "latency_ms": r.latency_ms,
        "prompt_tokens": r.prompt_tokens,
        "completion_tokens": r.completion_tokens,
        "total_tokens": r.total_tokens,
        "error": r.error,
    } for r in runs])
    
    # Latency percentiles by model
    print("Latency by model:")
    for model in df["model"].unique():
        model_df = df[df["model"] == model]
        print(f"\n{model}:")
        print(f"  Count: {len(model_df)}")
        print(f"  P50: {model_df['latency_ms'].median():.0f}ms")
        print(f"  P95: {model_df['latency_ms'].quantile(0.95):.0f}ms")
        print(f"  P99: {model_df['latency_ms'].quantile(0.99):.0f}ms")
        print(f"  Error rate: {model_df['error'].notna().mean():.2%}")
    
    # Token efficiency
    df["tokens_per_ms"] = df["total_tokens"] / df["latency_ms"]
    print("\nToken efficiency (tokens/ms):")
    print(df.groupby("model")["tokens_per_ms"].mean().sort_values(ascending=False))
    
    return df
```

---

## 10. Benchmarks and Optimization Checklist

### Benchmark Framework
```python
import asyncio
import time
from dataclasses import dataclass
from typing import List, Callable, Awaitable

@dataclass
class BenchmarkResult:
    name: str
    iterations: int
    total_time: float
    avg_latency: float
    p50_latency: float
    p95_latency: float
    p99_latency: float
    throughput: float  # requests/second
    error_rate: float
    tokens_per_second: float

async def run_benchmark(
    name: str,
    fn: Callable[[], Awaitable[Any]],
    iterations: int = 100,
    concurrency: int = 10
) -> BenchmarkResult:
    """Run benchmark with controlled concurrency."""
    
    semaphore = asyncio.Semaphore(concurrency)
    latencies = []
    errors = 0
    total_tokens = 0
    
    async def run_one():
        nonlocal errors, total_tokens
        async with semaphore:
            start = time.perf_counter()
            try:
                result = await fn()
                latencies.append(time.perf_counter() - start)
                if hasattr(result, 'usage_metadata'):
                    total_tokens += result.usage_metadata.get('total_tokens', 0)
            except Exception:
                errors += 1
    
    start = time.perf_counter()
    await asyncio.gather(*[run_one() for _ in range(iterations)])
    total_time = time.perf_counter() - start
    
    latencies.sort()
    n = len(latencies)
    
    return BenchmarkResult(
        name=name,
        iterations=iterations,
        total_time=total_time,
        avg_latency=sum(latencies) / n if n > 0 else 0,
        p50_latency=latencies[n // 2] if n > 0 else 0,
        p95_latency=latencies[int(n * 0.95)] if n > 0 else 0,
        p99_latency=latencies[int(n * 0.99)] if n > 0 else 0,
        throughput=iterations / total_time,
        error_rate=errors / iterations,
        tokens_per_second=total_tokens / total_time if total_time > 0 else 0,
    )

# Compare configurations
async def compare_configs():
    configs = [
        ("gpt-4o-mini, no cache", lambda: chain_no_cache.ainvoke("test")),
        ("gpt-4o-mini, with cache", lambda: chain_with_cache.ainvoke("test")),
        ("gpt-4o, no cache", lambda: chain_gpt4o.ainvoke("test")),
    ]
    
    for name, fn in configs:
        result = await run_benchmark(name, fn, iterations=50, concurrency=10)
        print(f"\n{name}:")
        print(f"  Throughput: {result.throughput:.2f} req/s")
        print(f"  P50: {result.p50_latency*1000:.0f}ms")
        print(f"  P99: {result.p99_latency*1000:.0f}ms")
        print(f"  Error rate: {result.error_rate:.2%}")
```

### Production Optimization Checklist

| Category | Optimization | Status |
|----------|--------------|--------|
| **Caching** | L1/L2 cache for LLM responses | ☐ |
| **Caching** | Semantic cache for similar prompts | ☐ |
| **Caching** | SQLite/Redis persistence | ☐ |
| **Connection Pooling** | LLM client pool | ☐ |
| **Connection Pooling** | Database pool (async) | ☐ |
| **Connection Pooling** | HTTP client pool | ☐ |
| **Concurrency** | Semaphore-based limiting | ☐ |
| **Concurrency** | Async pipeline with backpressure | ☐ |
| **Token Optimization** | Prompt compression | ☐ |
| **Token Optimization** | Context summarization | ☐ |
| **Token Optimization** | Token counting/cost estimation | ☐ |
| **Streaming** | Low-latency token streaming | ☐ |
| **Streaming** | Cancellation support | ☐ |
| **Batching** | Dynamic request batching | ☐ |
| **Model Routing** | Complexity-based routing | ☐ |
| **Profiling** | Continuous profiling | ☐ |
| **Monitoring** | P50/P95/P99 latency alerts | ☐ |
| **Monitoring** | Cost tracking dashboards | ☐ |

### Quick Wins (Implement First)
1. **Enable response caching** - 50-80% latency reduction for repeated queries
2. **Use gpt-4o-mini for simple tasks** - 10x cost reduction
3. **Batch independent requests** - 3-5x throughput increase
4. **Stream responses** - Perceived latency near zero
5. **Connection pooling** - Eliminate connection overhead
6. **Async throughout** - Don't block event loop

## Official documentation refresh (verified 2026)

| Topic | Official page (full URL) | What changed / what it authorises |
|---|---|---|
| Cost tracking | https://docs.langchain.com/langsmith/cost-tracking | LangSmith records token usage and cost automatically for major providers, or accepts cost submitted manually on any run; the breakdown separates input, output and other costs. |
| Dashboards | https://docs.langchain.com/langsmith/dashboards | Prebuilt dashboards report trace count, latency, error rate, token usage, cost, tool and run-type statistics, and feedback scores. |
| Prebuilt middleware | https://docs.langchain.com/oss/python/langchain/middleware/built-in | Model and tool call limits, context editing, summarisation and provider tool search are available as production-ready middleware rather than hand-rolled wrappers. |
| LLM Gateway | https://docs.langchain.com/langsmith/llm-gateway | Routing model calls through one gateway endpoint applies organisation-wide fallbacks, spend limits, rate limits and data policies, and records every call as a trace. |
| Models | https://docs.langchain.com/oss/python/langchain/models | Model identifiers are passed as `"provider:model"` strings, and rate limiting is configured on the model itself. |
| Changelog | https://docs.langchain.com/oss/python/releases/changelog | `langchain` 1.5 adds decision-driven middleware for model routing and for blocking risky tool calls. |

### Corrections and current facts

- The quick-wins list quotes percentage and multiplier savings such as "50-80% latency reduction" and "10x cost reduction". These are not figures published by the documentation, so they should be presented as targets to measure rather than as expected outcomes.
- The model registry and pricing tables hardcode `gpt-4o`, `gpt-4o-mini`, `gpt-4o-turbo` and `claude-3-5-sonnet` with fixed per-token prices. Model identifiers and prices move, so the registry should be read from the configured model pricing rather than from literals in the guide.
- Cost is derived automatically from token counts, the model and the configured price for major providers. Manually calculated cost is the fallback for components LangSmith cannot price, such as custom retrieval steps.
- The agent-side controls for cost are middleware: model call limit, tool call limit, context editing and summarisation. A hand-written rate limiter at the model level limits request count only, not spend.
- The LLM Gateway is the documented way to enforce one spend limit and one fallback policy across an organisation. It accepts OpenAI Chat Completions, Anthropic Messages and OpenAI Responses request formats, and the request format is independent of the provider.
- The dashboard figures this guide measures by hand, trace count, latency, error rate, tokens, cost, tool statistics and feedback scores, are already reported per agent environment.
- Token cost and usage roll-ups are only complete when child runs carry the thread metadata, so the observability section should propagate `thread_id` to child runs.

### What to change in your code

- Replace the hardcoded `MODEL_REGISTRY` prices with values read from the configured model pricing, and keep the registry for identifiers and capabilities only.
- Add the prebuilt middleware for cost control, using model call limit and tool call limit for budgets and context editing for token reduction, instead of only relying on request-rate limiting.
- Route model calls through the LLM Gateway where organisation-wide spend limits, fallbacks and data policies are required.
- Measure the quick wins with the LangSmith dashboards and report observed values rather than the fixed percentages currently listed.

```python
from langchain.agents import create_agent
from langchain.agents.middleware import ModelCallLimitMiddleware

agent = create_agent(
    model="openai:gpt-6.1-sol",
    tools=[search_tool],
    middleware=[ModelCallLimitMiddleware(thread_limit=10)],
)
```