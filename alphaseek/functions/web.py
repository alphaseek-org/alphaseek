"""Web search and crawling functions."""

from __future__ import annotations

import asyncio
import json
import logging
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from alphaseek.models import AgentSessionContext

logger = logging.getLogger(__name__)


def web_search(
    context: AgentSessionContext,
    query: str,
    max_results: int = 5,
) -> dict[str, Any]:
    """Search the web and return page contents.

    Uses DuckDuckGo to find relevant URLs, then crawls the top results
    and returns the actual page content for analysis.

    Args:
        context: Agent session context
        query: Search query string
        max_results: Maximum number of pages to crawl (default: 5, max: 10)

    Returns:
        Dictionary with search results including full page content
    """
    if not query or not query.strip():
        return {
            "success": False,
            "error": "Query cannot be empty.",
        }

    if max_results < 1:
        return {
            "success": False,
            "error": "max_results must be at least 1.",
        }

    # Limit to 10 pages to avoid long execution times
    if max_results > 10:
        max_results = 10

    try:
        from ddgs import DDGS
        from ddgs.exceptions import DDGSException, RatelimitException, TimeoutException

        logger.info(f"[web_search] Searching for: {query} (max_results={max_results})")

        with DDGS(timeout=10) as ddgs:
            search_results = ddgs.text(
                query=query.strip(),
                max_results=max_results,
                safesearch="moderate",
            )

        if not search_results:
            return {
                "success": False,
                "error": "No results found.",
            }

        logger.info(f"[web_search] Found {len(search_results)} results, crawling pages...")

        urls = [r["href"] for r in search_results if r.get("href")]

        if not urls:
            return {
                "success": True,
                "query": query,
                "results": search_results,
                "count": len(search_results),
                "note": "No crawlable URLs found in search results.",
            }

        crawl_result = web_crawl(context, urls)

        if not crawl_result.get("success"):
            logger.warning(f"[web_search] Crawl failed, returning search results only")
            return {
                "success": True,
                "query": query,
                "results": search_results,
                "count": len(search_results),
                "crawl_error": crawl_result.get("error"),
            }

        crawl_results_list = crawl_result.get("results", [])
        crawl_by_url = {r["url"]: r for r in crawl_results_list}
        enriched_results = []

        for sr in search_results:
            url = sr.get("href")
            enriched = {
                "title": sr.get("title"),
                "url": url,
                "snippet": sr.get("body"),
            }

            if url and url in crawl_by_url:
                crawl_data = crawl_by_url[url]
                if crawl_data.get("success"):
                    enriched["content"] = crawl_data.get("content")
                    enriched["status"] = crawl_data.get("status")
                else:
                    enriched["crawl_error"] = crawl_data.get("error")

            enriched_results.append(enriched)

        successful_crawls = sum(1 for r in enriched_results if r.get("content"))
        logger.info(
            f"[web_search] Completed: {successful_crawls}/{len(enriched_results)} pages crawled"
        )

        return {
            "success": True,
            "query": query,
            "results": enriched_results,
            "count": len(enriched_results),
            "crawled": successful_crawls,
        }

    except RatelimitException:
        error = "DuckDuckGo rate limit exceeded. Please wait before searching again."
        logger.warning(f"[web_search] {error}")
        return {
            "success": False,
            "error": error,
        }
    except TimeoutException:
        error = "Search request timed out."
        logger.error(f"[web_search] {error}")
        return {
            "success": False,
            "error": error,
        }
    except DDGSException as e:
        error = f"Search failed: {e}"
        logger.error(f"[web_search] {error}")
        return {
            "success": False,
            "error": error,
        }
    except ImportError:
        error = "ddgs library not installed. Install with: pip install ddgs"
        logger.error(f"[web_search] {error}")
        return {
            "success": False,
            "error": error,
        }
    except Exception as e:
        error = f"Search failed: {e}"
        logger.error(f"[web_search] {error}", exc_info=True)
        return {
            "success": False,
            "error": error,
        }


