"""Web search and crawling functions."""

from __future__ import annotations

import asyncio
import json
import logging
import os
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from alphaseek.models import AgentSessionContext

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


def _is_search_engine_url(url: str) -> bool:
    try:
        from urllib.parse import urlparse

        parsed = urlparse(url)
        domain = parsed.netloc.lower()
        for se_domain in SEARCH_ENGINE_DOMAINS:
            if domain == se_domain or domain.endswith("." + se_domain):
                return True
        return False
    except ValueError:
        return False


def _extract_links_from_html(html: str, base_url: str) -> list[str]:
    from urllib.parse import urljoin, urlparse

    try:
        from bs4 import BeautifulSoup
    except ImportError:
        logger.warning("[web_search] beautifulsoup4 not installed, skipping link extraction")
        return []

    soup = BeautifulSoup(html, "html.parser")
    links = []

    for anchor in soup.find_all("a", href=True):
        href = anchor["href"]
        if not href or href.startswith(("#", "javascript:", "mailto:", "tel:")):
            continue

        try:
            absolute_url = urljoin(base_url, href)
            parsed = urlparse(absolute_url)
            if parsed.scheme in ("http", "https") and not _is_search_engine_url(absolute_url):
                links.append(absolute_url)
        except ValueError:
            continue

    seen = set()
    return [link for link in links if not (link in seen or seen.add(link))]


async def _search_tavily(
    query: str,
    max_results: int,
    api_key: str,
) -> list[dict[str, Any]]:
    from tavily import TavilyClient

    logger.info(f"[web_search] Tavily: {query} (max_results={max_results})")

    def search() -> dict[str, Any]:
        client = TavilyClient(api_key=api_key)
        return client.search(
            query=query.strip(),
            max_results=max_results,
            include_raw_content=True,
            search_depth="basic",
        )

    response = await asyncio.to_thread(search)

    results = response.get("results", [])
    if not results:
        logger.warning(f"[web_search] Tavily: no results for: {query}")
        return []

    logger.info(f"[web_search] Tavily: found {len(results)} results")

    return [
        {
            "url": r.get("url", ""),
            "content": r.get("raw_content") or r.get("content", ""),
            "status": 200,
            "message": None,
        }
        for r in results
    ]


async def _search_ddgs(
    context: AgentSessionContext,
    query: str,
    max_results: int,
) -> list[dict[str, Any]]:
    from ddgs import DDGS
    from ddgs.exceptions import DDGSException, RatelimitException, TimeoutException

    logger.info(f"[web_search] DDGS fallback: {query} (max_results={max_results})")

    def search_text(backend: str) -> list[dict[str, Any]]:
        with DDGS(timeout=15) as ddgs:
            return list(
                ddgs.text(
                    query=query.strip(),
                    max_results=max_results * 3,
                    safesearch="moderate",
                    backend=backend,
                )
            )

    search_results: list[dict[str, Any]] = []
    backends = ["api", "html", "lite"]

    for backend in backends:
        try:
            search_results = await asyncio.to_thread(search_text, backend)
            if search_results:
                logger.info(f"[web_search] DDGS: got {len(search_results)} results with backend={backend}")
                break
        except RatelimitException:
            logger.warning(f"[web_search] DDGS rate limit exceeded (backend={backend})")
        except TimeoutException:
            logger.warning(f"[web_search] DDGS timeout (backend={backend})")
        except DDGSException as e:
            logger.warning(f"[web_search] DDGS error (backend={backend}): {e}")

    if not search_results:
        logger.warning(f"[web_search] DDGS: no results for: {query}")
        return []

    regular_urls = []
    search_engine_urls = []
    for r in search_results:
        href = r.get("href")
        if not href:
            continue
        logger.info(f"[web_search] DDGS result: {href}")
        if _is_search_engine_url(href):
            search_engine_urls.append(href)
        else:
            regular_urls.append(href)

    extracted_urls: list[str] = []
    if search_engine_urls:
        logger.info(f"[web_search] DDGS: extracting links from {len(search_engine_urls)} search engine URLs")
        se_results = await web_crawl(context, search_engine_urls[:5])
        for result in se_results:
            if result.get("status") == 200 and result.get("content"):
                links = _extract_links_from_html(result["content"], result["url"])
                extracted_urls.extend(links[:10])

    all_urls = regular_urls + extracted_urls
    unique_urls = []
    seen = set()
    for url in all_urls:
        if url not in seen:
            seen.add(url)
            unique_urls.append(url)

    urls_to_crawl = unique_urls[:max_results]

    if not urls_to_crawl:
        logger.warning(f"[web_search] DDGS: all {len(search_results)} results filtered")
        return []

    logger.info(f"[web_search] DDGS: crawling {len(urls_to_crawl)} URLs")
    return await web_crawl(context, urls_to_crawl)


