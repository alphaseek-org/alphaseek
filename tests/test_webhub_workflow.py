from __future__ import annotations

import sys
from types import ModuleType, SimpleNamespace
from typing import Any

from alphaseek.config import Config
from alphaseek.models import ModelConfig
from webhub.crawl import (
    STATUS_COMPLETED,
    STATUS_CRAWLING,
    STATUS_FAILED,
    STATUS_SKIPPED,
    CompletedLinkState,
    CrawlingLinkState,
    CrawlTaskConfig,
    CrawlTaskOutcome,
    CrawlURLTask,
    FailedLinkState,
    LinkStateMachine,
    PendingLinkState,
    RenderOutputFormat,
    SavingLinkState,
    crawl_and_save,
    crawl_urls,
    extract_links_from_html,
    extract_links_from_search_engines,
)
from webhub.daemon import WebhubDaemon
from webhub.embedding import EmbeddingService
from webhub.models import CrawlCandidate, SearchResult, WebhubConfig
from webhub.query import QUERIES_LIST_KEY, QUERY_META_PREFIX, QueryManager
from webhub.rag import MAX_EMBEDDING_CHARS, build_content_hash, split_document_content
from webhub.vector import VectorStore


class FakeRedis:
    def __init__(self) -> None:
        self.lists: dict[str, list[str]] = {}
        self.hashes: dict[str, dict[str, Any]] = {}

    async def exists(self, key: str) -> bool:
        return key in self.lists or key in self.hashes

    async def rpush(self, key: str, value: str) -> int:
        self.lists.setdefault(key, []).append(value)
        return len(self.lists[key])

    async def lrange(self, key: str, start: int, end: int) -> list[str]:
        values = self.lists.get(key, [])
        stop = None if end == -1 else end + 1
        return values[start:stop]

    async def hset(
        self,
        key: str,
        field: str | None = None,
        value: Any | None = None,
        mapping: dict[str, Any] | None = None,
    ) -> int:
        hash_value = self.hashes.setdefault(key, {})
        if mapping:
            hash_value.update(mapping)
        elif field is not None:
            hash_value[field] = value
        return 1

    async def hgetall(self, key: str) -> dict[str, Any]:
        return self.hashes.get(key, {})

    async def hincrby(self, key: str, field: str, amount: int) -> int:
        hash_value = self.hashes.setdefault(key, {})
        current = int(hash_value.get(field, 0))
        updated = current + amount
        hash_value[field] = str(updated)
        return updated

    async def lrem(self, key: str, count: int, value: str) -> int:
        values = self.lists.get(key, [])
        removed = len([item for item in values if item == value])
        self.lists[key] = [item for item in values if item != value]
        return removed

    async def delete(self, key: str) -> int:
        existed = key in self.hashes
        self.hashes.pop(key, None)
        return int(existed)


class SyncFakeRedis:
    def __init__(self, status: str | None = None) -> None:
        self.status = status
        self.hashes: dict[str, dict[str, Any]] = {}
        self.sets: dict[str, set[str]] = {}
        self.closed = False
        self.hsetnx_result = True

    def exists(self, key: str) -> bool:
        return key in self.hashes

    def hget(self, key: str, field: str) -> Any:
        if self.status is not None and field == "status":
            return self.status
        return self.hashes.get(key, {}).get(field)

    def hset(
        self,
        key: str,
        field: str | None = None,
        value: Any | None = None,
        mapping: dict[str, Any] | None = None,
    ) -> int:
        hash_value = self.hashes.setdefault(key, {})
        if mapping:
            hash_value.update(mapping)
        elif field is not None:
            hash_value[field] = value
        return 1

    def hsetnx(self, key: str, field: str, value: Any) -> int:
        if not self.hsetnx_result:
            return 0
        hash_value = self.hashes.setdefault(key, {})
        if field in hash_value:
            return 0
        hash_value[field] = value
        return 1

    def expire(self, key: str, ttl: int) -> bool:
        return True

    def sadd(self, key: str, value: str) -> int:
        self.sets.setdefault(key, set()).add(value)
        return 1

    def srem(self, key: str, value: str) -> int:
        self.sets.setdefault(key, set()).discard(value)
        return 1

    def close(self) -> None:
        self.closed = True