CRAWL_BATCH_SIZE = 10
CRAWL_SCRIPT_TEMPLATE = """# /// script
# dependencies = ["httpx", "markitdown"]
# ///
import asyncio
import json
import io
import httpx
from markitdown import MarkItDown

URLS = {urls_json}
md_converter = MarkItDown(enable_plugins=False)

def html_to_markdown(html_content: str) -> str:
    try:
        result = md_converter.convert_stream(io.BytesIO(html_content.encode("utf-8")), file_extension=".html")
        return result.text_content[:50000] if result.text_content else ""
    except Exception:
        return html_content[:50000]

async def fetch_url(client: httpx.AsyncClient, url: str) -> dict:
    try:
        response = await client.get(url, timeout=30.0, follow_redirects=True)
        content_type = response.headers.get("content-type", "")
        raw_content = response.text
        if "text/html" in content_type:
            content = html_to_markdown(raw_content)
        else:
            content = raw_content[:50000]
        return {{
            "url": url,
            "status": response.status_code,
            "content": content,
            "success": True,
        }}
    except Exception as e:
        return {{
            "url": url,
            "status": None,
            "content": None,
            "success": False,
            "error": str(e),
        }}

async def fetch_all(urls: list[str]) -> list[dict]:
    limits = httpx.Limits(max_keepalive_connections=10, max_connections=10)
    async with httpx.AsyncClient(limits=limits) as client:
        tasks = [fetch_url(client, url) for url in urls]
        return await asyncio.gather(*tasks)

results = asyncio.run(fetch_all(URLS))
print(json.dumps(results))
"""


def web_crawl(
    context: AgentSessionContext,
    urls: list[str],
) -> dict[str, Any]:
    """Crawl multiple URLs in parallel and return their content.

    Uses Sandbox to execute a Python script that fetches all URLs
    concurrently using httpx and asyncio.
    """
    if not urls:
        return {
            "success": False,
            "error": "URLs list cannot be empty.",
        }

    if len(urls) > 20:
        return {
            "success": False,
            "error": "Maximum 20 URLs allowed per request.",
        }

    for url in urls:
        if not url.startswith(("http://", "https://")):
            return {
                "success": False,
                "error": f"Invalid URL scheme. Only http:// and https:// allowed: {url}",
            }

    from alphaseek.functions.sandbox import Sandbox

    logger.info(f"[web_crawl] Crawling {len(urls)} URLs in batches of {CRAWL_BATCH_SIZE}")

    sandbox = Sandbox(ssn_id=getattr(context, "session_id", None))
    all_results: list[dict[str, Any]] = []

    for i in range(0, len(urls), CRAWL_BATCH_SIZE):
        batch = urls[i : i + CRAWL_BATCH_SIZE]
        code = CRAWL_SCRIPT_TEMPLATE.format(urls_json=json.dumps(batch))

        result = asyncio.run(sandbox.run(code, timeout=600))

        if result["status"] != 0:
            logger.error(
                f"[web_crawl] Batch {i // CRAWL_BATCH_SIZE + 1} failed: {result['message']}"
            )
            return {
                "success": False,
                "error": result["message"],
            }

        try:
            batch_results = json.loads(result["output"])
            all_results.extend(batch_results)
        except json.JSONDecodeError as e:
            error = f"Failed to parse crawl results for batch {i // CRAWL_BATCH_SIZE + 1}: {e}"
            logger.error(f"[web_crawl] {error}")
            return {
                "success": False,
                "error": error,
                "raw_output": result["output"],
            }

    successful = sum(1 for r in all_results if r.get("success"))
    logger.info(f"[web_crawl] Crawled {successful}/{len(urls)} URLs successfully")

    return {
        "success": True,
        "results": all_results,
        "total": len(urls),
        "successful": successful,
        "failed": len(urls) - successful,
    }
