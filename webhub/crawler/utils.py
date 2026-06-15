from __future__ import annotations

import asyncio
import logging
from enum import StrEnum
from urllib.parse import parse_qs, unquote, urljoin, urlparse

from webhub.search import is_search_engine_url

logger = logging.getLogger(__name__)

MAX_LINKS_PER_SEARCH_ENGINE_PAGE = 20
USER_AGENT = (
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
    "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0 Safari/537.36"
)

BROWSER_ARGS = [
    "--no-sandbox",
    "--disable-dev-shm-usage",
    "--disable-gpu",
    "--disable-software-rasterizer",
    "--disable-extensions",
    "--disable-background-networking",
    "--disable-background-timer-throttling",
    "--disable-backgrounding-occluded-windows",
    "--disable-breakpad",
    "--disable-default-apps",
    "--disable-hang-monitor",
    "--disable-ipc-flooding-protection",
    "--disable-popup-blocking",
    "--disable-sync",
    "--disable-renderer-backgrounding",
    "--metrics-recording-only",
    "--no-first-run",
    "--ignore-certificate-errors",
    "--mute-audio",
]


class RenderOutputFormat(StrEnum):
    HTML = "html"
    MARKDOWN = "markdown"
    TEXT = "text"


async def _render_with_playwright_async(
    url: str,
    *,
    output_fmt: RenderOutputFormat = RenderOutputFormat.MARKDOWN,
    timeout: int = 30,
) -> dict[str, str | int | None]:
    from playwright.async_api import async_playwright

    try:
        async with async_playwright() as p:
            browser = await p.chromium.launch(headless=True, args=BROWSER_ARGS)
            try:
                context = await browser.new_context(
                    user_agent=USER_AGENT,
                    viewport={"width": 1440, "height": 1200},
                    ignore_https_errors=True,
                )
                page = await context.new_page()

                await page.goto(url, timeout=timeout * 1000, wait_until="domcontentloaded")

                try:
                    await page.wait_for_load_state("networkidle", timeout=min(timeout, 10) * 1000)
                except Exception:
                    pass

                html = await page.content()
                await context.close()
            finally:
                await browser.close()

            if not html:
                return {"url": url, "content": None, "status": None, "message": "Empty page content"}

            if output_fmt == RenderOutputFormat.HTML:
                return {"url": url, "content": html, "status": 200, "message": None}

            import trafilatura
            trafilatura_output_fmt = "txt" if output_fmt == RenderOutputFormat.TEXT else output_fmt.value
            content = trafilatura.extract(
                html,
                output_format=trafilatura_output_fmt,
                include_comments=False,
                include_tables=True,
                include_links=True,
                no_fallback=False,
                url=url,
            )

            if not content:
                return {"url": url, "content": None, "status": None, "message": "No content extracted"}

            return {"url": url, "content": content, "status": 200, "message": None}

    except Exception as e:
        return {"url": url, "content": None, "status": None, "message": str(e)}


def _render_with_playwright(
    url: str,
    *,
    output_fmt: RenderOutputFormat = RenderOutputFormat.MARKDOWN,
    timeout: int = 30,
) -> dict[str, str | int | None]:
    try:
        loop = asyncio.get_running_loop()
    except RuntimeError:
        loop = None

    coro = _render_with_playwright_async(url, output_fmt=output_fmt, timeout=timeout)

    if loop is not None:
        import concurrent.futures
        with concurrent.futures.ThreadPoolExecutor() as pool:
            future = pool.submit(asyncio.run, coro)
            return future.result()
    else:
        return asyncio.run(coro)


def _decode_search_redirect(url: str) -> str:
    parsed = urlparse(url)
    params = parse_qs(parsed.query)

    for key in ("url", "q", "u", "uddg"):
        values = params.get(key)
        if not values:
            continue

        candidate = unquote(values[0])
        if candidate.startswith(("http://", "https://")):
            return candidate

    return url


def _extract_links_from_html(html: str, base_url: str) -> list[str]:
    try:
        from bs4 import BeautifulSoup
    except ImportError:
        logger.warning("beautifulsoup4 not installed, skipping link extraction")
        return []

    soup = BeautifulSoup(html, "html.parser")
    links = []

    for anchor in soup.find_all("a", href=True):
        href = anchor["href"]
        if not href or href.startswith(("#", "javascript:", "mailto:", "tel:")):
            continue

        try:
            absolute_url = urljoin(base_url, href)
            decoded_url = _decode_search_redirect(absolute_url)
            parsed = urlparse(decoded_url)
            if parsed.scheme in ("http", "https") and not is_search_engine_url(decoded_url):
                links.append(decoded_url)
        except ValueError:
            continue

    return links


def _extract_links_from_search_engine(url: str, query: str) -> list[dict[str, str | None]]:
    result = _render_with_playwright(
        url,
        output_fmt=RenderOutputFormat.HTML,
        timeout=30,
    )
    html = result.get("content")
    if not isinstance(html, str) or not html:
        return []

    links = _extract_links_from_html(html, url)
    logger.info(f"Extracted {len(links)} links from search engine: {url}")
    return [
        {"url": link, "query": query, "title": None}
        for link in links[:MAX_LINKS_PER_SEARCH_ENGINE_PAGE]
    ]