class FakeQueryManager:
    def __init__(self, queries: list[str]) -> None:
        self.queries = queries
        self.marked: list[str] = []

    async def get_all_queries(self) -> list[str]:
        return self.queries

    async def mark_crawled(self, query: str) -> None:
        self.marked.append(query)


async def test_query_manager_uses_requested_redis_list_key() -> None:
    redis = FakeRedis()
    manager = QueryManager(redis)

    assert await manager.add_query("AI industry", source="agent")
    assert not await manager.add_query("AI industry", source="agent")

    assert redis.lists[QUERIES_LIST_KEY] == ["AI industry"]
    assert next(iter(redis.hashes)).startswith(QUERY_META_PREFIX)
    assert await manager.get_all_queries() == ["AI industry"]


def test_webhub_link_extraction_preserves_duplicates_before_runner_tasks() -> None:
    html = (
        '<a href="https://example.com/article">Article</a>'
        '<a href="https://example.com/article">Article duplicate</a>'
        '<a href="https://google.com/search?q=skip">Search engine</a>'
    )

    assert extract_links_from_html(html, "https://search.example") == [
        "https://example.com/article",
        "https://example.com/article",
    ]


async def test_search_engine_extraction_renders_locally_without_runner(monkeypatch) -> None:
    calls: list[dict[str, Any]] = []

    def fake_render(
        url: str,
        *,
        headless: bool,
        output_fmt: RenderOutputFormat,
        timeout: int,
    ) -> dict[str, Any]:
        calls.append(
            {
                "url": url,
                "headless": headless,
                "output_fmt": output_fmt,
                "timeout": timeout,
            }
        )
        return {
            "url": url,
            "content": '<a href="https://example.com/article">Article</a>',
            "status": 200,
            "message": None,
        }

    class FailRunner:
        def __init__(self, *args: Any, **kwargs: Any) -> None:
            raise AssertionError("search-engine extraction should not use flamepy.runner")

    runner_module = ModuleType("flamepy.runner")
    runner_module.Runner = FailRunner
    monkeypatch.setitem(sys.modules, "flamepy.runner", runner_module)
    monkeypatch.setattr("webhub.crawl._render_with_selenium", fake_render)

    links = await extract_links_from_search_engines(
        ["https://google.com/search?q=industry"],
        headless=False,
    )

    assert calls == [
        {
            "url": "https://google.com/search?q=industry",
            "headless": False,
            "output_fmt": RenderOutputFormat.HTML,
            "timeout": 30,
        }
    ]
    assert links == ["https://example.com/article"]


def test_link_state_machine_executes_new_link_to_completed(monkeypatch) -> None:
    redis_client = SyncFakeRedis()
    machine = LinkStateMachine(
        PendingLinkState(
            redis_client=redis_client,
            url="https://article.example",
            query="query",
            handler=SimpleNamespace(),
        )
    )

    monkeypatch.setattr(
        "webhub.crawler.states.crawling._render_content",
        lambda state: ("rendered article content", None),
    )
    monkeypatch.setattr(
        "webhub.crawler.states.saving._save_content",
        lambda state: ("content-hash", 1),
    )

    result = machine.execute()

    assert isinstance(machine.state, CompletedLinkState)
    assert result == {
        "url": "https://article.example",
        "status": STATUS_COMPLETED,
        "message": None,
        "content_hash": "content-hash",
    }
    link = next(iter(redis_client.hashes.values()))
    assert link["url"] == "https://article.example"
    assert link["query"] == "query"
    assert link["status"] == STATUS_COMPLETED
    assert link["content_hash"] == "content-hash"
    assert link["chunk_count"] == "1"
    assert link["error"] == ""
    assert redis_client.sets.get("webhub:links:status:pending", set()) == set()
    assert redis_client.sets["webhub:links:status:crawling"] == set()
    assert redis_client.sets["webhub:links:status:saving"] == set()
    assert redis_client.sets["webhub:links:status:completed"] == {"https://article.example"}


