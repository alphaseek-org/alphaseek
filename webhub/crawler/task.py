from __future__ import annotations

import hashlib
import uuid
from datetime import UTC, datetime
from typing import Any

LINKS_HASH_PREFIX = "webhub:link:"
LINKS_BY_STATUS_PREFIX = "webhub:links:status:"
DEFAULT_LINK_TTL = 86400
STATUS_PENDING = "pending"
STATUS_SKIPPED = "skipped"
STATUS_CRAWLING = "crawling"
STATUS_SAVING = "saving"
STATUS_COMPLETED = "completed"
STATUS_FAILED = "failed"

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
    "--disable-component-extensions-with-background-pages",
    "--disable-default-apps",
    "--disable-features=TranslateUI",
    "--disable-hang-monitor",
    "--disable-ipc-flooding-protection",
    "--disable-popup-blocking",
    "--disable-prompt-on-repost",
    "--disable-sync",
    "--disable-renderer-backgrounding",
    "--force-color-profile=srgb",
    "--metrics-recording-only",
    "--no-first-run",
    "--password-store=basic",
    "--use-mock-keychain",
    "--ignore-certificate-errors",
    "--mute-audio",
]


def _link_key(url: str) -> str:
    url_hash = hashlib.sha256(url.encode()).hexdigest()[:16]
    return f"{LINKS_HASH_PREFIX}{url_hash}"


def _decode_redis_value(value: Any) -> str:
    return value.decode() if isinstance(value, bytes) else str(value)


def _build_content_hash(content: str) -> str:
    return hashlib.sha256(content.encode()).hexdigest()[:16]


def _build_document_id(url: str, chunk_index: int = 0) -> str:
    base = hashlib.sha256(url.encode()).hexdigest()[:32]
    chunk_hex = f"{chunk_index:08x}"
    combined = base[:24] + chunk_hex
    return str(uuid.UUID(combined))


def _split_document_content(content: str, max_chunk_size: int = 1000) -> list[str]:
    if not content:
        return []

    paragraphs = content.split("\n\n")
    chunks: list[str] = []
    current_chunk: list[str] = []
    current_size = 0

    for para in paragraphs:
        para = para.strip()
        if not para:
            continue

        para_size = len(para)
        if current_size + para_size > max_chunk_size and current_chunk:
            chunks.append("\n\n".join(current_chunk))
            current_chunk = []
            current_size = 0

        current_chunk.append(para)
        current_size += para_size

    if current_chunk:
        chunks.append("\n\n".join(current_chunk))

    return chunks if chunks else [content[:max_chunk_size]]


def _extract_links_from_search_engine_page(
    url: str,
    query: str,
    *,
    max_links: int = 20,
    timeout: int = 30,
) -> list[dict[str, str | None]]:
    import logging

    from urllib.parse import parse_qs, unquote, urljoin, urlparse

    from playwright.sync_api import sync_playwright

    from webhub.search import is_search_engine_url

    logger = logging.getLogger(__name__)

    def decode_search_redirect(href: str) -> str:
        parsed = urlparse(href)
        params = parse_qs(parsed.query)
        for key in ("url", "q", "u", "uddg"):
            values = params.get(key)
            if not values:
                continue
            candidate = unquote(values[0])
            if candidate.startswith(("http://", "https://")):
                return candidate
        return href

    try:
        with sync_playwright() as p:
            browser = p.chromium.launch(headless=True, args=BROWSER_ARGS)
            try:
                context = browser.new_context(
                    user_agent=USER_AGENT,
                    viewport={"width": 1440, "height": 1200},
                    ignore_https_errors=True,
                )
                page = context.new_page()
                page.goto(url, timeout=timeout * 1000, wait_until="domcontentloaded")

                try:
                    page.wait_for_load_state("networkidle", timeout=min(timeout, 10) * 1000)
                except TimeoutError:
                    pass  # Expected - page didn't reach network idle within timeout

                html = page.content()
                context.close()
            finally:
                browser.close()

            if not html:
                return []

            from bs4 import BeautifulSoup

            soup = BeautifulSoup(html, "html.parser")
            links: list[dict[str, str | None]] = []

            for anchor in soup.find_all("a", href=True):
                href = anchor["href"]
                if not href or href.startswith(("#", "javascript:", "mailto:", "tel:")):
                    continue

                try:
                    absolute_url = urljoin(url, href)
                    decoded_url = decode_search_redirect(absolute_url)
                    parsed = urlparse(decoded_url)
                    if parsed.scheme in ("http", "https") and not is_search_engine_url(decoded_url):
                        links.append({
                            "url": decoded_url,
                            "query": query,
                            "title": anchor.get_text(strip=True)[:200] if anchor.get_text(strip=True) else None,
                        })
                        if len(links) >= max_links:
                            break
                except ValueError:
                    continue

            return links

    except Exception as e:
        logger.warning(f"Failed to extract links from search engine page {url}: {e}")
        return []


