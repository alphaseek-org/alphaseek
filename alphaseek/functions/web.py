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
    query: str,
    max_results: int,
) -> list[dict[str, Any]]:
    from ddgs import DDGS
    from ddgs.exceptions import DDGSException, RatelimitException, TimeoutException

    logger.info(f"[web_search] DDGS fallback: {query} (max_results={max_results})")

    def search_text(backend: str) -> list[dict[str, Any]]:
        with DDGS(timeout=15) as ddgs:
            return list(
                ddgs.text(
                    query=query.strip(),
                    max_results=max_results * 3,
                    safesearch="moderate",
                    backend=backend,
                )
            )

    search_results: list[dict[str, Any]] = []
    backends = ["api", "html", "lite"]

    for backend in backends:
        try:
            search_results = await asyncio.to_thread(search_text, backend)
            if search_results:
                logger.info(
                    f"[web_search] DDGS: got {len(search_results)} results with backend={backend}"
                )
                break
        except RatelimitException:
            logger.warning(f"[web_search] DDGS rate limit exceeded (backend={backend})")
        except TimeoutException:
            logger.warning(f"[web_search] DDGS timeout (backend={backend})")
        except DDGSException as e:
            logger.warning(f"[web_search] DDGS error (backend={backend}): {e}")

    if not search_results:
        logger.warning(f"[web_search] DDGS: no results for: {query}")
        return []

    results: list[dict[str, Any]] = []
    seen: set[str] = set()
    for r in search_results:
        href = r.get("href")
        if not href or href in seen:
            continue
        seen.add(href)
        logger.info(f"[web_search] DDGS result: {href}")
        if _is_search_engine_url(href):
            continue
        results.append(
            {
                "url": href,
                "content": r.get("body", ""),
                "status": 200,
                "message": None,
            }
        )
        if len(results) >= max_results:
            break

    if not results:
        logger.warning(f"[web_search] DDGS: all {len(search_results)} results filtered")
    return results


async def web_search(
    context: AgentSessionContext,
    query: str,
    max_results: int = 5,
) -> list[dict[str, Any]]:
    """Search the web and return page snippets.

    Uses Tavily if TAVILY_API_KEY is set, otherwise falls back to DDGS result bodies.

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
    results: list[dict[str, Any]] = []

    if api_key:
        try:
            results = await _search_tavily(query, max_results, api_key)
            _write_debug_output(query, results)
            return results
        except ImportError:
            logger.warning("[web_search] tavily-python not installed, falling back to DDGS")
        except Exception as e:
            logger.warning(f"[web_search] Tavily failed: {e}, falling back to DDGS")

    try:
        results = await _search_ddgs(query, max_results)
    except ImportError:
        logger.error("[web_search] Neither tavily-python nor ddgs installed")
    except Exception as e:
        logger.error(f"[web_search] Search failed: {e}", exc_info=True)

    _write_debug_output(query, results)
    return results


async def knowledge_search(
    context: AgentSessionContext,
    query: str,
    max_results: int = 5,
) -> list[dict[str, Any]]:
    """Search the RAG cache."""
    if not query or not query.strip():
        return []

    if max_results < 1:
        return []

    if max_results > 10:
        max_results = 10

    config = context.get_config() if context else None
    if config is None:
        try:
            from alphaseek.config import Config

            config = Config.load()
        except Exception as e:
            logger.info(f"[knowledge_search] Config unavailable: {e}")
            return []

    rag_config = config.rag

    try:
        import redis.asyncio as redis

        from webhub.query import QueryManager

        redis_client = redis.from_url(rag_config.redis_url)
        try:
            await QueryManager(redis_client).add_query(query, source="agent")
        finally:
            await redis_client.aclose()
    except Exception as e:
        logger.info(f"[knowledge_search] RAG query enqueue unavailable: {e}")

    cached_results: list[dict[str, Any]] = []
    try:
        from webhub.embedding import EmbeddingService
        from webhub.vector import VectorStore

        embedding_models = config.get_models_by_tags(["embedding"])
        if not config.api_key:
            raise RuntimeError("API key required for RAG embeddings")
        if not embedding_models:
            raise RuntimeError("No embedding model configured")

        embedding_service = EmbeddingService(
            api_key=config.api_key,
            model_config=embedding_models[0],
            base_url=config.base_url,
        )
        vector_store = VectorStore(
            qdrant_url=rag_config.qdrant_url,
            collection_name=rag_config.collection_name,
            vector_size=embedding_service.vector_size,
        )
        try:
            query_embedding = await embedding_service.embed(query, input_type="query")
            documents = await vector_store.search(
                query_embedding=query_embedding,
                limit=max_results,
                score_threshold=rag_config.score_threshold,
            )
        finally:
            await vector_store.close()
            import inspect

            close = getattr(embedding_service, "close", None)
            if close:
                if inspect.iscoroutinefunction(close):
                    await close()
                else:
                    close()

        max_chars = max(1, rag_config.max_return_chars_per_result)
        cached_results = [
            {
                "url": item.get("url", ""),
                "content": (item.get("content") or "")[:max_chars],
                "status": 200,
                "message": None,
                "score": item.get("score"),
            }
            for item in documents
        ]
    except Exception as e:
        logger.info(f"[knowledge_search] RAG search unavailable: {e}")
        return []

    return cached_results


def _write_debug_output(query: str, results: list[dict[str, Any]]) -> None:
    import tempfile
    from datetime import datetime

    debug_dir = os.path.join(tempfile.gettempdir(), "alphaseek_web_search")
    os.makedirs(debug_dir, exist_ok=True)

    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    safe_query = "".join(c if c.isalnum() or c in " -_" else "_" for c in query[:50])
    filename = f"{timestamp}_{safe_query}.json"
    filepath = os.path.join(debug_dir, filename)

    try:
        with open(filepath, "w", encoding="utf-8") as f:
            json.dump({"query": query, "results": results}, f, ensure_ascii=False, indent=2)
        logger.debug(f"[web_search] Debug output written to {filepath}")
    except OSError as e:
        logger.warning(f"[web_search] Failed to write debug output: {e}")