def test_link_state_completion_contract() -> None:
    redis_client = SyncFakeRedis()
    pending = PendingLinkState(
        redis_client=redis_client,
        url="https://article.example",
        query="query",
    )
    crawling = CrawlingLinkState.from_state(pending)
    saving = SavingLinkState.from_state(crawling, "content")
    completed = CompletedLinkState.from_state(saving, "content-hash")
    failed = FailedLinkState.from_state(crawling, "render failed")

    assert not pending.is_completed()
    assert not crawling.is_completed()
    assert not saving.is_completed()
    assert completed.is_completed()
    assert failed.is_completed()


def test_pending_state_moves_new_link_to_crawling() -> None:
    redis_client = SyncFakeRedis()
    machine = LinkStateMachine(
        PendingLinkState(
            redis_client=redis_client,
            url="https://article.example",
            query="query",
        )
    )

    machine.state = machine.state.execute()

    assert isinstance(machine.state, CrawlingLinkState)
    link = next(iter(redis_client.hashes.values()))
    assert link["status"] == STATUS_CRAWLING
    assert redis_client.sets["webhub:links:status:crawling"] == {"https://article.example"}


def test_pending_state_skips_when_atomic_claim_loses_race() -> None:
    redis_client = SyncFakeRedis()
    redis_client.hsetnx_result = False
    machine = LinkStateMachine(
        PendingLinkState(
            redis_client=redis_client,
            url="https://article.example",
            query="query",
        )
    )

    result = machine.execute()

    assert isinstance(machine.state, CompletedLinkState)
    assert result == {
        "url": "https://article.example",
        "status": STATUS_SKIPPED,
        "message": "URL already crawling",
        "content_hash": None,
    }
    assert redis_client.hashes == {}


def test_pending_state_skips_existing_link_and_finishes() -> None:
    redis_client = SyncFakeRedis(status=STATUS_COMPLETED)
    machine = LinkStateMachine(
        PendingLinkState(
            redis_client=redis_client,
            url="https://article.example",
            query="query",
        )
    )

    result = machine.execute()

    assert isinstance(machine.state, CompletedLinkState)
    assert result == {
        "url": "https://article.example",
        "status": STATUS_SKIPPED,
        "message": "URL already completed",
        "content_hash": None,
    }
    assert redis_client.hashes == {}


def test_crawling_state_marks_render_failure_failed(monkeypatch) -> None:
    redis_client = SyncFakeRedis()
    machine = LinkStateMachine(
        PendingLinkState(
            redis_client=redis_client,
            url="https://article.example",
            query="query",
            handler=SimpleNamespace(),
        )
    )

    monkeypatch.setattr(
        "webhub.crawler.states.crawling._render_content",
        lambda state: (None, "render failed"),
    )

    result = machine.execute()

    assert isinstance(machine.state, FailedLinkState)
    assert result == {
        "url": "https://article.example",
        "status": STATUS_FAILED,
        "message": "render failed",
        "content_hash": None,
    }
    link = next(iter(redis_client.hashes.values()))
    assert link["status"] == STATUS_FAILED
    assert link["error"] == "render failed"
    assert redis_client.sets["webhub:links:status:crawling"] == set()
    assert redis_client.sets["webhub:links:status:failed"] == {"https://article.example"}