async def web_search(
    context: AgentSessionContext,
    query: str,
    max_results: int = 5,
) -> list[dict[str, Any]]:
    """Search the web and return page contents.

    Uses Tavily if TAVILY_API_KEY is set, otherwise falls back to DDGS + Selenium crawl.

    Args:
        context: Agent session context
        query: Search query string
        max_results: Maximum number of results (default: 5, max: 10)

    Returns:
        List of search results with url, content, status, and message fields.
    """
    if not query or not query.strip():
        return []

    if max_results < 1:
        return []

    if max_results > 10:
        max_results = 10

    api_key = os.environ.get("TAVILY_API_KEY")
    results: list[dict[str, Any]] = []

    if api_key:
        try:
            results = await _search_tavily(query, max_results, api_key)
            _write_debug_output(query, results)
            return results
        except ImportError:
            logger.warning("[web_search] tavily-python not installed, falling back to DDGS")
        except Exception as e:
            logger.warning(f"[web_search] Tavily failed: {e}, falling back to DDGS")

    try:
        results = await _search_ddgs(context, query, max_results)
    except ImportError:
        logger.error("[web_search] Neither tavily-python nor ddgs installed")
    except Exception as e:
        logger.error(f"[web_search] Search failed: {e}", exc_info=True)

    _write_debug_output(query, results)
    return results


def _write_debug_output(query: str, results: list[dict[str, Any]]) -> None:
    import tempfile
    from datetime import datetime

    debug_dir = os.path.join(tempfile.gettempdir(), "alphaseek_web_search")
    os.makedirs(debug_dir, exist_ok=True)

    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    safe_query = "".join(c if c.isalnum() or c in " -_" else "_" for c in query[:50])
    filename = f"{timestamp}_{safe_query}.json"
    filepath = os.path.join(debug_dir, filename)

    try:
        with open(filepath, "w", encoding="utf-8") as f:
            json.dump({"query": query, "results": results}, f, ensure_ascii=False, indent=2)
        logger.debug(f"[web_search] Debug output written to {filepath}")
    except OSError as e:
        logger.warning(f"[web_search] Failed to write debug output: {e}")


async def web_crawl(
    context: AgentSessionContext,
    urls: list[str],
) -> list[dict[str, Any]]:
    """Crawl multiple URLs using Selenium + trafilatura for JS-rendered content.

    Args:
        context: Agent session context
        urls: List of URLs to crawl (max 20)

    Returns:
        List of crawl results with url, content, status, and message fields.
    """
    if not urls:
        return []

    if len(urls) > 20:
        return [
            {
                "url": url,
                "content": None,
                "status": None,
                "message": "Maximum 20 URLs allowed per request.",
            }
            for url in urls
        ]

    for url in urls:
        if not url.startswith(("http://", "https://")):
            return [
                {
                    "url": url,
                    "content": None,
                    "status": None,
                    "message": f"Invalid URL scheme. Only http:// and https:// allowed: {url}",
                }
            ]

    try:
        from webhub.crawl import crawl_urls

        logger.info(f"[web_crawl] Crawling {len(urls)} URLs with Selenium + trafilatura")

        def do_crawl() -> list[dict[str, Any]]:
            results = crawl_urls(urls, headless=True, timeout=30)
            return [
                {
                    "url": r.url,
                    "content": r.content,
                    "status": 200 if r.status == "success" else None,
                    "message": r.error,
                }
                for r in results
            ]

        return await asyncio.to_thread(do_crawl)

    except ImportError:
        logger.warning("[web_crawl] webhub.crawl not available, falling back to httpx")
        return await _crawl_httpx(context, urls)
    except Exception as e:
        logger.error(f"[web_crawl] Selenium crawl failed: {e}, falling back to httpx")
        return await _crawl_httpx(context, urls)


