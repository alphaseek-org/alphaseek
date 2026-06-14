# RAG Support for Alphaseek

> Design document for [Issue #1: Support RAG in alphaseek](https://github.com/alphaseek-org/alphaseek/issues/1)

## 1. Motivation

**Background:**

As an AI agent, Alphaseek needs reliable access to up-to-date knowledge for industry analysis and research tasks. The current `knowledge_search` function performs real-time web searches via Tavily or DuckDuckGo, which has limitations:

- No persistence: repeated queries re-fetch the same content
- No semantic search: queries must match keywords exactly
- Latency: every search requires live crawling
- No offline capability: requires internet for each query

**Target:**

Implement RAG (Retrieval-Augmented Generation) to:

1. Build a persistent knowledge base from web crawls
2. Enable semantic search over collected content
3. Reduce latency for repeated/similar queries
4. Support scheduled background knowledge collection

## 2. Function Specification

### Configuration

```toml
[rag]
enabled = true
redis_url = "redis://localhost:6379"
qdrant_url = "http://localhost:6333"
collection_name = "alphaseek_knowledge"
embedding_model = "text-embedding-3-small"
crawl_interval_hours = 1
max_results_per_query = 10

[[rag.queries]]
query = "AI industry news"
enabled = true

[[rag.queries]]
query = "semiconductor policy China"
enabled = true
```

**Environment Variables:**

| Variable | Description | Default |
|----------|-------------|---------|
| `ALPHASEEK_REDIS_URL` | Redis connection URL | `redis://localhost:6379` |
| `ALPHASEEK_QDRANT_URL` | Qdrant vector DB URL | `http://localhost:6333` |
| `OPENAI_API_KEY` | For embeddings (text-embedding-3-small) | Required |

### API

**knowledge_search function (enhanced):**

```python
async def knowledge_search(
    context: AgentSessionContext,
    query: str,
    max_results: int = 5,
) -> list[dict[str, Any]]:
    """
    Search the knowledge base for relevant information.
    
    Flow:
    1. Put query to Redis queue (for daemon to process)
    2. Search Qdrant for semantically similar content
    3. Return cached results immediately
    4. If no cached results, fall back to live web search
    
    Returns:
        List of {url, content, status, message, score} items
    """
```

### CLI

```bash
# Start webhub daemon (crawls queries every hour)
alphaseek --bridge webhub

# Run as background daemon
alphaseek --bridge webhub --daemon

# Stop daemon
alphaseek --stop-bridge webhub

# One-time crawl (no daemon)
alphaseek --crawl-once

# Show RAG status
alphaseek --rag-status
```

### Scope

**In Scope:**
- Webhub daemon for scheduled web crawling
- Redis queue for query management and link status tracking
- Qdrant vector storage for content embeddings
- Enhanced `knowledge_search` with vector similarity search
- Fallback to live search when no cached results

**Out of Scope:**
- Custom embedding models (uses OpenAI embeddings)
- Document chunking strategies (full page as single document)
- Multi-tenant isolation
- Web UI for RAG management

**Limitations:**
- Requires Redis and Qdrant infrastructure
- Embedding costs for OpenAI API
- Initial crawl latency before cache is populated

### Feature Interaction

**Related Features:**
- `knowledge_search` function in `alphaseek/functions/manager.py`
- `web_search`, `web_crawl` in `alphaseek/functions/web.py`
- Bridge system in `alphaseek/bridges/`
- Webhub crawling in `webhub/`

**Updates Required:**
- `knowledge_search` implementation to query Qdrant first
- `AgentSessionContext` to include RAG client references
- Configuration loading in `alphaseek/config.py`

## 3. Implementation Detail

### Architecture

```
┌─────────────────────────────────────────────────────────────────┐
│                        Alphaseek Agent                          │
│  ┌──────────────────┐                                           │
│  │ knowledge_search │──────┐                                    │
│  └──────────────────┘      │                                    │
└────────────────────────────┼────────────────────────────────────┘
                             │
              ┌──────────────┴──────────────┐
              │                             │
              ▼                             ▼
┌─────────────────────┐         ┌─────────────────────┐
│       Redis         │         │       Qdrant        │
│  ┌───────────────┐  │         │  ┌───────────────┐  │
│  │ Query Queue   │  │         │  │  Embeddings   │  │
│  │ (new queries) │  │         │  │  Collection   │  │
│  ├───────────────┤  │         │  └───────────────┘  │
│  │ Link Registry │  │         │                     │
│  │ (url, status, │  │         │                     │
│  │  crawl_time)  │  │         │                     │
│  └───────────────┘  │         │                     │
└─────────┬───────────┘         └─────────────────────┘
          │                               ▲
          │ Poll queries                  │ Store embeddings
          ▼                               │
┌─────────────────────────────────────────┴───────────────────────┐
│                      Webhub Daemon                              │
│  ┌────────────┐    ┌────────────┐    ┌────────────────────┐    │
│  │  Scheduler │───▶│  Crawler   │───▶│ Embedding Generator│    │
│  │ (hourly)   │    │ (Selenium) │    │ (OpenAI API)       │    │
│  └────────────┘    └────────────┘    └────────────────────┘    │
└─────────────────────────────────────────────────────────────────┘
```

### Components

| Component | Location | Responsibility |
|-----------|----------|----------------|
| `WebhubBridge` | `alphaseek/bridges/webhub/bridge.py` | Daemon lifecycle, scheduling |
| `QueryManager` | `alphaseek/bridges/webhub/query.py` | Redis queue operations |
| `LinkRegistry` | `alphaseek/bridges/webhub/links.py` | URL status tracking in Redis |
| `VectorStore` | `alphaseek/bridges/webhub/vector.py` | Qdrant operations |
| `EmbeddingService` | `alphaseek/bridges/webhub/embedding.py` | OpenAI embedding generation |
| `knowledge_search` | `alphaseek/functions/web.py` | Enhanced search function |

### Data Structures

**Redis: Query Queue**
```
Key: alphaseek:queries
Type: List (FIFO queue)
Value: JSON string
{
    "query": "AI industry news",
    "timestamp": "2024-01-15T10:00:00Z",
    "source": "config|agent"
}
```

**Redis: Link Registry**
```
Key: alphaseek:links:<url_hash>
Type: Hash
Fields:
    url: "https://example.com/article"
    status: "pending|crawling|completed|failed"
    crawl_time: "2024-01-15T10:30:00Z"
    content_hash: "sha256:..."
    error: "timeout" (if failed)
    ttl: 86400 (24 hours)
```

**Qdrant: Document Schema**
```json
{
    "id": "uuid",
    "vector": [0.1, 0.2, ...],  // 1536 dimensions for text-embedding-3-small
    "payload": {
        "url": "https://example.com/article",
        "content": "Article text...",
        "title": "Article Title",
        "crawl_time": "2024-01-15T10:30:00Z",
        "query": "AI industry news"
    }
}
```

### Algorithms

**Search Flow:**
```python
async def knowledge_search(context, query, max_results=5):
    # 1. Queue query for future crawling
    await query_manager.enqueue(query, source="agent")
    
    # 2. Generate query embedding
    query_embedding = await embedding_service.embed(query)
    
    # 3. Search Qdrant for similar content
    results = await vector_store.search(
        vector=query_embedding,
        limit=max_results,
        score_threshold=0.7
    )
    
    # 4. If sufficient results, return cached
    if len(results) >= max_results:
        return format_results(results)
    
    # 5. Fallback to live search for remaining
    live_results = await web_search(context, query, max_results - len(results))
    
    # 6. Store live results for future (async, non-blocking)
    asyncio.create_task(store_results(live_results, query))
    
    return format_results(results) + live_results
```

**Daemon Crawl Loop:**
```python
async def crawl_loop():
    while not shutdown_event.is_set():
        # 1. Get pending queries from Redis
        queries = await query_manager.get_pending()
        
        for query in queries:
            # 2. Search web for URLs
            search_results = await search_ddgs(query, max_results=10)
            
            for result in search_results:
                url = result.url
                
                # 3. Check if URL needs crawling
                if await link_registry.needs_crawl(url):
                    await link_registry.set_status(url, "crawling")
                    
                    # 4. Crawl content
                    content = await crawl_url(url)
                    
                    if content:
                        # 5. Generate embedding
                        embedding = await embedding_service.embed(content)
                        
                        # 6. Store in Qdrant
                        await vector_store.upsert(url, content, embedding, query)
                        
                        await link_registry.set_status(url, "completed")
                    else:
                        await link_registry.set_status(url, "failed")
        
        # 7. Wait for next interval
        await asyncio.sleep(crawl_interval_seconds)
```

### System Considerations

**Performance:**
- Qdrant search: <100ms for 100K documents
- Embedding generation: ~200ms per document (batch for efficiency)
- Redis operations: <10ms

**Scalability:**
- Qdrant supports horizontal scaling with sharding
- Redis can be clustered for high availability
- Daemon can run multiple instances with Redis-based coordination

**Reliability:**
- Atomic status updates in Redis prevent duplicate crawls
- Failed URLs are retried with exponential backoff
- Daemon graceful shutdown preserves queue state

**Resource Usage:**
- Memory: ~100MB for daemon + Redis client
- Disk: Qdrant storage (~1KB per document with embedding)
- Network: Embedding API calls, web crawling

**Security:**
- API keys stored in environment variables
- Redis/Qdrant should be on private network
- No user data stored in vector DB

**Observability:**
- Logging: crawl status, search latency, error rates
- Metrics: queue depth, crawl success rate, cache hit rate

### Dependencies

**External:**
- Redis >= 6.0
- Qdrant >= 1.7
- OpenAI API (for embeddings)

**Python Packages:**
```
redis>=5.0
qdrant-client>=1.7
openai>=1.0
```

**Internal:**
- `webhub.crawl` - Selenium-based crawling
- `webhub.search` - DuckDuckGo search
- `alphaseek.bridges.base` - Daemon patterns

## 4. Use Cases

### Use Case 1: Agent Research Query

**Description:** Agent needs information about recent AI regulations.

**Workflow:**
1. Agent calls `knowledge_search(query="AI regulation 2024")`
2. Query is added to Redis queue
3. Qdrant is searched for similar cached content
4. If 3 cached articles found (score > 0.7), return them
5. If only 1 found, also perform live search for 4 more
6. Return combined results to agent

**Expected Outcome:** Agent receives 5 relevant articles within 2 seconds (vs 10+ seconds for all-live search).

### Use Case 2: Scheduled Knowledge Building

**Description:** Build knowledge base for daily industry analysis.

**Workflow:**
1. Configure queries in `config.toml`:
   ```toml
   [[rag.queries]]
   query = "semiconductor industry news"
   [[rag.queries]]
   query = "AI chip market analysis"
   ```
2. Start daemon: `alphaseek --bridge webhub --daemon`
3. Every hour, daemon:
   - Searches each configured query
   - Crawls new URLs not in registry
   - Generates embeddings and stores in Qdrant
4. Agent's `knowledge_search` queries benefit from pre-cached content

**Expected Outcome:** After 24 hours, knowledge base has ~200 relevant articles covering configured topics.

### Use Case 3: Cache Miss with Fallback

**Description:** Agent queries topic not in knowledge base.

**Workflow:**
1. Agent calls `knowledge_search(query="quantum computing startups")`
2. Query added to Redis for future crawling
3. Qdrant search returns 0 results (new topic)
4. System falls back to live `web_search`
5. Live results returned to agent immediately
6. Background task stores results in Qdrant for future

**Expected Outcome:** Agent gets results (with live search latency), and future queries for similar topics will hit cache.

## 5. References

**Related Documents:**
- [Bridge Daemon Mode Design](archive/BRIDGE_DAEMON_MODE.md)
- [Function Calling Feature](features/function-calling.md)

**External References:**
- [Qdrant Documentation](https://qdrant.tech/documentation/)
- [Redis Documentation](https://redis.io/docs/)
- [OpenAI Embeddings](https://platform.openai.com/docs/guides/embeddings)

**Implementation References:**
- `webhub/crawl.py` - Existing crawl implementation
- `alphaseek/bridges/cli/bridge.py` - Daemon pattern reference
- `alphaseek/functions/web.py` - Current `web_search` implementation
