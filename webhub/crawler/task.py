"""
Self-contained crawl task for Flame executor using Playwright.

This module contains a standalone task function that can be serialized by cloudpickle
and executed on Flame executors without requiring the webhub package to be installed.
"""

from __future__ import annotations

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


def crawl_and_save(
    candidate: dict,
    config: dict,
    *,
    headless: bool = True,
    timeout: int = 30,
) -> dict:
    """
    Self-contained crawl task using Playwright.
    
    Designed to be serialized by cloudpickle and executed on Flame executors.
    """
    import asyncio
    import hashlib
    from datetime import UTC, datetime
    from typing import Any

    url = str(candidate["url"])
    query = str(candidate.get("query") or "")
    title = candidate.get("title")
    if not isinstance(title, str):
        title = None

    def failed(message: str) -> dict:
        return {
            "url": url,
            "status": STATUS_FAILED,
            "message": message,
            "content_hash": None,
        }

    def link_key(u: str) -> str:
        url_hash = hashlib.sha256(u.encode()).hexdigest()[:16]
        return f"{LINKS_HASH_PREFIX}{url_hash}"

    def decode_redis_value(value: Any) -> str:
        return value.decode() if isinstance(value, bytes) else str(value)

    def set_link_status(
        redis_client: Any,
        u: str,
        status: str,
        *,
        content_hash: str | None = None,
        chunk_count: int | None = None,
        error: str | None = None,
    ) -> None:
        key = link_key(u)
        current_status = redis_client.hget(key, "status")
        if current_status:
            redis_client.srem(
                f"{LINKS_BY_STATUS_PREFIX}{decode_redis_value(current_status)}",
                u,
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
        redis_client.hset(key, mapping=updates)
        redis_client.expire(key, DEFAULT_LINK_TTL)
        redis_client.sadd(f"{LINKS_BY_STATUS_PREFIX}{status}", u)

    async def render_with_playwright() -> dict:
        from playwright.async_api import async_playwright

        try:
            async with async_playwright() as p:
                browser = await p.chromium.launch(
                    headless=headless,
                    args=BROWSER_ARGS,
                )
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

    def build_content_hash(content: str) -> str:
        return hashlib.sha256(content.encode()).hexdigest()[:16]

    def build_document_id(u: str, chunk_index: int = 0) -> str:
        import uuid
        base = hashlib.sha256(u.encode()).hexdigest()[:32]
        chunk_hex = f"{chunk_index:08x}"
        combined = base[:24] + chunk_hex
        return str(uuid.UUID(combined))

    def split_document_content(content: str, max_chunk_size: int = 1000) -> list[str]:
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

    def build_embeddings(contents: list[str]) -> list[list[float]]:
        from openai import OpenAI

        if not contents:
            return []

        kwargs: dict[str, Any] = {"api_key": config["api_key"]}
        if config.get("base_url"):
            kwargs["base_url"] = config["base_url"]

        client = OpenAI(**kwargs)
        try:
            input_value = contents[0] if len(contents) == 1 else contents
            response = client.embeddings.create(
                model=str(config["embedding_model"]),
                input=input_value,
            )
            embeddings: list[list[float]] = [[] for _ in contents]
            for fallback_index, item in enumerate(response.data):
                index = getattr(item, "index", fallback_index)
                embeddings[index] = item.embedding
            return embeddings
        finally:
            close_fn = getattr(client, "close", None)
            if close_fn:
                close_fn()

    def ensure_collection(qdrant_client: Any, collection_name: str, vector_size: int) -> None:
        from qdrant_client.models import Distance, VectorParams

        collections = qdrant_client.get_collections()
        exists = any(c.name == collection_name for c in collections.collections)
        if exists:
            return

        try:
            qdrant_client.create_collection(
                collection_name=collection_name,
                vectors_config=VectorParams(size=vector_size, distance=Distance.COSINE),
            )
        except Exception:
            collections = qdrant_client.get_collections()
            exists = any(c.name == collection_name for c in collections.collections)
            if not exists:
                raise

    def upsert_document_chunks(
        chunks: list[str],
        embeddings: list[list[float]],
        content_hash: str,
    ) -> None:
        from qdrant_client import QdrantClient
        from qdrant_client.models import FieldCondition, Filter, MatchValue, PointStruct

        client = QdrantClient(url=config["qdrant_url"])
        try:
            collection_name = config["collection_name"]
            ensure_collection(client, collection_name, int(config["vector_size"]))
            chunk_count = len(chunks)

            client.delete(
                collection_name=collection_name,
                points_selector=Filter(must=[FieldCondition(key="url", match=MatchValue(value=url))]),
            )

            points = []
            for chunk_index, (chunk, embedding) in enumerate(zip(chunks, embeddings, strict=True)):
                points.append(
                    PointStruct(
                        id=build_document_id(url, chunk_index=chunk_index),
                        vector=embedding,
                        payload={
                            "url": url,
                            "content": chunk,
                            "query": query,
                            "title": title or "",
                            "content_hash": content_hash,
                            "chunk_hash": build_content_hash(chunk),
                            "chunk_index": chunk_index,
                            "chunk_count": chunk_count,
                            "crawl_time": datetime.now(UTC).isoformat(),
                        },
                    )
                )

            client.upsert(collection_name=collection_name, points=points)
        finally:
            close_fn = getattr(client, "close", None)
            if close_fn:
                close_fn()

    def run_async(coro):
        try:
            loop = asyncio.get_running_loop()
        except RuntimeError:
            loop = None
        
        if loop is not None:
            import concurrent.futures
            with concurrent.futures.ThreadPoolExecutor() as pool:
                future = pool.submit(asyncio.run, coro)
                return future.result()
        else:
            return asyncio.run(coro)

    import redis as redis_module

    redis_client = None
    try:
        redis_client = redis_module.Redis.from_url(config["redis_url"])

        key = link_key(url)
        existing_status = redis_client.hget(key, "status")
        if existing_status:
            status_str = decode_redis_value(existing_status)
            if status_str in (STATUS_COMPLETED, STATUS_FAILED):
                return {
                    "url": url,
                    "status": STATUS_SKIPPED,
                    "message": f"URL already {status_str}",
                    "content_hash": None,
                }

        set_link_status(redis_client, url, STATUS_CRAWLING)

        render_result = run_async(render_with_playwright())
        content = render_result.get("content")

        if not content:
            error_msg = render_result.get("message") or "Empty content"
            set_link_status(redis_client, url, STATUS_FAILED, error=error_msg)
            return failed(error_msg)

        set_link_status(redis_client, url, STATUS_SAVING)

        chunks = split_document_content(content)
        embeddings = build_embeddings(chunks)
        content_hash = build_content_hash(content)
        upsert_document_chunks(chunks, embeddings, content_hash)

        set_link_status(
            redis_client,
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
        if redis_client:
            try:
                set_link_status(redis_client, url, STATUS_FAILED, error=error_msg)
            except Exception:
                pass
        return failed(error_msg)

    finally:
        if redis_client is not None:
            close_fn = getattr(redis_client, "close", None)
            if close_fn:
                close_fn()
