"""Fetch one web page and turn it into markdown. Pure logic, run by the crawler service on an executor.

The URLs come from a model, so every request is checked first: http(s) only, and every address the host
resolves to must be public (no loopback, private, link-local, or metadata addresses). Redirects are
followed by hand and each hop is checked. Residual risk: the name is resolved again when the
connection is made, so also restrict the executors' network egress.

HTML and XML are read with trafilatura, which keeps the main content as markdown (navigation, headers,
footers, and sidebars are dropped) and falls back to markitdown for a page it finds too little in.
Everything else it cannot read (PDF, Office files, CSV, JSON, plain text) goes to markitdown. The
title, description, and heading outline come from the HTML itself. The download is capped, and
the output is trimmed so one result stays under Flame's task output limit.
"""

import ipaddress
import json
import socket
import time
from urllib.parse import urljoin, urlparse

MAX_REDIRECTS = 5
HTML_TYPES = ("text/html", "application/xhtml+xml")
XML_TYPES = ("application/xml", "text/xml")
# Types markitdown reads, by the file extension it needs.
MARKITDOWN_TYPES = {
    "application/pdf": ".pdf",
    "text/plain": ".txt",
    "text/markdown": ".md",
    "text/csv": ".csv",
    "application/json": ".json",
    "application/rtf": ".rtf",
    "application/msword": ".doc",
    "application/vnd.openxmlformats-officedocument.wordprocessingml.document": ".docx",
    "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet": ".xlsx",
    "application/vnd.openxmlformats-officedocument.presentationml.presentation": ".pptx",
}
DROP_TAGS = ("script", "style", "noscript", "template", "svg", "iframe", "canvas", "form")
OUTPUT_LIMIT_BYTES = 100_000  # Flame limits a task's output to 128 KB
MIN_MAIN_CHARS = 200  # less than this from trafilatura means it found no article; use markitdown
OUTLINE_LIMIT = 60
NAVIGATION_HEADINGS = frozenset({"contents", "table of contents", "navigation menu", "menu", "toc"})
USER_AGENT = "AlphaSeek Crawler/1.0 (+https://github.com/alphaseek-org)"


class Blocked(ValueError):
    """The URL is not allowed to be fetched."""


def check_url(url: str, resolver=socket.getaddrinfo, allow_private: bool = False) -> None:
    parts = urlparse(url)
    if parts.scheme not in ("http", "https") or not parts.hostname:
        raise Blocked("only http and https URLs with a host are allowed")
    if parts.username or parts.password:
        raise Blocked("URLs with credentials are not allowed")
    if allow_private:
        return
    try:
        addresses = {
            info[4][0] for info in resolver(parts.hostname, parts.port or (443 if parts.scheme == "https" else 80))
        }
    except OSError as error:
        raise Blocked(f"cannot resolve {parts.hostname}: {error}") from error
    for address in addresses:
        if not ipaddress.ip_address(address.split("%")[0]).is_global:
            raise Blocked(f"{parts.hostname} resolves to a non-public address")


def analyze_html(raw: bytes) -> dict:
    """Title, description, heading outline, and the cleaned HTML (scripts, styles, and the like removed)."""
    from bs4 import BeautifulSoup

    soup = BeautifulSoup(raw, "html.parser")
    title = soup.title.get_text(" ", strip=True) if soup.title else ""
    description = ""
    for attrs in ({"name": "description"}, {"property": "og:description"}, {"name": "twitter:description"}):
        tag = soup.find("meta", attrs=attrs)
        if tag and tag.get("content", "").strip():
            description = " ".join(tag["content"].split())
            break
    outline = []
    for heading in soup.find_all(["h1", "h2", "h3", "h4"]):
        text = heading.get_text(" ", strip=True)
        if text and text.lower() not in NAVIGATION_HEADINGS and len(outline) < OUTLINE_LIMIT:
            outline.append({"level": int(heading.name[1]), "text": text[:200]})
    for tag in soup(DROP_TAGS):
        tag.decompose()
    return {"html": str(soup), "title": title, "description": description, "outline": outline}


def extract_main(markup: str) -> str:
    """The main content as markdown (trafilatura), or "" when it finds too little."""
    try:
        import trafilatura

        text = (
            trafilatura.extract(
                markup, output_format="markdown", include_tables=True, include_links=False, favor_recall=True
            )
            or ""
        )
    except Exception:  # extraction is best effort; the caller falls back to markitdown
        return ""
    return text.strip() if len(text.strip()) >= MIN_MAIN_CHARS else ""


def to_markdown(data: bytes, extension: str) -> str:
    import io

    from markitdown import MarkItDown

    return MarkItDown().convert_stream(io.BytesIO(data), file_extension=extension).text_content


def fit(result: dict, limit: int = OUTPUT_LIMIT_BYTES) -> dict:
    """Trim the outline, then the content, until the JSON form fits `limit` bytes."""

    def size() -> int:
        return len(json.dumps(result, ensure_ascii=False).encode())

    if size() > limit:
        result["outline"] = result.get("outline", [])[:30]
    while size() > limit and result["content"]:
        excess = size() - limit
        result["content"] = result["content"][: max(0, len(result["content"]) - max(excess // 3, 200))]
        result["truncated"] = True
    result["chars"] = len(result["content"])
    return result


def fetch_page(
    url: str,
    *,
    max_chars: int = 30_000,
    max_bytes: int = 10_000_000,
    timeout: float = 20.0,
    session=None,
    resolver=socket.getaddrinfo,
    allow_private: bool = False,
) -> dict:
    import requests

    session = session or requests.Session()
    started, current = time.time(), url
    for _ in range(MAX_REDIRECTS + 1):
        check_url(current, resolver, allow_private)
        response = session.get(
            current,
            headers={"User-Agent": USER_AGENT, "Accept": "text/html,*/*;q=0.8"},
            timeout=timeout,
            allow_redirects=False,
            stream=True,
        )
        if response.is_redirect and response.headers.get("location"):
            current = urljoin(current, response.headers["location"])
            response.close()
            continue
        break
    else:
        raise Blocked(f"more than {MAX_REDIRECTS} redirects")

    with response:
        response.raise_for_status()
        kind = response.headers.get("content-type", "").split(";")[0].strip().lower()
        raw, truncated_download = b"", False
        for chunk in response.iter_content(65536):
            raw += chunk
            if len(raw) > max_bytes:
                raw, truncated_download = raw[:max_bytes], True
                break

    title = description = ""
    outline: list[dict] = []
    is_html = kind in HTML_TYPES or (not kind and raw[:15].lower().startswith((b"<!doctype", b"<html")))
    if is_html or kind in XML_TYPES or kind.endswith("+xml"):
        page = analyze_html(raw)
        content, extraction = extract_main(page["html"]), "trafilatura"
        if not content:
            content, extraction = to_markdown(page["html"].encode(), ".html" if is_html else ".xml"), "markitdown"
        if is_html:
            title, description, outline = page["title"], page["description"], page["outline"]
    elif kind in MARKITDOWN_TYPES:
        content, extraction = to_markdown(raw, MARKITDOWN_TYPES[kind]), "markitdown"
    else:
        raise ValueError(f"unsupported content type {kind or 'unknown'!r}")

    content = content.strip()
    truncated = truncated_download or len(content) > max_chars
    result = {
        "url": url,
        "final_url": current,
        "status": response.status_code,
        "content_type": kind,
        "title": title,
        "description": description,
        "outline": outline,
        "extraction": extraction,
        "content": content[:max_chars],
        "truncated": truncated,
        "fetched_seconds": round(time.time() - started, 2),
    }
    return fit(result)
