"""Shared RAG request and document builders for Webhub."""

from __future__ import annotations

import hashlib
import uuid
from datetime import UTC, datetime
from typing import Any, Literal

MAX_EMBEDDING_CHARS = 30000
DEFAULT_VECTOR_SIZE = 1024


def truncate_for_embedding(text: str) -> str:
    return text[:MAX_EMBEDDING_CHARS]


def split_document_content(
    content: str,
    *,
    max_chars: int = MAX_EMBEDDING_CHARS,
) -> list[str]:
    """Split content into embedding-sized chunks without dropping characters."""
    if max_chars < 1:
        raise ValueError("max_chars must be positive")
    if not content:
        return [""]
    if len(content) <= max_chars:
        return [content]

    chunks: list[str] = []
    start = 0
    min_soft_split = max(1, max_chars // 2)
    separators = ("\n\n", "\n", ". ", " ")

    while start < len(content):
        hard_end = min(start + max_chars, len(content))
        split_at = hard_end

        if hard_end < len(content):
            for separator in separators:
                candidate = content.rfind(separator, start, hard_end)
                separator_end = candidate + len(separator)
                if (
                    candidate != -1
                    and separator_end <= hard_end
                    and separator_end - start >= min_soft_split
                ):
                    split_at = separator_end
                    break

        chunks.append(content[start:split_at])
        start = split_at

    return chunks


def build_embedding_request(
    input_value: str | list[str],
    model: str,
    *,
    input_type: Literal["query", "passage"] = "passage",
) -> dict[str, Any]:
    if isinstance(input_value, list):
        request_input: str | list[str] = [truncate_for_embedding(text) for text in input_value]
    else:
        request_input = truncate_for_embedding(input_value)

    request: dict[str, Any] = {
        "input": request_input,
        "model": model,
    }

    if model.startswith(("nvidia/", "baai/")):
        request["extra_body"] = {"input_type": input_type, "truncate": "END"}

    return request


def build_content_hash(content: str) -> str:
    return hashlib.sha256(content.encode()).hexdigest()


def build_document_id(url: str, *, chunk_index: int | None = None) -> str:
    if chunk_index is None:
        return str(uuid.uuid5(uuid.NAMESPACE_URL, url))
    return str(uuid.uuid5(uuid.NAMESPACE_URL, f"{url}#chunk={chunk_index}"))


def build_document_payload(
    *,
    url: str,
    content: str,
    query: str,
    title: str | None = None,
    content_hash: str | None = None,
    chunk_hash: str | None = None,
    chunk_index: int | None = None,
    chunk_count: int | None = None,
    crawl_time: str | None = None,
) -> dict[str, Any]:
    payload: dict[str, Any] = {
        "url": url,
        "content": content,
        "title": title or "",
        "query": query,
        "crawl_time": crawl_time or datetime.now(UTC).isoformat(),
    }
    if content_hash is not None:
        payload["content_hash"] = content_hash
    if chunk_hash is not None:
        payload["chunk_hash"] = chunk_hash
    if chunk_index is not None:
        payload["chunk_index"] = chunk_index
    if chunk_count is not None:
        payload["chunk_count"] = chunk_count
    return payload
