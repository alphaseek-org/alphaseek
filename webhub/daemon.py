"""Webhub daemon for scheduled web crawling and knowledge base management."""

from __future__ import annotations

import asyncio
import logging
import signal
from datetime import UTC, datetime
from typing import TYPE_CHECKING, Any

from webhub.crawl import (
    STATUS_COMPLETED,
    STATUS_FAILED,
    CrawlTaskConfig,
    crawl_urls,
    extract_links_from_search_engines,
)
from webhub.models import CrawlCandidate, WebhubConfig, WebhubStats
from webhub.query import QueryManager
from webhub.rag import DEFAULT_VECTOR_SIZE
from webhub.search import search_ddgs

if TYPE_CHECKING:
    from alphaseek.config import Config

logger = logging.getLogger(__name__)


class WebhubDaemon:
    def __init__(self, config: WebhubConfig, alphaseek_config: Config):
        self.config = config
        self.alphaseek_config = alphaseek_config
        self.stats = WebhubStats()
        self._running = False
        self._redis_client: Any = None
        self._query_manager: QueryManager | None = None
        self._query_simplifier: Any = None

    async def _init_redis(self) -> Any:
        if self._redis_client is None:
            try:
                import redis.asyncio as redis

                self._redis_client = redis.from_url(self.config.redis_url)
                await self._redis_client.ping()
                logger.info(f"Connected to Redis at {self.config.redis_url}")
            except ImportError as e:
                raise ImportError(
                    "redis is required for webhub daemon. Install with: pip install redis"
                ) from e
            except Exception as e:
                raise RuntimeError(f"Failed to connect to Redis: {e}") from e
        return self._redis_client

    async def _get_query_manager(self) -> QueryManager:
        if self._query_manager is None:
            self._query_manager = QueryManager(await self._init_redis())
        return self._query_manager

    def _get_query_simplifier(self) -> Any:
        if self._query_simplifier is None:
            from webhub.simplify import QuerySimplifier

            api_key = self.alphaseek_config.api_key
            if not api_key:
                return None

            default_models = self.alphaseek_config.get_models_by_tags(["default"])
            if not default_models:
                return None

            self._query_simplifier = QuerySimplifier(
                api_key=api_key,
                model_config=default_models[0],
                base_url=self.alphaseek_config.base_url,
            )
        return self._query_simplifier

    async def _simplify_queries(self, queries: list[str]) -> list[str]:
        simplifier = self._get_query_simplifier()
        if simplifier is None:
            logger.debug("Query simplifier not available, skipping simplification")
            return queries

        if len(queries) <= 2:
            return queries

        try:
            simplified, mapping = await simplifier.simplify_queries(queries)
            if len(simplified) < len(queries):
                query_manager = await self._get_query_manager()
                replaced = await query_manager.replace_queries(mapping)
                logger.info(
                    f"Simplified {len(queries)} queries to {len(simplified)} unique queries "
                    f"({replaced} updated in Redis)"
                )
            return simplified
        except Exception as e:
            logger.warning(f"Query simplification failed: {e}")
            return queries

    def _build_crawl_task_config(self) -> CrawlTaskConfig:
        api_key = self.alphaseek_config.api_key
        if not api_key:
            raise RuntimeError("API key required for webhub embeddings")

        embedding_models = self.alphaseek_config.get_models_by_tags(["embedding"])
        if not embedding_models:
            raise RuntimeError(
                "No embedding model configured. Add a model with tag 'embedding' to config."
            )

        model_config = embedding_models[0]
        return CrawlTaskConfig(
            redis_url=self.config.redis_url,
            qdrant_url=self.config.qdrant_url,
            collection_name=self.config.collection_name,
            api_key=api_key,
            embedding_model=model_config.model,
            vector_size=model_config.vector_size or DEFAULT_VECTOR_SIZE,
            base_url=self.alphaseek_config.base_url,
        )

    async def _ensure_qdrant_collection(self) -> None:
        """Ensure Qdrant collection exists before crawling."""
        try:
            from webhub.vector import VectorStore

            embedding_models = self.alphaseek_config.get_models_by_tags(["embedding"])
            if not embedding_models:
                logger.warning(
                    "No embedding model configured (tag 'embedding'), "
                    "skipping Qdrant collection creation"
                )
                return

            vector_size = embedding_models[0].vector_size or DEFAULT_VECTOR_SIZE
            logger.info(
                f"Ensuring Qdrant collection exists: {self.config.collection_name} "
                f"(vector_size={vector_size})"
            )

            vector_store = VectorStore(
                qdrant_url=self.config.qdrant_url,
                collection_name=self.config.collection_name,
                vector_size=vector_size,
            )
            try:
                await vector_store.ensure_collection()
                stats = await vector_store.get_stats()
                logger.info(
                    f"Qdrant collection ready: {self.config.collection_name} "
                    f"(points={stats.get('points_count', 0)}, status={stats.get('status', 'unknown')})"
                )
            finally:
                await vector_store.close()
        except Exception as e:
            logger.error(f"Failed to ensure Qdrant collection: {e}", exc_info=True)
            raise RuntimeError(f"Qdrant collection initialization failed: {e}") from e

    async def start(self) -> None:
        await self._init_redis()
        await self._ensure_qdrant_collection()

        query_manager = await self._get_query_manager()

        if self.config.seed_queries:
            seeded = await query_manager.seed_queries(self.config.seed_queries)
            if seeded > 0:
                logger.info(f"Seeded {seeded} queries from config")

        self._running = True
        logger.info("Webhub daemon started")

    async def stop(self) -> None:
        self._running = False

        if self._query_simplifier:
            await self._query_simplifier.close()
            self._query_simplifier = None

        if self._redis_client:
            await self._redis_client.aclose()
            self._redis_client = None

        logger.info("Webhub daemon stopped")

    async def run_once(self) -> None:
        logger.info("Starting crawl cycle")
        try:
            await self._crawl_cycle()
            self.stats.last_crawl_time = datetime.now(UTC)
        except Exception as e:
            logger.error(f"Crawl cycle failed: {e}", exc_info=True)
            self.stats.errors += 1
            raise

    async def run_forever(self) -> None:
        loop = asyncio.get_running_loop()

        def handle_signal(signum: int) -> None:
            logger.info(f"Received signal {signum}, stopping...")
            self._running = False

        for sig in (signal.SIGINT, signal.SIGTERM):
            loop.add_signal_handler(sig, handle_signal, sig)

        while self._running:
            try:
                await self.run_once()
            except Exception as e:
                logger.error(f"Crawl cycle error: {e}")

            if self._running:
                logger.info(f"Sleeping for {self.config.crawl_interval_seconds} seconds...")
                for _ in range(self.config.crawl_interval_seconds):
                    if not self._running:
                        break
                    await asyncio.sleep(1)

    async def _crawl_cycle(self) -> None:
        query_manager = await self._get_query_manager()

        queries = await query_manager.get_all_queries()
        if self.config.max_queries > 0:
            queries = queries[: self.config.max_queries]
            logger.info(f"Limited to {len(queries)} queries (max_queries={self.config.max_queries})")
        else:
            logger.info(f"Processing {len(queries)} queries")

        queries = await self._simplify_queries(queries)

        candidates, processed_queries = await self._collect_crawl_candidates(queries)

        if not candidates:
            logger.info("No links found for this crawl cycle")
            for query in processed_queries:
                await query_manager.mark_crawled(query)
            return

        logger.info(f"Dispatching {len(candidates)} crawl candidates to runner tasks")
        task_results = await crawl_urls(
            candidates,
            self._build_crawl_task_config(),
            timeout=30,
        )

        completed = [r for r in task_results if r.status == STATUS_COMPLETED]
        failed = [r for r in task_results if r.status == STATUS_FAILED]
        other = [r for r in task_results if r.status not in (STATUS_COMPLETED, STATUS_FAILED)]

        self.stats.urls_crawled += len(completed)
        self.stats.urls_failed += len(failed)
        self.stats.embeddings_generated += len(completed)

        other_breakdown = ""
        if other:
            status_counts: dict[str, int] = {}
            for r in other:
                status_counts[r.status] = status_counts.get(r.status, 0) + 1
            other_breakdown = " (" + ", ".join(f"{s}: {c}" for s, c in sorted(status_counts.items())) + ")"

        logger.info(
            f"Crawl results: {len(completed)} completed, {len(failed)} failed, "
            f"{len(other)} other{other_breakdown}"
        )

        if failed:
            for result in failed[:10]:
                logger.warning(
                    f"Crawl failed: {result.url[:80]}... - {result.message or 'no error message'}"
                )
            if len(failed) > 10:
                logger.warning(f"... and {len(failed) - 10} more failures (not shown)")

        if other:
            for result in other[:5]:
                logger.info(
                    f"Crawl {result.status}: {result.url[:80]}... - {result.message or 'no message'}"
                )
            if len(other) > 5:
                logger.info(f"... and {len(other) - 5} more '{other[0].status}' results (not shown)")

        for query in processed_queries:
            await query_manager.mark_crawled(query)

    async def _collect_crawl_candidates(
        self,
        queries: list[str],
    ) -> tuple[list[CrawlCandidate], list[str]]:
        candidates: list[CrawlCandidate] = []
        processed_queries: list[str] = []

        for query in queries:
            try:
                logger.info(f"Searching query: {query[:80]}...")
                search_results = await search_ddgs(
                    query, max_results=self.config.max_results_per_query
                )
                self.stats.queries_processed += 1
                processed_queries.append(query)

                if not search_results:
                    logger.warning(f"No search results for query: {query[:50]}...")
                    continue

                for result in search_results:
                    if result.is_search_engine:
                        continue
                    candidates.append(
                        CrawlCandidate(url=result.url, query=query, title=result.title or None)
                    )

                search_engine_urls = [
                    result.url for result in search_results if result.is_search_engine
                ]
                if search_engine_urls:
                    extracted_links = await extract_links_from_search_engines(search_engine_urls)
                    candidates.extend(
                        CrawlCandidate(url=url, query=query) for url in extracted_links
                    )
            except Exception as e:
                logger.error(f"Failed to search query '{query[:50]}...': {e}")
                self.stats.errors += 1

        return candidates, processed_queries

    async def add_query(self, query: str) -> bool:
        query_manager = await self._get_query_manager()
        return await query_manager.add_query(query, source="agent")

    def get_statistics(self) -> WebhubStats:
        return self.stats