def test_saving_state_marks_save_failure_failed(monkeypatch) -> None:
    redis_client = SyncFakeRedis()
    machine = LinkStateMachine(
        PendingLinkState(
            redis_client=redis_client,
            url="https://article.example",
            query="query",
            handler=SimpleNamespace(),
        )
    )

    monkeypatch.setattr(
        "webhub.crawler.states.crawling._render_content",
        lambda state: ("rendered article content", None),
    )

    def fail_save(state: SavingLinkState) -> tuple[str, int]:
        raise RuntimeError("save failed")

    monkeypatch.setattr("webhub.crawler.states.saving._save_content", fail_save)

    result = machine.execute()

    assert isinstance(machine.state, FailedLinkState)
    assert result == {
        "url": "https://article.example",
        "status": STATUS_FAILED,
        "message": "save failed",
        "content_hash": None,
    }
    link = next(iter(redis_client.hashes.values()))
    assert link["status"] == STATUS_FAILED
    assert link["error"] == "save failed"
    assert redis_client.sets["webhub:links:status:saving"] == set()
    assert redis_client.sets["webhub:links:status:failed"] == {"https://article.example"}


def test_pending_state_skips_failed_link_status() -> None:
    redis_client = SyncFakeRedis(status=STATUS_FAILED)
    machine = LinkStateMachine(
        PendingLinkState(
            redis_client=redis_client,
            url="https://article.example",
            query="query",
        )
    )

    result = machine.execute()

    assert isinstance(machine.state, CompletedLinkState)
    assert result == {
        "url": "https://article.example",
        "status": STATUS_SKIPPED,
        "message": "URL already failed",
        "content_hash": None,
    }
    assert redis_client.hashes == {}


def test_pending_state_skips_unknown_status() -> None:
    redis_client = SyncFakeRedis(status="mystery")
    machine = LinkStateMachine(
        PendingLinkState(
            redis_client=redis_client,
            url="https://article.example",
            query="query",
        )
    )

    result = machine.execute()

    assert isinstance(machine.state, CompletedLinkState)
    assert result == {
        "url": "https://article.example",
        "status": STATUS_SKIPPED,
        "message": "URL already mystery",
        "content_hash": None,
    }
    assert redis_client.hashes == {}


async def test_daemon_dispatches_full_candidate_stream_to_runner_tasks(monkeypatch) -> None:
    events: list[tuple[str, Any]] = []

    async def fake_search(query: str, max_results: int) -> list[SearchResult]:
        events.append(("search", query))
        if query == "query one":
            return [
                SearchResult(title="Article A", url="https://a.example", body=""),
                SearchResult(
                    title="Search",
                    url="https://google.com/search?q=industry",
                    body="",
                    is_search_engine=True,
                ),
            ]
        return [SearchResult(title="Article C", url="https://c.example", body="")]

    async def fake_extract(urls: list[str]) -> list[str]:
        events.append(("extract", tuple(urls)))
        return ["https://b.example", "https://a.example"]

    async def fake_crawl_urls(
        candidates: list[CrawlCandidate],
        config: CrawlTaskConfig,
        *,
        timeout: int,
    ) -> list[CrawlTaskOutcome]:
        events.append(("dispatch", [candidate.url for candidate in candidates]))
        assert config.redis_url == "redis://localhost:6379"
        assert config.qdrant_url == "http://localhost:6333"
        assert config.collection_name == "alphaseek_knowledge"
        assert config.embedding_model == "text-embedding-3-small"
        assert config.vector_size == 3
        assert timeout == 30
        return [
            CrawlTaskOutcome(url=candidate.url, status=STATUS_COMPLETED) for candidate in candidates
        ]

    monkeypatch.setattr("webhub.daemon.search_ddgs", fake_search)
    monkeypatch.setattr("webhub.daemon.extract_links_from_search_engines", fake_extract)
    monkeypatch.setattr("webhub.daemon.crawl_urls", fake_crawl_urls)

    alphaseek_config = Config()
    alphaseek_config.api_key = "sk-test"
    alphaseek_config.model_configs = [
        ModelConfig(
            name="Embedding",
            model="text-embedding-3-small",
            endpoint="/v1/embeddings",
            tags=["embedding"],
            vector_size=3,
        )
    ]
    daemon = WebhubDaemon(config=WebhubConfig(), alphaseek_config=alphaseek_config)
    query_manager = FakeQueryManager(["query one", "query two"])

    daemon._query_manager = query_manager

    await daemon._crawl_cycle()

    assert events == [
        ("search", "query one"),
        ("extract", ("https://google.com/search?q=industry",)),
        ("search", "query two"),
        (
            "dispatch",
            [
                "https://a.example",
                "https://b.example",
                "https://a.example",
                "https://c.example",
            ],
        ),
    ]
    assert query_manager.marked == ["query one", "query two"]
    assert daemon.stats.urls_crawled == 4
    assert daemon.stats.embeddings_generated == 4