async def _crawl_httpx(
    context: AgentSessionContext,
    urls: list[str],
) -> list[dict[str, Any]]:
    """Fallback crawler using httpx + trafilatura (no JS rendering)."""
    from alphaseek.functions.sandbox import Sandbox

    CRAWL_BATCH_SIZE = 10
    CRAWL_SCRIPT_TEMPLATE = """# /// script
# dependencies = ["httpx", "trafilatura"]
# ///
import json
from concurrent.futures import ThreadPoolExecutor

import httpx
import trafilatura

URLS = {urls_json}

def item(url: str, content: str | None, status: int | None, message: str | None) -> dict:
    return {{
        "url": url,
        "content": content,
        "status": status,
        "message": message,
    }}

def fetch_url(url: str) -> dict:
    try:
        with httpx.Client(timeout=30, follow_redirects=True) as client:
            response = client.get(url)

        status = response.status_code
        if status != 200:
            message = response.reason_phrase or f"HTTP status {{status}}"
            return item(url, None, status, message)

        html = response.text
        content = trafilatura.extract(
            html,
            output_format="markdown",
            include_comments=False,
            include_tables=True,
            include_links=True,
            no_fallback=False,
        )
        if not content:
            return item(url, None, status, "No content extracted")

        return item(url, content, status, None)
    except Exception as e:
        return item(url, None, None, str(e))

def fetch_all(urls: list[str]) -> list[dict]:
    with ThreadPoolExecutor(max_workers=10) as executor:
        return list(executor.map(fetch_url, urls))

results = fetch_all(URLS)
print(json.dumps(results))
"""

    logger.info(f"[web_crawl] Crawling {len(urls)} URLs with httpx + trafilatura (fallback)")

    sandbox = Sandbox(ssn_id=getattr(context, "session_id", None))
    all_results: list[dict[str, Any]] = []

    for i in range(0, len(urls), CRAWL_BATCH_SIZE):
        batch = urls[i : i + CRAWL_BATCH_SIZE]
        code = CRAWL_SCRIPT_TEMPLATE.format(urls_json=json.dumps(batch))

        result = await sandbox.run(code, timeout=600)

        if result["status"] != 0:
            logger.error(
                f"[web_crawl] Batch {i // CRAWL_BATCH_SIZE + 1} failed: {result['message']}"
            )
            return [
                {
                    "url": url,
                    "content": None,
                    "status": None,
                    "message": result["message"],
                }
                for url in batch
            ]

        try:
            batch_results = json.loads(result["output"])
            all_results.extend(batch_results)
        except json.JSONDecodeError as e:
            error = f"Failed to parse crawl results for batch {i // CRAWL_BATCH_SIZE + 1}: {e}"
            logger.error(f"[web_crawl] {error}")
            return [
                {
                    "url": url,
                    "content": None,
                    "status": None,
                    "message": error,
                }
                for url in batch
            ]

    successful = sum(1 for r in all_results if r.get("status") == 200)
    logger.info(f"[web_crawl] Crawled {successful}/{len(urls)} URLs with HTTP 200")

    return all_results
