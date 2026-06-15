from __future__ import annotations

import hashlib
from datetime import UTC, datetime
from typing import Any

from webhub.crawler import (
    DEFAULT_LINK_TTL,
    LINKS_BY_STATUS_PREFIX,
    LINKS_HASH_PREFIX,
    STATUS_FAILED,
    STATUS_SAVING,
    LinkState,
)
from webhub.crawler.utils import RenderOutputFormat, _render_with_playwright


def _decode_redis_value(value: Any) -> str:
    return value.decode() if isinstance(value, bytes) else str(value)


def _link_key(url: str) -> str:
    url_hash = hashlib.sha256(url.encode()).hexdigest()[:16]
    return f"{LINKS_HASH_PREFIX}{url_hash}"


def _set_link_status(
    redis_client: Any,
    url: str,
    status: str,
    *,
    error: str | None = None,
) -> None:
    link_key = _link_key(url)
    current_status = redis_client.hget(link_key, "status")
    if current_status:
        redis_client.srem(
            f"{LINKS_BY_STATUS_PREFIX}{_decode_redis_value(current_status)}",
            url,
        )

    updates = {
        "status": status,
        "crawl_time": datetime.now(UTC).isoformat(),
    }
    if error is not None:
        updates["error"] = error

    redis_client.hset(link_key, mapping=updates)
    redis_client.expire(link_key, DEFAULT_LINK_TTL)
    redis_client.sadd(f"{LINKS_BY_STATUS_PREFIX}{status}", url)


def _render_content(state: CrawlingLinkState) -> tuple[str | None, str | None]:
    if state.handler is None:
        return None, "Link state has no crawl handler"

    rendered = _render_with_playwright(
        state.url,
        headless=state.handler.headless,
        output_fmt=RenderOutputFormat.MARKDOWN,
        timeout=state.handler.timeout,
    )
    content = rendered.get("content") if isinstance(rendered.get("content"), str) else None
    if rendered.get("status") != 200 or not content:
        return None, str(rendered.get("message") or "Empty content")
    return content, None


class CrawlingLinkState(LinkState):
    @classmethod
    def from_state(cls, state: LinkState) -> CrawlingLinkState:
        return cls(
            redis_client=state.redis_client,
            url=state.url,
            query=state.query,
            handler=state.handler,
        )

    def execute(self) -> LinkState:
        from webhub.crawler.states.failed import FailedLinkState
        from webhub.crawler.states.saving import SavingLinkState

        try:
            content, error = _render_content(self)
        except Exception as e:
            content, error = None, str(e)

        if not content:
            message = error or "Empty content"
            _set_link_status(self.redis_client, self.url, STATUS_FAILED, error=message)
            return FailedLinkState.from_state(self, message)

        _set_link_status(self.redis_client, self.url, STATUS_SAVING)
        return SavingLinkState.from_state(self, content)


def build_crawling_state(state: LinkState) -> CrawlingLinkState:
    return CrawlingLinkState.from_state(state)