async def test_crawl_urls_passes_one_payload_per_candidate(monkeypatch) -> None:
    captured: dict[str, Any] = {}

    def fake_run_runner(
        candidates: list[dict[str, Any]],
        config: dict[str, Any],
        *,
        headless: bool,
        timeout: int,
    ) -> list[dict[str, str | None]]:
        captured["candidates"] = candidates
        captured["config"] = config
        captured["headless"] = headless
        captured["timeout"] = timeout
        return [
            {"url": candidate["url"], "status": STATUS_COMPLETED, "message": None}
            for candidate in candidates
        ]

    monkeypatch.setattr("webhub.crawler._crawl_url_payloads", fake_run_runner)

    results = await crawl_urls(
        [
            CrawlCandidate(url="https://a.example", query="query", title="A"),
            CrawlCandidate(url="https://b.example", query="query", title=None),
        ],
        CrawlTaskConfig(
            redis_url="redis://redis.example",
            qdrant_url="http://qdrant.example",
            collection_name="alphaseek_knowledge",
            api_key="sk-test",
            embedding_model="text-embedding-3-small",
            vector_size=3,
        ),
        timeout=42,
        headless=False,
    )

    assert captured["candidates"] == [
        {"url": "https://a.example", "query": "query", "title": "A"},
        {"url": "https://b.example", "query": "query", "title": None},
    ]
    assert captured["config"]["redis_url"] == "redis://redis.example"
    assert captured["headless"] is False
    assert captured["timeout"] == 42
    assert results == [
        CrawlTaskOutcome(url="https://a.example", status=STATUS_COMPLETED),
        CrawlTaskOutcome(url="https://b.example", status=STATUS_COMPLETED),
    ]


def test_crawl_url_payloads_dispatches_one_runner_future_per_candidate(monkeypatch) -> None:
    calls: list[dict[str, Any]] = []

    class FakeFuture:
        def __init__(self, url: str) -> None:
            self.url = url

        def get(self) -> dict[str, str]:
            return {"url": self.url, "status": STATUS_COMPLETED}

    class FakeRunner:
        def __init__(
            self,
            name: str,
            *,
            dependencies: list[str],
            python_version: str,
        ) -> None:
            self.name = name
            self.dependencies = dependencies
            self.python_version = python_version

        def __enter__(self) -> FakeRunner:
            return self

        def __exit__(self, *args: object) -> None:
            return None

        def service(self, fn: Any, *, autoscale: bool) -> Any:
            assert autoscale is True

            def call(
                candidate: dict[str, Any], config: dict[str, Any], **kwargs: Any
            ) -> FakeFuture:
                calls.append(
                    {
                        "candidate": candidate,
                        "config": config,
                        "kwargs": kwargs,
                    }
                )
                return FakeFuture(candidate["url"])

            return call

        def get(self, futures: list[FakeFuture]) -> list[dict[str, str]]:
            calls.append({"future_count": len(futures)})
            return [future.get() for future in futures]

    flamepy_module = ModuleType("flamepy")
    runner_module = ModuleType("flamepy.runner")
    runner_module.Runner = FakeRunner
    monkeypatch.setitem(sys.modules, "flamepy", flamepy_module)
    monkeypatch.setitem(sys.modules, "flamepy.runner", runner_module)

    from webhub.crawler import _crawl_url_payloads

    results = _crawl_url_payloads(
        [
            {"url": "https://a.example", "query": "query", "title": "A"},
            {"url": "https://b.example", "query": "query", "title": None},
        ],
        {"redis_url": "redis://redis.example"},
        headless=False,
        timeout=30,
    )

    service_calls = [call for call in calls if "candidate" in call]
    assert [call["candidate"]["url"] for call in service_calls] == [
        "https://a.example",
        "https://b.example",
    ]
    assert all(call["kwargs"] == {"headless": False, "timeout": 30} for call in service_calls)
    assert calls[-1] == {"future_count": 2}
    assert results == [
        {"url": "https://a.example", "status": STATUS_COMPLETED},
        {"url": "https://b.example", "status": STATUS_COMPLETED},
    ]


