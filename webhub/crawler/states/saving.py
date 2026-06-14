from __future__ import annotations

import hashlib
from datetime import UTC, datetime
from typing import Any

from webhub.crawler import (
    DEFAULT_LINK_TTL,
    LINKS_BY_STATUS_PREFIX,
    LINKS_HASH_PREFIX,
    STATUS_COMPLETED,
    STATUS_FAILED,
    LinkState,
)
from webhub.rag import (
    build_content_hash,
    build_document_id,
    build_document_payload,
    build_embedding_request,
    split_document_content,
)


def _decode_redis_value(value: Any) -> str:
    return value.decode() if isinstance(value, bytes) else str(value)


def _link_key(url: str) -> str:
    url_hash = hashlib.sha256(url.encode()).hexdigest()[:16]
    return f"{LINKS_HASH_PREFIX}{url_hash}"


def _set_link_status(
    redis_client: Any,
    url: str,
    status: str,
    *,
    content_hash: str | None = None,
    chunk_count: int | None = None,
    error: str | None = None,
) -> None:
    link_key = _link_key(url)
    current_status = redis_client.hget(link_key, "status")
    if current_status:
        redis_client.srem(
            f"{LINKS_BY_STATUS_PREFIX}{_decode_redis_value(current_status)}",
            url,
        )

    updates = {
        "status": status,
        "crawl_time": datetime.now(UTC).isoformat(),
    }
    if content_hash is not None:
        updates["content_hash"] = content_hash
    if chunk_count is not None:
        updates["chunk_count"] = str(chunk_count)
    if error is not None:
        updates["error"] = error

    redis_client.hset(link_key, mapping=updates)
    redis_client.expire(link_key, DEFAULT_LINK_TTL)
    redis_client.sadd(f"{LINKS_BY_STATUS_PREFIX}{status}", url)


def _build_embeddings(contents: list[str], config: dict[str, Any]) -> list[list[float]]:
    from openai import OpenAI

    if not contents:
        return []

    kwargs = {"api_key": config["api_key"]}
    if config.get("base_url"):
        kwargs["base_url"] = config["base_url"]

    client = OpenAI(**kwargs)
    try:
        input_value: str | list[str]
        input_value = contents[0] if len(contents) == 1 else contents
        request = build_embedding_request(
            input_value,
            str(config["embedding_model"]),
            input_type="passage",
        )
        response = client.embeddings.create(**request)
        embeddings: list[list[float]] = [[] for _ in contents]
        for fallback_index, item in enumerate(response.data):
            index = getattr(item, "index", fallback_index)
            embeddings[index] = item.embedding
        return embeddings
    finally:
        close = getattr(client, "close", None)
        if close:
            close()


def _ensure_collection(qdrant_client: Any, collection_name: str, vector_size: int) -> None:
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


def _upsert_document_chunks(
    *,
    url: str,
    query: str,
    title: str | None,
    chunks: list[str],
    embeddings: list[list[float]],
    content_hash: str,
    config: dict[str, Any],
) -> None:
    from qdrant_client import QdrantClient
    from qdrant_client.models import FieldCondition, Filter, MatchValue, PointStruct

    client = QdrantClient(url=config["qdrant_url"])
    try:
        collection_name = config["collection_name"]
        _ensure_collection(client, collection_name, int(config["vector_size"]))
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
                    payload=build_document_payload(
                        url=url,
                        content=chunk,
                        query=query,
                        title=title,
                        content_hash=content_hash,
                        chunk_hash=build_content_hash(chunk),
                        chunk_index=chunk_index,
                        chunk_count=chunk_count,
                    ),
                )
            )

        client.upsert(
            collection_name=collection_name,
            points=points,
        )
    finally:
        close = getattr(client, "close", None)
        if close:
            close()


def _save_content(state: SavingLinkState) -> tuple[str, int]:
    if state.handler is None:
        raise RuntimeError("Link state has no save handler")
    if state.content is None:
        raise RuntimeError("No crawled content to save")

    chunks = split_document_content(state.content)
    embeddings = _build_embeddings(chunks, state.handler.config)
    content_hash = build_content_hash(state.content)
    _upsert_document_chunks(
        url=state.url,
        query=state.query,
        title=state.handler.title,
        chunks=chunks,
        embeddings=embeddings,
        content_hash=content_hash,
        config=state.handler.config,
    )
    return content_hash, len(chunks)


class SavingLinkState(LinkState):
    @classmethod
    def from_state(cls, state: LinkState, content: str) -> SavingLinkState:
        return cls(
            redis_client=state.redis_client,
            url=state.url,
            query=state.query,
            handler=state.handler,
            content=content,
        )

    def execute(self) -> LinkState:
        from webhub.crawler.states.completed import CompletedLinkState
        from webhub.crawler.states.failed import FailedLinkState

        try:
            content_hash, chunk_count = _save_content(self)
            _set_link_status(
                self.redis_client,
                self.url,
                STATUS_COMPLETED,
                content_hash=content_hash,
                chunk_count=chunk_count,
                error="",
            )
            return CompletedLinkState.from_state(self, content_hash)
        except Exception as e:
            error = str(e)[:200]
            _set_link_status(self.redis_client, self.url, STATUS_FAILED, error=error)
            return FailedLinkState.from_state(self, error)


def build_saving_state(state: LinkState, content: str) -> SavingLinkState:
    return SavingLinkState.from_state(state, content)
