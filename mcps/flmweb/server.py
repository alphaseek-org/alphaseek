"""AlphaSeek flmweb MCP server: `crawl` and `search` over Streamable HTTP.

The server embeds flamepy.app and stays up, so it holds the Flame application and the crawler service
session itself. `crawl` fans the URLs out to Flame executors, which fetch each page and return its
full content as markdown. `search` gets DuckDuckGo results from ddgs in the server process, then reads
the top hits in parallel through the same session. Every request needs `Authorization: Bearer $ALPHASEEK_MCP_TOKEN`; /healthz
is open.
"""

from __future__ import annotations

import asyncio
import atexit
import hmac
import os
from typing import Any
from urllib.parse import urlparse

import common
import flame
import websearch
from common import ToolError

MAX_URL_LENGTH = 2048
MAX_QUERY_LENGTH = 500
HARD_MAX_CHARS = 100_000
_inflight: asyncio.Semaphore | None = None
_searching: asyncio.Semaphore | None = None


def inflight() -> asyncio.Semaphore:
    """Pages being fetched at once across all calls; created on first use inside the running loop."""
    global _inflight
    if _inflight is None:
        _inflight = asyncio.Semaphore(common.env_int("ALPHASEEK_CRAWL_MAX_INFLIGHT", 32))
    return _inflight


def searching() -> asyncio.Semaphore:
    """Searches running at once across all calls: the free engines rate limit a burst."""
    global _searching
    if _searching is None:
        _searching = asyncio.Semaphore(common.env_int("ALPHASEEK_SEARCH_MAX_CONCURRENT", 3))
    return _searching


def check_input(urls: Any, max_chars: Any) -> list[str]:
    limit = common.env_int("ALPHASEEK_CRAWL_MAX_URLS", 20)
    if not isinstance(urls, list) or not 1 <= len(urls) <= limit:
        raise ToolError(f"urls must be a list of 1-{limit} URLs")
    if isinstance(max_chars, bool) or not isinstance(max_chars, int) or not 1 <= max_chars <= HARD_MAX_CHARS:
        raise ToolError(f"max_chars must be an integer from 1 to {HARD_MAX_CHARS}")
    return urls


def problem(url: Any) -> str | None:
    """A reason the URL cannot be crawled, found without touching the network."""
    if not isinstance(url, str) or not url.strip() or len(url) > MAX_URL_LENGTH:
        return f"each URL must be a non-empty string of at most {MAX_URL_LENGTH} characters"
    parts = urlparse(url.strip())
    if parts.scheme not in ("http", "https") or not parts.hostname:
        return "only http and https URLs with a host can be crawled"
    return None


async def crawl(
    urls: list[str],
    max_chars: int = 30000,
) -> list[dict[str, Any]]:
    """Fetch web pages and return their content as markdown, with a quick overview of each.

    Each page is fetched on a Flame executor, in parallel: pass all the pages you want now in one call
    (up to 20 URLs), not one call per URL, which runs them one after another. HTML and XML are read with trafilatura, which
    keeps the main content as markdown and drops navigation, headers, footers and sidebars; PDFs, Office
    files, CSV, JSON and plain text are converted with markitdown, which also covers a page trafilatura
    finds nothing in. Returns one object per URL, in order: url, final_url (after redirects), status, content_type, title,
    description (the page's own meta description), outline (its headings, to find the part to read),
    extraction ("trafilatura" or "markitdown", the reader used), content (markdown, cut at max_chars), truncated, chars, or
    {url, error} when that page could not be fetched. Private, loopback and non-http(s) addresses are refused.
    """
    urls = check_input(urls, max_chars)
    return await fetch_pages(urls, max_chars)


async def fetch_pages(urls: list[Any], max_chars: int) -> list[dict[str, Any]]:
    """Fetch the pages on the executors at once, in order; a repeated URL is fetched once, a failure is {url, error}."""
    timeout = common.env_int("ALPHASEEK_CRAWL_TIMEOUT", 120)
    cache: dict[str, asyncio.Task] = {}

    async def one(url: str) -> dict[str, Any]:
        reason = problem(url)
        if reason:
            return {"url": url, "error": reason}
        try:
            async with inflight():
                service = await asyncio.to_thread(flame.cluster().crawler)
                future = service.fetch(url.strip(), max_chars)
                return await asyncio.wait_for(asyncio.to_thread(future.get), timeout)
        except asyncio.TimeoutError:
            return {"url": url, "error": f"timed out after {timeout}s"}
        except Exception as error:  # one failed page must not hide the others
            return {"url": url, "error": common.redact(f"{type(error).__name__}: {error}")}

    keys = [url if isinstance(url, str) else repr(url) for url in urls]
    for key, url in zip(keys, urls):  # a repeated URL is fetched once
        if key not in cache:
            cache[key] = asyncio.ensure_future(one(url))
    results = await asyncio.gather(*(cache[key] for key in keys))
    return [dict(result) for result in results]



