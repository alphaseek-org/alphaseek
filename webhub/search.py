from __future__ import annotations

import asyncio
import logging
from urllib.parse import urlparse

from ddgs import DDGS
from ddgs.exceptions import DDGSException, RatelimitException, TimeoutException

from webhub.models import SearchResult

logger = logging.getLogger(__name__)

SEARCH_ENGINE_DOMAINS = frozenset(
    [
        "google.com",
        "bing.com",
        "yahoo.com",
        "duckduckgo.com",
        "yandex.com",
        "yandex.ru",
        "baidu.com",
        "startpage.com",
        "brave.com",
        "mojeek.com",
        "grokipedia.com",
        "search.yahoo.com",
        "search.brave.com",
    ]
)


def is_search_engine_url(url: str) -> bool:
    try:
        parsed = urlparse(url)
        domain = parsed.netloc.lower()
        for se_domain in SEARCH_ENGINE_DOMAINS:
            if domain == se_domain or domain.endswith("." + se_domain):
                return True
        return False
    except ValueError:
        return False


async def search_ddgs(query: str, max_results: int = 10) -> list[SearchResult]:
    def search_blocking() -> list[SearchResult]:
        logger.info(f"Searching DDGS: {query} (max_results={max_results})")

        backends = ["api", "html", "lite"]
        raw_results: list[dict] = []

        for backend in backends:
            try:
                with DDGS(timeout=15) as ddgs:
                    raw_results = list(
                        ddgs.text(
                            query=query.strip(),
                            max_results=max_results,
                            safesearch="moderate",
                            backend=backend,
                        )
                    )
                if raw_results:
                    logger.info(f"DDGS: got {len(raw_results)} results with backend={backend}")
                    break
            except RatelimitException:
                logger.warning(f"DDGS rate limit exceeded (backend={backend})")
            except TimeoutException:
                logger.warning(f"DDGS timeout (backend={backend})")
            except DDGSException as e:
                logger.warning(f"DDGS error (backend={backend}): {e}")

        if not raw_results:
            logger.warning(f"DDGS: no results for: {query}")
            return []

        results = []
        for i, r in enumerate(raw_results, 1):
            url = r.get("href", "")
            if not url:
                continue
            is_se = is_search_engine_url(url)
            logger.info(f"  [{i}] {url} {'(search engine)' if is_se else ''}")
            results.append(
                SearchResult(
                    title=r.get("title", ""),
                    url=url,
                    body=r.get("body", ""),
                    is_search_engine=is_se,
                )
            )

        search_engine_count = sum(1 for r in results if r.is_search_engine)
        if search_engine_count > 0:
            logger.info(f"Found {search_engine_count} search engine URLs that need link extraction")

        return results

    return await asyncio.to_thread(search_blocking)
