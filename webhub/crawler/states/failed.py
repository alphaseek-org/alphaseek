from __future__ import annotations

import hashlib
from datetime import UTC, datetime
from typing import Any

from webhub.crawler import (
    DEFAULT_LINK_TTL,
    LINKS_BY_STATUS_PREFIX,
    LINKS_HASH_PREFIX,
    STATUS_FAILED,
    LinkState,
)


def _decode_redis_value(value: Any) -> str:
    return value.decode() if isinstance(value, bytes) else str(value)


def _link_key(url: str) -> str:
    url_hash = hashlib.sha256(url.encode()).hexdigest()[:16]
    return f"{LINKS_HASH_PREFIX}{url_hash}"


def _set_failed_status(redis_client: Any, url: str, error: str) -> None:
    link_key = _link_key(url)
    current_status = redis_client.hget(link_key, "status")
    if current_status:
        redis_client.srem(
            f"{LINKS_BY_STATUS_PREFIX}{_decode_redis_value(current_status)}",
            url,
        )

    redis_client.hset(
        link_key,
        mapping={
            "status": STATUS_FAILED,
            "crawl_time": datetime.now(UTC).isoformat(),
            "error": error,
        },
    )
    redis_client.expire(link_key, DEFAULT_LINK_TTL)
    redis_client.sadd(f"{LINKS_BY_STATUS_PREFIX}{STATUS_FAILED}", url)


def _build_failed_result(url: str, error: str) -> dict[str, str | None]:
    return {
        "url": url,
        "status": STATUS_FAILED,
        "message": error,
        "content_hash": None,
    }


class FailedLinkState(LinkState):
    @classmethod
    def from_state(
        cls,
        state: LinkState,
        error: str,
        *,
        persist: bool = False,
    ) -> FailedLinkState:
        if persist:
            _set_failed_status(state.redis_client, state.url, error)
        return cls(
            redis_client=state.redis_client,
            url=state.url,
            query=state.query,
            handler=state.handler,
            content=state.content,
            result=_build_failed_result(state.url, error),
        )

    def execute(self) -> LinkState:
        return self

    def is_completed(self) -> bool:
        return True


def build_failed_state(
    state: LinkState,
    error: str,
    *,
    persist: bool = False,
) -> FailedLinkState:
    return FailedLinkState.from_state(state, error, persist=persist)
