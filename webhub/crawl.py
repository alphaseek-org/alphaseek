from __future__ import annotations

import logging
import tempfile
from contextlib import contextmanager
from typing import TYPE_CHECKING
from urllib.parse import urljoin, urlparse

import trafilatura
from bs4 import BeautifulSoup
from selenium import webdriver
from selenium.common.exceptions import TimeoutException, WebDriverException
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.common.by import By
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.support.ui import WebDriverWait

from webhub.models import CrawlResult
from webhub.search import is_search_engine_url

if TYPE_CHECKING:
    from collections.abc import Generator

logger = logging.getLogger(__name__)

USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
    "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
)


@contextmanager
def get_driver(headless: bool = True) -> Generator[webdriver.Chrome, None, None]:
    options = Options()

    # Auto-download Chrome if not installed (Selenium 4.11+)
    options.browser_version = "stable"

    # Core stability options for Docker/Linux
    options.add_argument("--no-sandbox")
    options.add_argument("--disable-dev-shm-usage")
    options.add_argument("--disable-setuid-sandbox")

    if headless:
        options.add_argument("--headless=new")
        options.add_argument("--disable-gpu")

    # Fixes DevToolsActivePort issues
    options.add_argument("--remote-debugging-port=9222")

    # Additional stability
    options.add_argument("--no-zygote")
    options.add_argument("--disable-extensions")
    options.add_argument("--disable-background-networking")
    options.add_argument("--window-size=1920,1080")
    options.add_argument(f"user-agent={USER_AGENT}")

    # Isolated temp directories to prevent conflicts
    options.add_argument(f"--user-data-dir={tempfile.mkdtemp()}")
    options.add_argument(f"--disk-cache-dir={tempfile.mkdtemp()}")

    # SSL handling
    options.add_argument("--ignore-certificate-errors")
    options.add_argument("--ignore-ssl-errors")

    driver = webdriver.Chrome(options=options)

    try:
        yield driver
    finally:
        driver.quit()


def fetch_page_source(driver: webdriver.Chrome, url: str, timeout: int = 30) -> str:
    driver.get(url)
    WebDriverWait(driver, timeout).until(
        EC.presence_of_element_located((By.TAG_NAME, "body"))
    )
    return driver.page_source


def extract_links_from_html(html: str, base_url: str) -> list[str]:
    soup = BeautifulSoup(html, "html.parser")
    links = []

    for anchor in soup.find_all("a", href=True):
        href = anchor["href"]
        if not href or href.startswith(("#", "javascript:", "mailto:", "tel:")):
            continue

        try:
            absolute_url = urljoin(base_url, href)
            parsed = urlparse(absolute_url)
            if parsed.scheme in ("http", "https") and not is_search_engine_url(absolute_url):
                links.append(absolute_url)
        except ValueError:
            continue

    seen: set[str] = set()
    return [link for link in links if not (link in seen or seen.add(link))]


def extract_links_from_search_engines(urls: list[str], headless: bool = True) -> list[str]:
    if not urls:
        return []

    logger.info(f"Extracting links from {len(urls)} search engine pages using Selenium")
    all_links: list[str] = []

    with get_driver(headless=headless) as driver:
        for url in urls:
            try:
                html = fetch_page_source(driver, url, timeout=30)
                links = extract_links_from_html(html, url)
                logger.info(f"Extracted {len(links)} links from {url}")
                all_links.extend(links[:20])
            except TimeoutException:
                logger.warning(f"Timeout extracting links from {url}")
            except WebDriverException as e:
                logger.warning(f"WebDriver error extracting links from {url}: {e}")

    seen: set[str] = set()
    unique_links = [link for link in all_links if not (link in seen or seen.add(link))]
    logger.info(f"Total unique links extracted: {len(unique_links)}")
    return unique_links


def crawl_url(driver: webdriver.Chrome, url: str, timeout: int = 30) -> CrawlResult:
    try:
        html = fetch_page_source(driver, url, timeout=timeout)
        content = trafilatura.extract(
            html,
            output_format="markdown",
            include_comments=False,
            include_tables=True,
            include_links=True,
            no_fallback=False,
        )
        if content:
            return CrawlResult(url=url, content=content, status="success")
        return CrawlResult(url=url, content=None, status="empty", error="No content extracted")
    except TimeoutException:
        return CrawlResult(url=url, status="error", error="Timeout")
    except WebDriverException as e:
        return CrawlResult(url=url, status="error", error=str(e))
    except Exception as e:
        return CrawlResult(url=url, status="error", error=str(e))


def crawl_urls(urls: list[str], headless: bool = True, timeout: int = 30) -> list[CrawlResult]:
    if not urls:
        return []

    logger.info(f"Crawling {len(urls)} URLs using Selenium + trafilatura")
    results: list[CrawlResult] = []

    with get_driver(headless=headless) as driver:
        for i, url in enumerate(urls, 1):
            logger.info(f"[{i}/{len(urls)}] Crawling: {url}")
            result = crawl_url(driver, url, timeout=timeout)
            results.append(result)
            if result.status == "success":
                content_len = len(result.content) if result.content else 0
                logger.info(f"  -> Success: {content_len} chars extracted")
            else:
                logger.warning(f"  -> {result.status}: {result.error}")

    success_count = sum(1 for r in results if r.status == "success")
    logger.info(f"Crawl complete: {success_count}/{len(urls)} successful")
    return results