def search_query(
    query: str,
    *,
    max_results: int = 10,
    max_links_per_search_engine: int = 20,
) -> list[dict[str, str | None]]:
    from ddgs import DDGS
    from ddgs.exceptions import DDGSException, RatelimitException, TimeoutException

    from webhub.search import is_search_engine_url

    query = query.strip()
    if not query:
        return []

    backends = ["api", "html", "lite"]
    raw_results: list[dict] = []

    for backend in backends:
        try:
            with DDGS(timeout=15) as ddgs:
                raw_results = list(
                    ddgs.text(
                        query=query,
                        max_results=max_results,
                        safesearch="moderate",
                        backend=backend,
                    )
                )
            if raw_results:
                break
        except (RatelimitException, TimeoutException, DDGSException):
            continue

    if not raw_results:
        return []

    results: list[dict[str, str | None]] = []
    for r in raw_results:
        url = r.get("href", "")
        if not url:
            continue

        if is_search_engine_url(url):
            extracted = _extract_links_from_search_engine_page(
                url, query, max_links=max_links_per_search_engine, timeout=30
            )
            results.extend(extracted)
        else:
            results.append({
                "url": url,
                "query": query,
                "title": r.get("title", ""),
            })

    return results


def _crawl_url(url: str, timeout: int) -> dict[str, str | None]:
    from playwright.sync_api import sync_playwright

    try:
        with sync_playwright() as p:
            browser = p.chromium.launch(headless=True, args=BROWSER_ARGS)
            try:
                context = browser.new_context(
                    user_agent=USER_AGENT,
                    viewport={"width": 1440, "height": 1200},
                    ignore_https_errors=True,
                )
                page = context.new_page()

                page.goto(url, timeout=timeout * 1000, wait_until="domcontentloaded")

                try:
                    page.wait_for_load_state("networkidle", timeout=min(timeout, 10) * 1000)
                except TimeoutError:
                    pass  # Expected - page didn't reach network idle within timeout

                html = page.content()
                context.close()
            finally:
                browser.close()

            if not html:
                return {"content": None, "message": "Empty page content"}

            import trafilatura

            content = trafilatura.extract(
                html,
                output_format="markdown",
                include_comments=False,
                include_tables=True,
                include_links=True,
                no_fallback=False,
                url=url,
            )

            if not content:
                return {"content": None, "message": "No content extracted"}

            return {"content": content, "message": None}

    except Exception as e:
        return {"content": None, "message": str(e)}


class RedisManager:
    def __init__(self, redis_url: str):
        self.redis_url = redis_url
        self._client: Any = None

    def __enter__(self) -> RedisManager:
        import redis

        self._client = redis.Redis.from_url(self.redis_url)
        return self

    def __exit__(self, *args: object) -> None:
        if self._client is not None:
            close_fn = getattr(self._client, "close", None)
            if close_fn:
                close_fn()

    def get_status(self, url: str) -> str | None:
        key = _link_key(url)
        status = self._client.hget(key, "status")
        return _decode_redis_value(status) if status else None

    def set_status(
        self,
        url: str,
        status: str,
        *,
        content_hash: str | None = None,
        chunk_count: int | None = None,
        error: str | None = None,
    ) -> None:
        key = _link_key(url)
        current_status = self._client.hget(key, "status")
        if current_status:
            self._client.srem(
                f"{LINKS_BY_STATUS_PREFIX}{_decode_redis_value(current_status)}",
                url,
            )
        updates: dict[str, str] = {
            "status": status,
            "crawl_time": datetime.now(UTC).isoformat(),
        }
        if content_hash is not None:
            updates["content_hash"] = content_hash
        if chunk_count is not None:
            updates["chunk_count"] = str(chunk_count)
        if error is not None:
            updates["error"] = error
        self._client.hset(key, mapping=updates)
        self._client.expire(key, DEFAULT_LINK_TTL)
        self._client.sadd(f"{LINKS_BY_STATUS_PREFIX}{status}", url)


class EmbeddingService:
    def __init__(self, config: dict[str, Any]):
        self.config = config
        self._client: Any = None

    def __enter__(self) -> EmbeddingService:
        from openai import OpenAI

        kwargs: dict[str, Any] = {"api_key": self.config["api_key"]}
        if self.config.get("base_url"):
            kwargs["base_url"] = self.config["base_url"]
        self._client = OpenAI(**kwargs)
        return self

    def __exit__(self, *args: object) -> None:
        if self._client is not None:
            close_fn = getattr(self._client, "close", None)
            if close_fn:
                close_fn()

    def embed(self, contents: list[str]) -> list[list[float]]:
        if not contents:
            return []

        input_value = contents[0] if len(contents) == 1 else contents
        response = self._client.embeddings.create(
            model=str(self.config["embedding_model"]),
            input=input_value,
        )
        embeddings: list[list[float]] = [[] for _ in contents]
        for fallback_index, item in enumerate(response.data):
            index = getattr(item, "index", fallback_index)
            embeddings[index] = item.embedding
        return embeddings


