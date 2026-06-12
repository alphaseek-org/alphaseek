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

    def search_text() -> list[dict[str, Any]]:
        with DDGS(timeout=15) as ddgs:
            return list(
                ddgs.text(
                    query=query.strip(),
                    max_results=max_results * 3,
                    safesearch="moderate",
                    region="us-en",
                    backend="google",
                )
            )

    try:
        search_results = await asyncio.to_thread(search_text)
    except RatelimitException:
        logger.warning("[web_search] DDGS rate limit exceeded")
        return []
    except TimeoutException:
        logger.warning("[web_search] DDGS timeout")
        return []
    except DDGSException as e:
        logger.warning(f"[web_search] DDGS error: {e}")
        return []

    if not search_results:
        logger.warning(f"[web_search] DDGS: no results for: {query}")
        return []

    urls = [
        r["href"] for r in search_results if r.get("href") and not _is_search_engine_url(r["href"])
    ][:max_results]

    if not urls:
        logger.warning(f"[web_search] DDGS: all {len(search_results)} results filtered")
        return []

    logger.info(f"[web_search] DDGS: crawling {len(urls)} URLs")
    return await web_crawl(context, urls)


async def web_search(
    context: AgentSessionContext,
    query: str,
    max_results: int = 5,
) -> list[dict[str, Any]]:
    """Search the web and return page contents.

    Uses Tavily if TAVILY_API_KEY is set, otherwise falls back to DDGS + crawl.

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

    if api_key:
        try:
            return await _search_tavily(query, max_results, api_key)
        except ImportError:
            logger.warning("[web_search] tavily-python not installed, falling back to DDGS")
        except Exception as e:
            logger.warning(f"[web_search] Tavily failed: {e}, falling back to DDGS")

    try:
        return await _search_ddgs(context, query, max_results)
    except ImportError:
        logger.error("[web_search] Neither tavily-python nor ddgs installed")
        return []
    except Exception as e:
        logger.error(f"[web_search] Search failed: {e}", exc_info=True)
        return []


CRAWL_BATCH_SIZE = 10
CRAWL_SCRIPT_TEMPLATE = """# /// script
# dependencies = ["httpx", "markitdown"]
# ///
import json
import os
from pathlib import Path
from tempfile import NamedTemporaryFile
from concurrent.futures import ThreadPoolExecutor
from urllib.parse import urlparse

import httpx
from markitdown import MarkItDown

URLS = {urls_json}
md = MarkItDown(enable_plugins=False)

def item(url: str, content: str | None, status: int | None, message: str | None) -> dict:
    return {{
        "url": url,
        "content": content,
        "status": status,
        "message": message,
    }}

def convert_response(url: str, response: httpx.Response) -> str:
    suffix = Path(urlparse(str(response.url)).path).suffix or ".html"
    tmp_path = None
    try:
        with NamedTemporaryFile(suffix=suffix, delete=False) as tmp:
            tmp.write(response.content)
            tmp.flush()
            tmp_path = tmp.name

        result = md.convert(tmp_path)
        content = result.text_content if result.text_content else response.text
        return content[:50000]
    except (OSError, ValueError, RuntimeError):
        return response.text[:50000]
    finally:
        if tmp_path:
            try:
                os.unlink(tmp_path)
            except OSError:
                pass

def fetch_url(url: str) -> dict:
    try:
        with httpx.Client(timeout=30, follow_redirects=True) as client:
            response = client.get(url)

        status = response.status_code
        if status != 200:
            message = response.reason_phrase or f"HTTP status {{status}}"
            return item(url, None, status, message)

        return item(url, convert_response(url, response), status, None)
    except Exception as e:
        return item(url, None, None, str(e))

def fetch_all(urls: list[str]) -> list[dict]:
    with ThreadPoolExecutor(max_workers=10) as executor:
        return list(executor.map(fetch_url, urls))

results = fetch_all(URLS)
print(json.dumps(results))
"""


async def web_crawl(
    context: AgentSessionContext,
    urls: list[str],
) -> list[dict[str, Any]]:
    """Crawl multiple URLs in parallel and return their content.

    Uses Sandbox to execute a Python script that fetches all URLs
    concurrently using httpx and asyncio.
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

    from alphaseek.functions.sandbox import Sandbox

    logger.info(f"[web_crawl] Crawling {len(urls)} URLs in batches of {CRAWL_BATCH_SIZE}")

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