def test_split_document_content_preserves_complete_text() -> None:
    content = "first paragraph\n\nsecond paragraph with enough text\nthird"

    chunks = split_document_content(content, max_chars=24)

    assert "".join(chunks) == content
    assert len(chunks) > 1
    assert all(len(chunk) <= 24 for chunk in chunks)


def test_runner_task_checks_status_crawls_embeds_and_upserts(monkeypatch) -> None:
    class FakeEmbeddings:
        def __init__(self) -> None:
            self.calls: list[dict[str, Any]] = []

        def create(self, **kwargs: Any) -> Any:
            self.calls.append(kwargs)
            input_value = kwargs["input"]
            if isinstance(input_value, list):
                return SimpleNamespace(
                    data=[
                        SimpleNamespace(index=index, embedding=[float(index), 0.2, 0.3])
                        for index, _chunk in enumerate(input_value)
                    ]
                )
            return SimpleNamespace(data=[SimpleNamespace(embedding=[0.1, 0.2, 0.3])])

    class FakeOpenAI:
        instances: list[FakeOpenAI] = []

        def __init__(self, **kwargs: Any) -> None:
            self.kwargs = kwargs
            self.embeddings = FakeEmbeddings()
            self.closed = False
            self.instances.append(self)

        def close(self) -> None:
            self.closed = True

    class FakeVectorParams:
        def __init__(self, *, size: int, distance: str) -> None:
            self.size = size
            self.distance = distance

    class FakePointStruct:
        def __init__(self, *, id: str, vector: list[float], payload: dict[str, Any]) -> None:
            self.id = id
            self.vector = vector
            self.payload = payload

    class FakeFieldCondition:
        def __init__(self, *, key: str, match: Any) -> None:
            self.key = key
            self.match = match

    class FakeFilter:
        def __init__(self, *, must: list[Any]) -> None:
            self.must = must

    class FakeMatchValue:
        def __init__(self, *, value: str) -> None:
            self.value = value

    class FakeQdrantClient:
        instances: list[FakeQdrantClient] = []

        def __init__(self, *, url: str) -> None:
            self.url = url
            self.collection_names: set[str] = set()
            self.created_collections: list[dict[str, Any]] = []
            self.deletes: list[dict[str, Any]] = []
            self.upserts: list[dict[str, Any]] = []
            self.closed = False
            self.instances.append(self)

        def get_collections(self) -> Any:
            return SimpleNamespace(
                collections=[SimpleNamespace(name=name) for name in self.collection_names]
            )

        def create_collection(self, **kwargs: Any) -> None:
            self.created_collections.append(kwargs)
            self.collection_names.add(kwargs["collection_name"])

        def delete(self, **kwargs: Any) -> None:
            self.deletes.append(kwargs)

        def upsert(self, **kwargs: Any) -> None:
            self.upserts.append(kwargs)

        def close(self) -> None:
            self.closed = True

    redis_client = SyncFakeRedis()
    redis_module = ModuleType("redis")
    redis_module.Redis = SimpleNamespace(from_url=lambda url: redis_client)
    openai_module = ModuleType("openai")
    openai_module.OpenAI = FakeOpenAI
    qdrant_module = ModuleType("qdrant_client")
    qdrant_module.QdrantClient = FakeQdrantClient
    qdrant_models_module = ModuleType("qdrant_client.models")
    qdrant_models_module.Distance = SimpleNamespace(COSINE="cosine")
    qdrant_models_module.FieldCondition = FakeFieldCondition
    qdrant_models_module.Filter = FakeFilter
    qdrant_models_module.MatchValue = FakeMatchValue
    qdrant_models_module.VectorParams = FakeVectorParams
    qdrant_models_module.PointStruct = FakePointStruct
    monkeypatch.setitem(sys.modules, "redis", redis_module)
    monkeypatch.setitem(sys.modules, "openai", openai_module)
    monkeypatch.setitem(sys.modules, "qdrant_client", qdrant_module)
    monkeypatch.setitem(sys.modules, "qdrant_client.models", qdrant_models_module)

    first_chunk = "a" * MAX_EMBEDDING_CHARS
    second_chunk = "tail content"
    rendered_content = first_chunk + second_chunk

    def fake_render(state: CrawlingLinkState) -> tuple[str | None, str | None]:
        assert state.handler.headless is True
        assert state.handler.timeout == 30
        return rendered_content, None

    monkeypatch.setattr("webhub.crawler.states.crawling._render_content", fake_render)

    result = CrawlURLTask.run(
        {"url": "https://article.example", "query": "query", "title": "Article"},
        {
            "redis_url": "redis://redis.example",
            "qdrant_url": "http://qdrant.example",
            "collection_name": "alphaseek_knowledge",
            "api_key": "sk-test",
            "embedding_model": "text-embedding-3-small",
            "vector_size": 3,
            "base_url": "https://api.example/v1",
        },
        headless=True,
        timeout=30,
    )

    assert result["status"] == STATUS_COMPLETED
    link = next(iter(redis_client.hashes.values()))
    assert link["status"] == STATUS_COMPLETED
    assert link["query"] == "query"
    assert link["content_hash"] == result["content_hash"]
    assert link["chunk_count"] == "2"
    assert FakeOpenAI.instances[0].kwargs == {
        "api_key": "sk-test",
        "base_url": "https://api.example/v1",
    }
    assert FakeOpenAI.instances[0].embeddings.calls == [
        {"input": [first_chunk, second_chunk], "model": "text-embedding-3-small"}
    ]
    assert FakeOpenAI.instances[0].closed
    assert FakeQdrantClient.instances[0].url == "http://qdrant.example"
    assert FakeQdrantClient.instances[0].created_collections[0]["collection_name"] == (
        "alphaseek_knowledge"
    )
    delete = FakeQdrantClient.instances[0].deletes[0]
    assert delete["collection_name"] == "alphaseek_knowledge"
    url_filter = delete["points_selector"].must[0]
    assert url_filter.key == "url"
    assert url_filter.match.value == "https://article.example"
    upsert = FakeQdrantClient.instances[0].upserts[0]
    assert upsert["collection_name"] == "alphaseek_knowledge"
    points = upsert["points"]
    assert len(points) == 2
    assert [point.vector for point in points] == [[0.0, 0.2, 0.3], [1.0, 0.2, 0.3]]
    assert points[0].id != points[1].id
    assert "".join(point.payload["content"] for point in points) == rendered_content
    for index, point in enumerate(points):
        assert point.payload["url"] == "https://article.example"
        assert point.payload["title"] == "Article"
        assert point.payload["content_hash"] == build_content_hash(rendered_content)
        assert point.payload["chunk_hash"] == build_content_hash(point.payload["content"])
        assert point.payload["chunk_index"] == index
        assert point.payload["chunk_count"] == 2
    assert FakeQdrantClient.instances[0].closed
    assert redis_client.closed