class QdrantManager:
    def __init__(self, config: dict[str, Any]):
        self.config = config
        self._client: Any = None

    def __enter__(self) -> QdrantManager:
        from qdrant_client import QdrantClient

        self._client = QdrantClient(url=self.config["qdrant_url"])
        return self

    def __exit__(self, *args: object) -> None:
        if self._client is not None:
            close_fn = getattr(self._client, "close", None)
            if close_fn:
                close_fn()

    def ensure_collection(self) -> None:
        from qdrant_client.models import Distance, VectorParams

        collection_name = self.config["collection_name"]
        vector_size = int(self.config["vector_size"])

        collections = self._client.get_collections()
        exists = any(c.name == collection_name for c in collections.collections)
        if exists:
            return

        try:
            self._client.create_collection(
                collection_name=collection_name,
                vectors_config=VectorParams(size=vector_size, distance=Distance.COSINE),
            )
        except Exception:
            collections = self._client.get_collections()
            exists = any(c.name == collection_name for c in collections.collections)
            if not exists:
                raise

    def upsert_chunks(
        self,
        url: str,
        query: str,
        title: str | None,
        chunks: list[str],
        embeddings: list[list[float]],
        content_hash: str,
    ) -> None:
        from qdrant_client.models import FieldCondition, Filter, MatchValue, PointStruct

        collection_name = self.config["collection_name"]
        self.ensure_collection()

        self._client.delete(
            collection_name=collection_name,
            points_selector=Filter(must=[FieldCondition(key="url", match=MatchValue(value=url))]),
        )

        chunk_count = len(chunks)
        points = []
        for chunk_index, (chunk, embedding) in enumerate(zip(chunks, embeddings, strict=True)):
            points.append(
                PointStruct(
                    id=_build_document_id(url, chunk_index=chunk_index),
                    vector=embedding,
                    payload={
                        "url": url,
                        "content": chunk,
                        "query": query,
                        "title": title or "",
                        "content_hash": content_hash,
                        "chunk_hash": _build_content_hash(chunk),
                        "chunk_index": chunk_index,
                        "chunk_count": chunk_count,
                        "crawl_time": datetime.now(UTC).isoformat(),
                    },
                )
            )

        self._client.upsert(collection_name=collection_name, points=points)


def crawl_and_save(
    candidate: dict[str, Any],
    config: dict[str, Any],
    *,
    timeout: int = 30,
) -> dict[str, str | None]:
    url = str(candidate["url"])
    query = str(candidate.get("query") or "")
    title = candidate.get("title")
    if not isinstance(title, str):
        title = None

    def failed(message: str) -> dict[str, str | None]:
        return {
            "url": url,
            "status": STATUS_FAILED,
            "message": message,
            "content_hash": None,
        }

    try:
        with RedisManager(config["redis_url"]) as redis_mgr:
            existing_status = redis_mgr.get_status(url)
            if existing_status in (STATUS_COMPLETED, STATUS_FAILED):
                return {
                    "url": url,
                    "status": STATUS_SKIPPED,
                    "message": f"URL already {existing_status}",
                    "content_hash": None,
                }

            redis_mgr.set_status(url, STATUS_CRAWLING)

            crawl_result = _crawl_url(url, timeout)
            content = crawl_result.get("content")

            if not content:
                error_msg = crawl_result.get("message") or "Empty content"
                redis_mgr.set_status(url, STATUS_FAILED, error=error_msg)
                return failed(error_msg)

            redis_mgr.set_status(url, STATUS_SAVING)

            chunks = _split_document_content(content)

            with EmbeddingService(config) as embedding_svc:
                embeddings = embedding_svc.embed(chunks)

            content_hash = _build_content_hash(content)

            with QdrantManager(config) as qdrant:
                qdrant.upsert_chunks(url, query, title, chunks, embeddings, content_hash)

            redis_mgr.set_status(
                url,
                STATUS_COMPLETED,
                content_hash=content_hash,
                chunk_count=len(chunks),
                error="",
            )

            return {
                "url": url,
                "status": STATUS_COMPLETED,
                "message": None,
                "content_hash": content_hash,
            }

    except Exception as e:
        error_msg = str(e)[:200]
        try:
            with RedisManager(config["redis_url"]) as redis_mgr:
                redis_mgr.set_status(url, STATUS_FAILED, error=error_msg)
        except Exception:
            pass
        return failed(error_msg)
