from __future__ import annotations

import logging
from enum import StrEnum
from urllib.parse import parse_qs, unquote, urljoin, urlparse

from webhub.search import is_search_engine_url

logger = logging.getLogger(__name__)

MAX_SEARCH_ENGINE_PAGES = 5
MAX_LINKS_PER_SEARCH_ENGINE_PAGE = 20
USER_AGENT = (
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
    "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0 Safari/537.36"
)


class RenderOutputFormat(StrEnum):
    HTML = "html"
    MARKDOWN = "markdown"
    TEXT = "text"


def _render_with_selenium(
    url: str,
    *,
    headless: bool = True,
    output_fmt: RenderOutputFormat = RenderOutputFormat.MARKDOWN,
    timeout: int = 30,
) -> dict[str, str | int | None]:
    import os
    import shutil
    import subprocess
    import tempfile
    import time
    from contextlib import suppress

    import trafilatura
    from selenium import webdriver
    from selenium.webdriver.chrome.options import Options
    from selenium.webdriver.chrome.service import Service
    from selenium.webdriver.support.ui import WebDriverWait

    chromedriver_path = os.environ.get("CHROMEDRIVER_PATH", "/usr/bin/chromedriver")
    chrome_bin = os.environ.get("CHROME_BIN")

    if not os.path.exists(chromedriver_path):
        return {
            "url": url,
            "content": None,
            "status": None,
            "message": f"chromedriver not found at {chromedriver_path}",
        }

    try:
        version_output = subprocess.run(
            [chromedriver_path, "--version"],
            capture_output=True,
            text=True,
            timeout=5,
        )
        if version_output.returncode != 0:
            return {
                "url": url,
                "content": None,
                "status": None,
                "message": f"chromedriver version check failed: {version_output.stderr}",
            }
    except Exception as e:
        return {
            "url": url,
            "content": None,
            "status": None,
            "message": f"chromedriver pre-check failed: {e}",
        }

    temp_dir = tempfile.mkdtemp(prefix="webhub-chrome-")
    driver = None

    try:
        options = Options()
        if headless:
            options.add_argument("--headless=new")
        options.add_argument("--no-sandbox")
        options.add_argument("--disable-setuid-sandbox")
        options.add_argument("--disable-dev-shm-usage")
        options.add_argument("--disable-gpu")
        options.add_argument("--disable-software-rasterizer")
        options.add_argument("--disable-extensions")
        options.add_argument("--ignore-certificate-errors")
        options.add_argument("--window-size=1440,1200")
        options.add_argument("--remote-debugging-port=0")
        options.add_argument("--disable-background-networking")
        options.add_argument("--disable-default-apps")
        options.add_argument("--disable-sync")
        options.add_argument("--disable-translate")
        options.add_argument("--metrics-recording-only")
        options.add_argument("--no-first-run")
        options.add_argument("--no-zygote")
        options.add_argument("--single-process")
        options.add_argument("--disable-site-isolation-trials")
        options.add_argument("--disable-features=VizDisplayCompositor,IsolateOrigins,site-per-process")
        options.add_argument("--disable-crash-reporter")
        options.add_argument("--disable-breakpad")
        options.add_argument(f"--user-agent={USER_AGENT}")
        options.add_argument(f"--user-data-dir={temp_dir}")

        if chrome_bin:
            options.binary_location = chrome_bin

        service = Service(executable_path=chromedriver_path)

        driver = webdriver.Chrome(service=service, options=options)
        driver.set_page_load_timeout(timeout)
        driver.get(url)

        with suppress(Exception):
            WebDriverWait(driver, min(timeout, 20)).until(
                lambda d: (
                    d.execute_script("return document.readyState") in ("interactive", "complete")
                )
            )

        time.sleep(1)
        html = driver.page_source or ""
        if output_fmt == RenderOutputFormat.HTML:
            return {
                "url": url,
                "content": html,
                "status": 200,
                "message": None,
            }

        trafilatura_output_fmt = (
            "txt" if output_fmt == RenderOutputFormat.TEXT else output_fmt.value
        )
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
            return {
                "url": url,
                "content": None,
                "status": None,
                "message": "No content extracted",
            }

        return {
            "url": url,
            "content": content,
            "status": 200,
            "message": None,
        }
    except Exception as e:
        return {
            "url": url,
            "content": None,
            "status": None,
            "message": str(e),
        }
    finally:
        if driver is not None:
            with suppress(Exception):
                driver.quit()
        shutil.rmtree(temp_dir, ignore_errors=True)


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


def extract_links_from_html(html: str, base_url: str) -> list[str]:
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
