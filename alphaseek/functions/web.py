"""Web search and crawling functions."""

from __future__ import annotations

import asyncio
import json
import logging
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from alphaseek.models import AgentSessionContext

logger = logging.getLogger(__name__)


async def web_search(
    context: AgentSessionContext,
    query: str,
    max_results: int = 5,
) -> list[dict[str, Any]]:
    """Search the web and return page contents.

    Uses DuckDuckGo to find relevant URLs, then crawls the top results
    and returns the actual page content for analysis.

    Args:
        context: Agent session context
        query: Search query string
        max_results: Maximum number of pages to crawl (default: 5, max: 10)

    Returns:
        web_crawl result list for discovered URLs.
    """
    if not query or not query.strip():
        return []

    if max_results < 1:
        return []

    # Limit to 10 pages to avoid long execution times
    if max_results > 10:
        max_results = 10

    try:
        from ddgs import DDGS
        from ddgs.exceptions import DDGSException, RatelimitException, TimeoutException

        logger.info(f"[web_search] Searching for: {query} (max_results={max_results})")

        def search_text() -> list[dict[str, Any]]:
            with DDGS(timeout=10) as ddgs:
                return list(
                    ddgs.text(
                        query=query.strip(),
                        max_results=max_results,
                        safesearch="moderate",
                    )
                )

        search_results = await asyncio.to_thread(search_text)

        if not search_results:
            return []

        logger.info(f"[web_search] Found {len(search_results)} results, crawling pages...")

        urls = [r["href"] for r in search_results if r.get("href")]

        if not urls:
            return []

        return await web_crawl(context, urls)

    except RatelimitException:
        error = "DuckDuckGo rate limit exceeded. Please wait before searching again."
        logger.warning(f"[web_search] {error}")
        return []
    except TimeoutException:
        error = "Search request timed out."
        logger.error(f"[web_search] {error}")
        return []
    except DDGSException as e:
        error = f"Search failed: {e}"
        logger.error(f"[web_search] {error}")
        return []
    except ImportError:
        error = "ddgs library not installed. Install with: pip install ddgs"
        logger.error(f"[web_search] {error}")
        return []
    except Exception as e:
        error = f"Search failed: {e}"
        logger.error(f"[web_search] {error}", exc_info=True)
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
    except Exception:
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