def test_runner_task_skips_already_crawling_url(monkeypatch) -> None:
    redis_client = SyncFakeRedis(status=STATUS_CRAWLING)
    redis_module = ModuleType("redis")
    redis_module.Redis = SimpleNamespace(from_url=lambda url: redis_client)
    monkeypatch.setitem(sys.modules, "redis", redis_module)

    def fail_render(state: CrawlingLinkState) -> tuple[str | None, str | None]:
        raise AssertionError("already crawling URL should not be rendered")

    monkeypatch.setattr("webhub.crawler.states.crawling._render_content", fail_render)

    result = CrawlURLTask.run(
        {"url": "https://article.example", "query": "query", "title": "Article"},
        {"redis_url": "redis://redis.example"},
        headless=True,
        timeout=30,
    )

    assert result == {
        "url": "https://article.example",
        "status": STATUS_SKIPPED,
        "message": "URL already crawling",
        "content_hash": None,
    }


async def test_vector_store_uses_query_points_api() -> None:
    class FakeQdrantClient:
        def __init__(self) -> None:
            self.query_points_calls: list[dict[str, Any]] = []

        async def query_points(self, **kwargs: Any) -> Any:
            self.query_points_calls.append(kwargs)
            return SimpleNamespace(
                points=[
                    SimpleNamespace(
                        id="point-id",
                        score=0.82,
                        payload={
                            "url": "https://cached.example",
                            "content": "cached content",
                            "title": "Cached",
                            "query": "AI",
                            "crawl_time": "2026-06-14T00:00:00Z",
                        },
                    )
                ]
            )

    client = FakeQdrantClient()
    store = VectorStore(
        qdrant_url="http://qdrant.example",
        collection_name="alphaseek_knowledge",
        vector_size=3,
    )
    store._client = client

    results = await store.search([0.1, 0.2, 0.3], limit=1, score_threshold=0.7)

    assert client.query_points_calls == [
        {
            "collection_name": "alphaseek_knowledge",
            "query": [0.1, 0.2, 0.3],
            "limit": 1,
            "score_threshold": 0.7,
        }
    ]
    assert results == [
        {
            "id": "point-id",
            "score": 0.82,
            "url": "https://cached.example",
            "content": "cached content",
            "title": "Cached",
            "query": "AI",
            "crawl_time": "2026-06-14T00:00:00Z",
        }
    ]


async def test_embedding_service_reuses_and_closes_client(monkeypatch) -> None:
    class FakeEmbeddings:
        async def create(self, **kwargs: Any) -> Any:
            return SimpleNamespace(data=[SimpleNamespace(embedding=[0.1, 0.2, 0.3])])

    class FakeAsyncOpenAI:
        instances: list[FakeAsyncOpenAI] = []

        def __init__(self, **kwargs: Any) -> None:
            self.kwargs = kwargs
            self.embeddings = FakeEmbeddings()
            self.closed = False
            self.instances.append(self)

        async def close(self) -> None:
            self.closed = True

    monkeypatch.setattr("openai.AsyncOpenAI", FakeAsyncOpenAI)

    service = EmbeddingService(
        api_key="sk-test",
        model_config=ModelConfig(
            name="Embedding",
            model="text-embedding-3-small",
            endpoint="/v1/embeddings",
            tags=["embedding"],
            vector_size=3,
        ),
    )

    assert await service.embed("first") == [0.1, 0.2, 0.3]
    assert await service.embed("second") == [0.1, 0.2, 0.3]
    assert len(FakeAsyncOpenAI.instances) == 1

    await service.close()

    assert FakeAsyncOpenAI.instances[0].closed
    assert service._client is None
