from __future__ import annotations

import asyncio
import logging
from dataclasses import asdict, dataclass
from typing import Any

from webhub.crawler.runner import FlameRunnerDispatcher
from webhub.crawler.task import crawl_and_save
from webhub.crawler.utils import (
    MAX_LINKS_PER_SEARCH_ENGINE_PAGE,
    MAX_SEARCH_ENGINE_PAGES,
    RenderOutputFormat,
    _render_with_playwright,
    extract_links_from_html,
)
from webhub.models import CrawlCandidate

logger = logging.getLogger(__name__)

LINKS_HASH_PREFIX = "webhub:link:"
LINKS_BY_STATUS_PREFIX = "webhub:links:status:"
DEFAULT_LINK_TTL = 86400
STATUS_PENDING = "pending"
STATUS_SKIPPED = "skipped"
STATUS_CRAWLING = "crawling"
STATUS_SAVING = "saving"
STATUS_COMPLETED = "completed"
STATUS_FAILED = "failed"


@dataclass(frozen=True)
class CrawlTaskConfig:
    redis_url: str
    qdrant_url: str
    collection_name: str
    api_key: str
    embedding_model: str
    vector_size: int
    base_url: str | None = None


@dataclass(frozen=True)
class CrawlTaskOutcome:
    url: str
    status: str
    message: str | None = None
    content_hash: str | None = None


class LinkState:
    def __init__(
        self,
        *,
        redis_client: Any,
        url: str,
        query: str,
        handler: Any | None = None,
        content: str | None = None,
        result: dict[str, str | None] | None = None,
    ):
        self.redis_client = redis_client
        self.url = url
        self.query = query
        self.handler = handler
        self.content = content
        self.result = result

    def execute(self) -> LinkState:
        raise NotImplementedError

    def is_completed(self) -> bool:
        return False


class LinkStateMachine:
    def __init__(self, state: LinkState):
        self.state = state

    def execute(self) -> dict[str, str | None]:
        while not self.state.is_completed():
            self.state = self.state.execute()

        if self.state.result is None:
            self.state = FailedLinkState.from_state(
                self.state,
                "Terminal link state did not provide a result",
            )

        return self.state.result


from webhub.crawler.states.completed import (  # noqa: E402
    CompletedLinkState,
    build_completed_state,
)
from webhub.crawler.states.crawling import (  # noqa: E402
    CrawlingLinkState,
    build_crawling_state,
)
from webhub.crawler.states.failed import FailedLinkState, build_failed_state  # noqa: E402
from webhub.crawler.states.pending import PendingLinkState, build_pending_state  # noqa: E402
from webhub.crawler.states.saving import SavingLinkState, build_saving_state  # noqa: E402
from webhub.crawler.states.skipped import SkippedLinkState, build_skipped_state  # noqa: E402

__all__ = [
    "STATUS_COMPLETED",
    "STATUS_CRAWLING",
    "STATUS_FAILED",
    "STATUS_PENDING",
    "STATUS_SAVING",
    "STATUS_SKIPPED",
    "CompletedLinkState",
    "CrawlTaskConfig",
    "CrawlTaskOutcome",
    "CrawlURLTask",
    "CrawlingLinkState",
    "FailedLinkState",
    "FlameRunnerDispatcher",
    "LinkState",
    "LinkStateMachine",
    "PendingLinkState",
    "RenderOutputFormat",
    "SavingLinkState",
    "SkippedLinkState",
    "build_completed_state",
    "build_crawling_state",
    "build_failed_state",
    "build_pending_state",
    "build_saving_state",
    "build_skipped_state",
    "crawl_and_save",
    "extract_links_from_html",
    "extract_links_from_search_engines",
    "crawl_urls",
]


