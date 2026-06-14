"""Query manager for webhub - handles query persistence in Redis."""

from __future__ import annotations

import hashlib
import logging
from datetime import UTC, datetime
from typing import Any

logger = logging.getLogger(__name__)

QUERIES_LIST_KEY = "alphaseek:queries"
QUERY_META_PREFIX = "alphaseek:query:"


class QueryManager:
    """Manages query persistence in Redis.

    Queries are stored in Redis as the authoritative source. Config file queries
    are treated as seed queries that are loaded on first startup only.

    Redis structure:
    - alphaseek:queries (LIST): Query strings in crawl order
    - alphaseek:query:<query_hash> (HASH): Query metadata
        - query: Original query string
        - source: "config" | "agent"
        - created_at: ISO timestamp
        - last_crawled: ISO timestamp or None
        - crawl_count: Number of times crawled
    """

    def __init__(self, redis_client: Any):
        self._redis = redis_client

    def _query_hash(self, query: str) -> str:
        return hashlib.sha256(query.encode()).hexdigest()[:16]

    def _decode(self, value: Any) -> str:
        return value.decode() if isinstance(value, bytes) else value

    async def _query_exists(self, query: str, meta_key: str) -> bool:
        if await self._redis.exists(meta_key):
            return True

        existing_queries = set(await self.get_all_queries())
        return query in existing_queries

    async def seed_queries(self, queries: list[str]) -> int:
        added = 0
        for query in queries:
            query = query.strip()
            if not query:
                continue

            query_hash = self._query_hash(query)
            meta_key = f"{QUERY_META_PREFIX}{query_hash}"

            if await self._query_exists(query, meta_key):
                logger.debug(f"Query already exists: {query[:50]}...")
                continue

            await self._redis.rpush(QUERIES_LIST_KEY, query)
            await self._redis.hset(
                meta_key,
                mapping={
                    "query": query,
                    "source": "config",
                    "created_at": datetime.now(UTC).isoformat(),
                    "last_crawled": "",
                    "crawl_count": "0",
                },
            )

            logger.info(f"Seeded query from config: {query[:50]}...")
            added += 1

        return added

    async def add_query(self, query: str, source: str = "agent") -> bool:
        query = query.strip()
        if not query:
            return False

        query_hash = self._query_hash(query)
        meta_key = f"{QUERY_META_PREFIX}{query_hash}"

        if await self._query_exists(query, meta_key):
            return False

        await self._redis.rpush(QUERIES_LIST_KEY, query)
        await self._redis.hset(
            meta_key,
            mapping={
                "query": query,
                "source": source,
                "created_at": datetime.now(UTC).isoformat(),
                "last_crawled": "",
                "crawl_count": "0",
            },
        )

        logger.info(f"Added query from {source}: {query[:50]}...")
        return True

    async def get_all_queries(self) -> list[str]:
        raw_queries = await self._redis.lrange(QUERIES_LIST_KEY, 0, -1)
        queries = [self._decode(q) for q in raw_queries]

        seen: set[str] = set()
        return [query for query in queries if query and not (query in seen or seen.add(query))]

    async def get_query_metadata(self, query: str) -> dict[str, Any] | None:
        query_hash = self._query_hash(query)
        meta_key = f"{QUERY_META_PREFIX}{query_hash}"

        data = await self._redis.hgetall(meta_key)
        if not data:
            return None

        return {self._decode(k): self._decode(v) for k, v in data.items()}

    async def mark_crawled(self, query: str) -> None:
        query_hash = self._query_hash(query)
        meta_key = f"{QUERY_META_PREFIX}{query_hash}"

        await self._redis.hset(meta_key, "last_crawled", datetime.now(UTC).isoformat())
        await self._redis.hincrby(meta_key, "crawl_count", 1)

    async def remove_query(self, query: str) -> bool:
        query_hash = self._query_hash(query)
        meta_key = f"{QUERY_META_PREFIX}{query_hash}"

        removed = await self._redis.lrem(QUERIES_LIST_KEY, 0, query)
        await self._redis.delete(meta_key)

        return bool(removed)

    async def replace_queries(self, mapping: dict[str, str]) -> int:
        """Replace original queries with simplified versions.

        Args:
            mapping: Dict of original_query -> simplified_query

        Returns:
            Number of queries replaced
        """
        replaced = 0
        for original, simplified in mapping.items():
            if original == simplified:
                continue

            original_hash = self._query_hash(original)
            original_meta_key = f"{QUERY_META_PREFIX}{original_hash}"

            original_meta = await self._redis.hgetall(original_meta_key)
            if not original_meta:
                continue

            simplified_hash = self._query_hash(simplified)
            simplified_meta_key = f"{QUERY_META_PREFIX}{simplified_hash}"

            if await self._redis.exists(simplified_meta_key):
                await self._redis.lrem(QUERIES_LIST_KEY, 0, original)
                await self._redis.delete(original_meta_key)
                logger.debug(f"Removed duplicate: {original[:50]}... -> {simplified[:50]}...")
                replaced += 1
                continue

            await self._redis.lrem(QUERIES_LIST_KEY, 0, original)
            await self._redis.rpush(QUERIES_LIST_KEY, simplified)

            decoded_meta = {self._decode(k): self._decode(v) for k, v in original_meta.items()}
            decoded_meta["query"] = simplified
            decoded_meta["original_query"] = original

            await self._redis.delete(original_meta_key)
            await self._redis.hset(simplified_meta_key, mapping=decoded_meta)

            logger.debug(f"Simplified: {original[:40]}... -> {simplified[:40]}...")
            replaced += 1

        return replaced

    async def get_stats(self) -> dict[str, int]:
        queries = await self.get_all_queries()
        config_count = 0
        agent_count = 0

        for query in queries:
            meta = await self.get_query_metadata(query)
            if meta:
                if meta.get("source") == "config":
                    config_count += 1
                else:
                    agent_count += 1

        return {
            "total_queries": len(queries),
            "config_queries": config_count,
            "agent_queries": agent_count,
        }