def check_search(query: Any, max_results: Any, read: Any, max_chars: Any) -> str:
    if not isinstance(query, str) or not query.strip() or len(query) > MAX_QUERY_LENGTH:
        raise ToolError(f"query must be a non-empty string of at most {MAX_QUERY_LENGTH} characters")
    limit = common.env_int("ALPHASEEK_SEARCH_MAX_RESULTS", 10)
    for name, value, low, high in (("max_results", max_results, 1, limit), ("read", read, 0, limit)):
        if isinstance(value, bool) or not isinstance(value, int) or not low <= value <= high:
            raise ToolError(f"{name} must be an integer from {low} to {high}")
    if read > max_results:
        raise ToolError("read cannot be more than max_results")
    if isinstance(max_chars, bool) or not isinstance(max_chars, int) or not 1 <= max_chars <= HARD_MAX_CHARS:
        raise ToolError(f"max_chars must be an integer from 1 to {HARD_MAX_CHARS}")
    return query.strip()


async def search(
    query: str,
    max_results: int = 10,
    read: int = 10,
    max_chars: int = 30000,
) -> dict[str, Any]:
    """Search the web (DuckDuckGo) and read the best hits, in one call.

    The first `read` hits are fetched in parallel on Flame executors exactly as `crawl` does. Returns {query, results}, where each result is
    {title, url, snippet} and, for the first `read` hits, `page`: the crawl result of that URL (content as markdown cut at
    max_chars, title, outline, ...) or {url, error} when the page could not be fetched. Set read=0 to get only titles,
    URLs and snippets, then `crawl` the ones worth reading. On failure returns {query, error}. Search engines
    rate-limit: do not repeat the same query in a loop.
    """
    query = check_search(query, max_results, read, max_chars)
    timeout = common.env_int("ALPHASEEK_SEARCH_TIMEOUT", 90)
    try:
        async with searching():  # waiting for a turn is not part of the search's own time
            results = await asyncio.wait_for(asyncio.to_thread(websearch.search, query, max_results), timeout)
    except asyncio.TimeoutError:
        return {"query": query, "error": f"search timed out after {timeout}s"}
    except Exception as error:
        return {"query": query, "error": common.redact(f"{type(error).__name__}: {error}")}
    pages = await fetch_pages([hit["url"] for hit in results[:read]], max_chars)
    for hit, page in zip(results, pages):
        hit["page"] = page
    return {"query": query, "results": results}


TOOLS = (crawl, search)


def shutdown() -> None:
    """Close the crawler session, then destroy the Flame application."""
    flame.cluster().close()


class BearerAuth:
    """ASGI middleware: Bearer token on everything except /healthz."""

    def __init__(self, app: Any, token: str):
        self.app, self.token = app, token.strip().encode()

    async def __call__(self, scope: dict, receive: Any, send: Any) -> None:
        if scope["type"] != "http":
            return await self.app(scope, receive, send)
        if scope["path"] == "/healthz":
            return await self._reply(send, 200, b"ok")
        supplied = dict(scope["headers"]).get(b"authorization", b"")
        if not (supplied.startswith(b"Bearer ") and hmac.compare_digest(supplied[7:], self.token)):
            return await self._reply(send, 401, b"unauthorized")
        await self.app(scope, receive, send)

    @staticmethod
    async def _reply(send: Any, status: int, body: bytes) -> None:
        await send({"type": "http.response.start", "status": status, "headers": [(b"content-type", b"text/plain")]})
        await send({"type": "http.response.body", "body": body})


def build_app(token: str | None = None) -> Any:
    token = (token if token is not None else os.environ.get("ALPHASEEK_MCP_TOKEN") or "").strip()
    if not token:
        raise SystemExit("ALPHASEEK_MCP_TOKEN is required")
    from mcp.server.fastmcp import FastMCP
    from mcp.server.transport_security import TransportSecuritySettings

    # The default allow-list only admits localhost Host headers, which rejects the in-cluster Service
    # name. DNS-rebinding protection guards browsers reaching local servers; here every request must
    # carry the bearer token and the NetworkPolicy limits who can connect.
    security = TransportSecuritySettings(enable_dns_rebinding_protection=False)
    server = FastMCP("alphaseek-flmweb", stateless_http=True, json_response=True, transport_security=security)
    for tool in TOOLS:
        server.tool()(tool)
    return BearerAuth(server.streamable_http_app(), token)


def main() -> None:
    import uvicorn

    common.use_src()
    os.chdir(common.ROOT)  # flamepy.app packages the working directory
    atexit.register(shutdown)
    uvicorn.run(
        build_app(),
        host=os.environ.get("ALPHASEEK_MCP_HOST", "0.0.0.0"),
        port=int(os.environ.get("ALPHASEEK_MCP_PORT", "8080")),
        timeout_graceful_shutdown=30,
    )


if __name__ == "__main__":
    main()