@dataclass
class CrawlURLTask:
    candidate: dict[str, Any]
    config: dict[str, Any]
    headless: bool
    timeout: int

    @classmethod
    def run(
        cls,
        candidate: dict[str, Any],
        config: dict[str, Any],
        *,
        headless: bool,
        timeout: int,
    ) -> dict[str, str | None]:
        return cls(
            candidate=candidate,
            config=config,
            headless=headless,
            timeout=timeout,
        ).execute()

    @property
    def url(self) -> str:
        return str(self.candidate["url"])

    @property
    def query(self) -> str:
        return str(self.candidate.get("query") or "")

    @property
    def title(self) -> str | None:
        title = self.candidate.get("title")
        return title if isinstance(title, str) else None

    def execute(self) -> dict[str, str | None]:
        import redis

        redis_client = None
        try:
            redis_client = redis.Redis.from_url(self.config["redis_url"])
            state_machine = LinkStateMachine(
                PendingLinkState(
                    redis_client=redis_client,
                    url=self.url,
                    query=self.query,
                    handler=self,
                )
            )
            return state_machine.execute()
        except Exception as e:
            return self.failed(str(e))
        finally:
            if redis_client is not None:
                close = getattr(redis_client, "close", None)
                if close:
                    close()

    def failed(self, message: str) -> dict[str, str | None]:
        return {
            "url": self.url,
            "status": STATUS_FAILED,
            "message": message,
            "content_hash": None,
        }


def _crawl_url_payloads(
    candidates: list[dict[str, Any]],
    config: dict[str, Any],
    *,
    headless: bool,
    timeout: int,
) -> list[dict[str, str | None]]:
    def crawl_error(candidate: dict[str, Any], message: str) -> dict[str, str | None]:
        return {
            "url": str(candidate["url"]),
            "status": STATUS_FAILED,
            "message": message,
            "content_hash": None,
        }

    return FlameRunnerDispatcher().run(
        crawl_and_save,
        candidates,
        args=(config,),
        kwargs={"headless": headless, "timeout": timeout},
        error_result=crawl_error,
        log_message=f"Dispatching {len(candidates)} URL crawl tasks using flamepy.runner",
    )


async def crawl_urls(
    candidates: list[CrawlCandidate],
    config: CrawlTaskConfig,
    *,
    timeout: int = 30,
    headless: bool = True,
) -> list[CrawlTaskOutcome]:
    payloads = [
        {"url": candidate.url, "query": candidate.query, "title": candidate.title}
        for candidate in candidates
    ]
    raw_results = await asyncio.to_thread(
        _crawl_url_payloads,
        payloads,
        asdict(config),
        headless=headless,
        timeout=timeout,
    )

    return [
        CrawlTaskOutcome(
            url=str(result.get("url") or ""),
            status=str(result.get("status") or STATUS_FAILED),
            message=result.get("message"),
            content_hash=result.get("content_hash"),
        )
        for result in raw_results
    ]


async def extract_links_from_search_engines(
    urls: list[str],
    session_id: str | None = None,
    headless: bool = True,
) -> list[str]:
    if not urls:
        return []

    _ = session_id
    pages = urls[:MAX_SEARCH_ENGINE_PAGES]
    logger.info(f"Extracting links from {len(pages)} search engine pages with Playwright")

    def render_pages() -> list[dict[str, str | int | None]]:
        return [
            _render_with_playwright(
                url,
                headless=headless,
                output_fmt=RenderOutputFormat.HTML,
                timeout=30,
            )
            for url in pages
        ]

    raw_results = await asyncio.to_thread(render_pages)

    all_links: list[str] = []
    for raw in raw_results:
        html = raw.get("content")
        url = str(raw.get("url") or "")
        if not isinstance(html, str) or not html:
            continue

        links = extract_links_from_html(html, url)
        logger.info(f"Extracted {len(links)} links from {url}")
        all_links.extend(links[:MAX_LINKS_PER_SEARCH_ENGINE_PAGE])

    logger.info(f"Total links extracted: {len(all_links)}")
    return all_links
