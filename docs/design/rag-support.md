# RAG Support for Alphaseek

> Design document for [Issue #1: Support RAG in alphaseek](https://github.com/alphaseek-org/alphaseek/issues/1)

## 1. Motivation

**Background:**

As an AI agent, Alphaseek needs reliable access to indexed knowledge for industry analysis and research tasks. A live-search-only `knowledge_search` has limitations:

- No persistence: repeated queries re-fetch the same content
- No semantic search: queries must match keywords exactly
- Latency: every search requires live crawling
- No offline cache: each uncached query depends on live network access

**Target:**

Implement RAG (Retrieval-Augmented Generation) to:

1. Build a persistent knowledge base from web crawls
2. Enable semantic search over collected content
3. Reduce latency for repeated or similar queries
4. Support scheduled background knowledge collection

## 2. Function Specification

### Ownership Model

RAG indexing is owned by `webhub`, not by the Alphaseek bridge system.

- `webhub` runs as a standalone daemon and owns query scheduling, DDGS search, search-engine link expansion, URL task dispatch, and query metadata.
- Each candidate URL is handled by one Flame runner task. That task owns link status checks, crawling, embeddings, Qdrant writes, and Redis link status updates.
- Alphaseek keeps the `knowledge_search` tool surface and reads only from the RAG index.
- Both processes share the existing Alphaseek configuration so provider, API key, base URL, and embedding model selection remain in one place.
- Redis is the authoritative query source after startup. Configured seed queries and agent-added queries are both persisted there.

### Configuration

Webhub reuses the existing Alphaseek config file, usually `~/.alphaseek/config.toml`, for provider credentials and embedding model selection.

```toml
[agent]
provider = "openai"
# Optional for OpenAI-compatible providers such as NVIDIA-hosted models.
# base_url = "https://api.openai.com/v1"

# API keys are loaded by Config.load() from provider-specific environment
# variables, ALPHASEEK_API_KEY, OPENAI_API_KEY, keyring, or config fallback.

[[agent.models]]
name = "OpenAI Embedding Small"
model = "text-embedding-3-small"
endpoint = "/v1/embeddings"
tags = ["embedding"]
vector_size = 1536
```

RAG runtime configuration lives in the same config file to keep deployment simple. CLI flags may override these values for local Webhub runs.

```toml
[rag]
redis_url = "redis://localhost:6379"
qdrant_url = "http://localhost:6333"
collection_name = "alphaseek_knowledge"
crawl_interval_seconds = 3600
max_results_per_query = 10
score_threshold = 0.7
max_result_size = 4000

# Seed queries are loaded into Redis idempotently at daemon startup.
# Once loaded, Redis becomes the authoritative source.
[[rag.queries]]
query = "AI industry news"

[[rag.queries]]
query = "semiconductor policy China"
```

**Query Storage Architecture:**

| Source | Storage | Behavior |
|--------|---------|----------|
| Config `[[rag.queries]]` | Seed to Redis | Loaded on startup idempotently |
| CLI `webhub --seed` | Seed to Redis | Useful for ad-hoc local runs |
| Agent runtime `knowledge_search` | Redis | Added directly for future crawling |
| Authoritative source | Redis | Daemon reads all active queries from Redis |

**Configuration Inputs:**

| Input | Purpose | Default |
|-------|---------|---------|
| `agent.provider` | Provider selected by shared Alphaseek config | `openai` |
| `agent.base_url` | Optional OpenAI-compatible API base URL | provider default |
| `[[agent.models]]` with `embedding` tag | Embedding model and vector size | required for RAG |
| `ALPHASEEK_API_KEY`, provider-specific key, or `OPENAI_API_KEY` | Embedding API key | required for embeddings |
| `rag.redis_url` / `--redis-url` | Redis connection URL | `redis://localhost:6379` |
| `rag.qdrant_url` / `--qdrant-url` | Qdrant connection URL | `http://localhost:6333` |
| `rag.collection_name` / `--collection` | Qdrant collection name | `alphaseek_knowledge` |

### API

**knowledge_search function (enhanced):**

```python
async def knowledge_search(
    context: AgentSessionContext,
    query: str,
    max_results: int = 5,
) -> list[dict[str, Any]]:
    """
    Search the RAG cache.

    Flow:
    1. Best-effort add query to Redis for Webhub to crawl.
    2. Best-effort generate a query embedding using shared config.
    3. Best-effort search Qdrant for semantically similar cached content.
    4. Return cached results.
    5. Return [] if RAG is unavailable or empty.

    Returns:
        List of {url, content, status, message, score} items.
        content must be size-limited before returning to the agent.
    """
```

The agent process must not own background indexing. It may enqueue the query and read cached results, but Webhub remains responsible for crawling, embedding, and Qdrant upserts.

### CLI

```bash
# Run Webhub as the scheduled RAG daemon.
webhub

# Run a single crawl/index cycle and exit.
webhub --once

# Override runtime settings for local runs.
webhub --redis-url redis://localhost:6379
webhub --qdrant-url http://localhost:6333
webhub --collection alphaseek_knowledge

# Seed Redis without adding a bridge config.
webhub --seed "AI industry news" --seed "semiconductor policy China"
```

Webhub is a standalone process and is not started through the Alphaseek bridge CLI.

### Scope

**In Scope:**

- Standalone Webhub daemon for scheduled web crawling and indexing
- Shared Alphaseek configuration for provider/API key/base URL/embedding model selection
- Redis query list and link status registry
- Qdrant vector storage for content embeddings
- Enhanced `knowledge_search` with RAG-only vector similarity search
- Size guards for embedding inputs and tool-result content returned to the model

**Out of Scope:**

- Training custom embedding models
- Sophisticated chunking, reranking, or hybrid search
- Multi-tenant isolation
- Web UI for RAG management

**Limitations:**

- Requires Redis and Qdrant infrastructure for cached retrieval
- Requires an OpenAI-compatible embeddings API
- Initial queries still need crawl/index time before cache hits improve

### Feature Interaction

**Related Features:**

- `knowledge_search` registration in `alphaseek/functions/manager.py`
- `knowledge_search` in `alphaseek/functions/web.py`
- Shared model tags and provider config in `alphaseek/config.py`
- Webhub crawling/searching in `webhub/`

**Updates Required:**

- Add Webhub runtime config parsing to the shared Alphaseek config model.
- Add a RAG client path for `knowledge_search` that can enqueue Redis queries and search Qdrant best-effort.
- Ensure Webhub selects the first configured model tagged `embedding`, including its `vector_size`.
- Add focused tests for config parsing, RAG-unavailable empty results, Qdrant failure behavior, and result size limiting.

## 3. Implementation Detail

### Architecture

```text
                         Shared Alphaseek Config
                  provider / api key / base_url / embedding model
                                      |
                    +-----------------+-----------------+
                    |                                   |
                    v                                   v
           Alphaseek Agent                         Webhub Daemon
          knowledge_search                     scheduled crawl loop
                    |                                   |
                    | best-effort enqueue               | read queries
                    v                                   v
              +-------------+     status/update    +-------------+
              |    Redis    |<---------------------| Link/Query  |
              | query list  |                      | managers    |
              | link state  |--------------------->|             |
              +-------------+                      +-------------+
                    |                                   |
                    | cached lookup                     | crawl web
                    v                                   v
              +-------------+     upsert vectors   +-------------+
              |   Qdrant    |<---------------------| Embeddings  |
              | collection  |                      | URL tasks   |
              +-------------+                      +-------------+
```

### Components

| Component | Location | Responsibility |
|-----------|----------|----------------|
| `WebhubDaemon` | `webhub/daemon.py` | Daemon lifecycle, scheduling, DDGS search, local search-engine expansion, candidate aggregation, runner task dispatch, and query metadata |
| `QueryManager` | `webhub/query.py` | Redis query list and query metadata |
| `VectorStore` | `webhub/vector.py` | Qdrant collection management, upserts, and search |
| `EmbeddingService` | `webhub/embedding.py` | OpenAI-compatible embedding generation from shared config |
| `CrawlTaskConfig` / runner URL task | `webhub/crawl.py` | Per-candidate runner task configuration, Redis link state machine, page extraction, embedding generation, Qdrant upserts, and Redis link status updates |
| `webhub.crawl` | `webhub/crawl.py` | Flame runner dispatch for URL crawl tasks, local Playwright search-engine link extraction, and trafilatura page extraction helper |
| `knowledge_search` | `alphaseek/functions/web.py` | Agent-facing RAG-only cached search |

### Data Structures

**Redis: Query List**

```text
Key: alphaseek:queries
Type: LIST
Value: query strings in crawl order

Key: alphaseek:query:<query_hash>
Type: HASH
Fields:
    query: "AI industry news"
    source: "config|cli|agent"
    created_at: "2026-06-14T10:00:00Z"
    last_crawled: "2026-06-14T11:00:00Z"
    crawl_count: 5
```

**Redis: Link Registry**

```text
Key: webhub:link:<url_hash>
Type: HASH with Redis TTL
Fields:
    url: "https://example.com/article"
    status: "pending|crawling|completed|failed"
    crawl_time: "2026-06-14T10:30:00Z"
    content_hash: "sha256:..."
    chunk_count: 3
    error: "timeout"
    query: "AI industry news"
    created_at: "2026-06-14T10:20:00Z"

Key: webhub:links:status:<status>
Type: SET
Value: URLs currently in that status
```

Current crawl coordination is intentionally simple: each runner URL task drives a small Redis-backed link state machine. Following the Flame executor-manager pattern, Webhub claims missing links with an atomic Redis write that transitions the URL directly to `crawling`; any existing status returns a skipped result. After page extraction and indexing, the task transitions the link to `completed` or `failed`. Completed links record the full-page `content_hash` and persisted `chunk_count` so operators can reconcile Redis link state with the deterministic Qdrant chunk IDs for that URL.

**Qdrant: Document Schema**

```json
{
  "id": "uuid-derived-from-url-or-chunk",
  "vector": [0.1, 0.2],
  "payload": {
    "url": "https://example.com/article",
    "content": "One content chunk from the crawled page...",
    "title": "Article Title",
    "crawl_time": "2026-06-14T10:30:00Z",
    "query": "AI industry news",
    "content_hash": "sha256:...",
    "chunk_hash": "sha256:...",
    "chunk_index": 0,
    "chunk_count": 3
  }
}
```

The full crawled page is represented across all chunks for a URL. Storage must not truncate page content; only embedding-sized chunk boundaries and returned tool-output caps are allowed.

### Algorithms

**Search Flow:**

```python
async def knowledge_search(context, query, max_results=5):
    max_results = clamp(max_results, min_value=1, max_value=10)

    try:
        await rag_client.add_query(query, source="agent")
    except RagUnavailable:
        logger.info("RAG query enqueue unavailable")

    try:
        query_embedding = await embedding_service.embed(query, input_type="query")
        cached_results = await vector_store.search(
            query_embedding=query_embedding,
            limit=max_results,
            score_threshold=config.rag.score_threshold,
        )
    except RagUnavailable:
        logger.info("RAG search unavailable")
        return []

    return format_and_limit_results(cached_results)
```

**Daemon Crawl Loop:**

```python
async def crawl_loop():
    await load_shared_alphaseek_config()
    await seed_queries_from_config_and_cli()

    while not shutdown_event.is_set():
        queries = await query_manager.get_all_queries()
        crawl_candidates = []

        for query in queries:
            search_results = await search_ddgs(
                query,
                max_results=config.rag.max_results_per_query,
            )

            for result in search_results:
                if result.is_search_engine:
                    links = await extract_links_from_search_engines([result.url])
                    crawl_candidates.extend(
                        CrawlCandidate(url=link, query=query, title=None)
                        for link in links
                    )
                else:
                    crawl_candidates.append(
                        CrawlCandidate(url=result.url, query=query, title=result.title)
                    )

        # Do not dedupe here or in pre-runner extraction. Each candidate is
        # dispatched to a runner task, and that task decides from Redis link
        # status whether the URL should crawl.
        await crawl_candidates_with_runner(
            crawl_candidates,
            build_crawl_task_config(shared_config),
        )

        for query in queries:
            if query_was_searched_successfully(query):
                await query_manager.mark_crawled(query)

        await sleep_until_next_interval()
```

**Runner URL Task Workflow:**

```python
def runner_url_task(candidate, task_config):
    redis = connect_redis(task_config.redis_url)

    if not redis.claim_link(candidate.url, candidate.query, status="crawling"):
        return {"url": candidate.url, "status": "skipped"}

    try:
        page = render_with_playwright_and_extract(candidate.url)
    except Exception as exc:
        redis.set_link_status(candidate.url, "failed", error=str(exc))
        return {"url": candidate.url, "status": "failed"}

    if not page.content:
        redis.set_link_status(candidate.url, "failed", error=page.error)
        return {"url": candidate.url, "status": "failed"}

    chunks = split_document_content(page.content)
    embeddings = embed_with_openai_compatible_client(chunks, task_config)

    qdrant.delete_points(url=candidate.url)
    qdrant.upsert(points=[
        build_chunk_point(
            collection=task_config.collection_name,
            url=candidate.url,
            content=chunk,
            embedding=embedding,
            query=candidate.query,
            title=candidate.title,
            chunk_index=index,
            chunk_count=len(chunks),
            full_content_hash=sha256(page.content),
        )
        for index, (chunk, embedding) in enumerate(zip(chunks, embeddings))
    ])
    redis.set_link_status(candidate.url, "completed", chunk_count=len(chunks))
    return {"url": candidate.url, "status": "completed"}
```

**Crawler Backend:**

```python
async def crawl_candidates_with_runner(candidates, task_config):
    with Runner(
        "webhub-crawler",
        dependencies=[
            "playwright",
            "trafilatura",
            "beautifulsoup4",
            "redis",
            "qdrant-client",
            "openai",
        ],
        python_version="3.12",
    ) as runner:
        service = runner.service(runner_url_task, autoscale=True)
        futures = [
            service(candidate, task_config)
            for candidate in candidates
        ]
        return [future.get() for future in futures]


def render_with_playwright(url):
    driver.get(url)
    html = driver.page_source
    content = trafilatura.extract(html, output_format="markdown", url=url)
    return {"url": url, "content": content}
```

### System Considerations

**Performance:**

- Qdrant lookup is the only `knowledge_search` retrieval path; unavailable RAG returns an empty result set.
- Embedding generation should batch document embeddings where practical.
- Embedding input and returned tool content must be capped to avoid context-window failures.

**Scalability:**

- Redis is the coordination point for query lists and URL status.
- Run one Webhub daemon per Redis/Qdrant namespace unless atomic URL claiming is added later.
- Qdrant collection size and payload size should be monitored because storing full page bodies can grow quickly.

**Reliability:**

- RAG dependency failures must not break `knowledge_search`; they return an empty result set and leave crawling to the daemon.
- Failed URLs should use retry/backoff metadata instead of immediate tight-loop retries.
- Graceful shutdown should close Redis, Qdrant, and embedding clients.

**Resource Usage:**

- Memory: Webhub daemon plus Redis/Qdrant clients
- Disk: Qdrant vectors and payloads
- Network: web search, page crawling, and embedding API calls

**Security:**

- API keys stay in shared Alphaseek config handling, preferably environment variables or keyring.
- Redis and Qdrant should be private infrastructure.
- Do not store private user prompts or session messages in Qdrant; only public crawled web content and retrieval metadata.

**Observability:**

- Logs: crawl status, dependency failures, search latency, embedding failures
- Metrics: query count, crawl success rate, skipped URL count, cache hit rate, Qdrant result count

### Dependencies

**External:**

- Redis >= 6.0
- Qdrant >= 1.7
- OpenAI-compatible embeddings API

**Python Packages:**

```text
redis>=5.0
qdrant-client>=1.7
openai>=1.0
ddgs>=9.0
flamepy>=0.6
playwright>=1.40.0
trafilatura>=1.12
beautifulsoup4>=4.12
```

**Internal:**

- `webhub.cli` - standalone Webhub CLI entry point
- `webhub.daemon` - RAG daemon orchestration
- `webhub.crawl` - Flame runner URL tasks, local Playwright search-engine link extraction, and trafilatura page extraction
- `webhub.search` - DuckDuckGo search
- `alphaseek.config` - shared provider/API/model configuration
- `alphaseek.functions.web` - RAG-only `knowledge_search`

## 4. Use Cases

### Use Case 1: Agent Research Query

**Description:** Agent needs information about recent AI regulations.

**Workflow:**

1. Agent calls `knowledge_search(query="AI regulation 2026")`.
2. Query is added to Redis best-effort for Webhub to crawl.
3. Qdrant is searched for semantically similar cached content.
4. Cached articles are returned with capped content.
5. If no cached results exist yet, `knowledge_search` returns an empty list.

**Expected Outcome:** Agent receives relevant cached results once Webhub has indexed matching content.

### Use Case 2: Scheduled Knowledge Building

**Description:** Build a knowledge base for daily industry analysis.

**Workflow:**

1. Configure shared provider and embedding model in `~/.alphaseek/config.toml`.
2. Configure RAG/Webhub seeds in the same file:
   ```toml
   [[rag.queries]]
   query = "semiconductor industry news"

   [[rag.queries]]
   query = "AI chip market analysis"
   ```
3. Start daemon: `webhub`.
4. Every interval, Webhub:
   - Reads query strings from Redis list key `alphaseek:queries`
   - Searches each query with DDGS
   - Uses locally rendered Playwright search-engine result pages to extract real outbound links without daemon-side deduplication
   - Passes the full link candidate stream to Flame runner tasks
   - Each URL task uses the Redis-backed link state machine to skip, claim, complete, or fail the URL
   - Each URL task crawls with Playwright and trafilatura
   - Each URL task generates embeddings with the shared embedding model
   - Each URL task stores vectors and payloads in Qdrant
   - Each URL task marks URL status in Redis as `completed` or `failed`
5. Agent `knowledge_search` calls benefit from pre-cached content.

**Expected Outcome:** After sustained operation, common industry-analysis queries are served primarily from the local semantic cache.

### Use Case 3: Cache Miss

**Description:** Agent queries a topic that is not yet in the knowledge base.

**Workflow:**

1. Agent calls `knowledge_search(query="quantum computing startups")`.
2. Query is added to Redis for future Webhub crawling.
3. Qdrant search returns no useful results.
4. `knowledge_search` returns an empty list for the current request.
5. Webhub later crawls and indexes the query on its normal schedule.

**Expected Outcome:** Future similar requests can hit the cache after the daemon indexes the query.

## 5. References

**Related Documents:**

- [Function Calling Feature](features/function-calling.md)
- [Model Tags Selection](features/model-tags-selection.md)

**External References:**

- [Qdrant Documentation](https://qdrant.tech/documentation/)
- [Redis Documentation](https://redis.io/docs/)
- [OpenAI Embeddings](https://platform.openai.com/docs/guides/embeddings)

**Implementation References:**

- `webhub/cli.py` - Standalone Webhub CLI
- `webhub/daemon.py` - Webhub daemon implementation
- `webhub/query.py` - Redis query manager
- `webhub/crawl.py` - Search-engine link extraction and runner URL task dispatch
- `webhub/vector.py` - Qdrant vector store
- `webhub/embedding.py` - Shared-config embedding service
- `alphaseek/functions/web.py` - Current `knowledge_search` implementation
