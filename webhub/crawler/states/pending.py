from __future__ import annotations

import hashlib
from datetime import UTC, datetime
from typing import Any

from webhub.crawler import (
    DEFAULT_LINK_TTL,
    LINKS_BY_STATUS_PREFIX,
    LINKS_HASH_PREFIX,
    STATUS_CRAWLING,
    LinkState,
)


def _decode_redis_value(value: Any) -> str:
    return value.decode() if isinstance(value, bytes) else str(value)


def _link_key(url: str) -> str:
    url_hash = hashlib.sha256(url.encode()).hexdigest()[:16]
    return f"{LINKS_HASH_PREFIX}{url_hash}"


def _get_link_status(redis_client: Any, url: str) -> str | None:
    status = redis_client.hget(_link_key(url), "status")
    if not status:
        return None
    return _decode_redis_value(status)


def _claim_link(redis_client: Any, url: str, query: str) -> bool:
    link_key = _link_key(url)
    if not redis_client.hsetnx(link_key, "status", STATUS_CRAWLING):
        return False

    redis_client.hset(
        link_key,
        mapping={
            "url": url,
            "status": STATUS_CRAWLING,
            "crawl_time": "",
            "content_hash": "",
            "chunk_count": "0",
            "error": "",
            "query": query,
            "created_at": datetime.now(UTC).isoformat(),
        },
    )
    redis_client.expire(link_key, DEFAULT_LINK_TTL)
    redis_client.sadd(f"{LINKS_BY_STATUS_PREFIX}{STATUS_CRAWLING}", url)
    return True


class PendingLinkState(LinkState):
    def execute(self) -> LinkState:
        from webhub.crawler.states.crawling import CrawlingLinkState
        from webhub.crawler.states.skipped import SkippedLinkState

        status = _get_link_status(self.redis_client, self.url)
        if status is not None:
            return SkippedLinkState.from_state(self, status)

        if not _claim_link(self.redis_client, self.url, self.query):
            status = _get_link_status(self.redis_client, self.url) or STATUS_CRAWLING
            return SkippedLinkState.from_state(self, status)

        return CrawlingLinkState.from_state(self)


def build_pending_state(
    redis_client: Any,
    *,
    url: str,
    query: str,
    handler: Any | None = None,
) -> PendingLinkState:
    return PendingLinkState(
        redis_client=redis_client,
        url=url,
        query=query,
        handler=handler,
    )
