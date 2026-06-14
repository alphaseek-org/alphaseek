"""Vector store for webhub - manages embeddings in Qdrant."""

from __future__ import annotations

import logging
from typing import Any

from webhub.rag import DEFAULT_VECTOR_SIZE, build_document_id, build_document_payload

logger = logging.getLogger(__name__)


class VectorStore:
    """Manages vector storage and semantic search in Qdrant.

    Qdrant document schema:
    {
        "id": "uuid",
        "vector": [0.1, 0.2, ...],
        "payload": {
            "url": "https://example.com/article",
            "content": "Article text...",
            "title": "Article Title",
            "crawl_time": "2024-01-15T10:30:00Z",
            "query": "search query"
        }
    }
    """

    def __init__(
        self,
        qdrant_url: str,
        collection_name: str,
        vector_size: int = DEFAULT_VECTOR_SIZE,
    ):
        self._qdrant_url = qdrant_url
        self._collection_name = collection_name
        self._vector_size = vector_size
        self._client: Any = None

    async def _get_client(self) -> Any:
        if self._client is None:
            try:
                from qdrant_client import AsyncQdrantClient

                self._client = AsyncQdrantClient(url=self._qdrant_url)
                logger.info(f"Connected to Qdrant at {self._qdrant_url}")
            except ImportError as e:
                raise ImportError(
                    "qdrant-client is required for webhub vector storage. "
                    "Install with: pip install qdrant-client"
                ) from e
        return self._client

    async def ensure_collection(self) -> None:
        from qdrant_client.models import Distance, VectorParams

        client = await self._get_client()

        collections = await client.get_collections()
        exists = any(c.name == self._collection_name for c in collections.collections)

        if not exists:
            await client.create_collection(
                collection_name=self._collection_name,
                vectors_config=VectorParams(
                    size=self._vector_size,
                    distance=Distance.COSINE,
                ),
            )
            logger.info(f"Created Qdrant collection: {self._collection_name}")
        else:
            logger.debug(f"Collection already exists: {self._collection_name}")

    async def upsert(
        self,
        url: str,
        content: str,
        embedding: list[float],
        query: str,
        title: str | None = None,
        content_hash: str | None = None,
    ) -> str:
        from qdrant_client.models import PointStruct

        client = await self._get_client()

        doc_id = build_document_id(url)

        point = PointStruct(
            id=doc_id,
            vector=embedding,
            payload=build_document_payload(
                url=url,
                content=content,
                query=query,
                title=title,
                content_hash=content_hash,
            ),
        )

        await client.upsert(
            collection_name=self._collection_name,
            points=[point],
        )

        logger.debug(f"Upserted document: {url[:80]}...")
        return doc_id

    async def search(
        self,
        query_embedding: list[float],
        limit: int = 5,
        score_threshold: float = 0.7,
    ) -> list[dict[str, Any]]:
        client = await self._get_client()

        if hasattr(client, "query_points"):
            query_response = await client.query_points(
                collection_name=self._collection_name,
                query=query_embedding,
                limit=limit,
                score_threshold=score_threshold,
            )
            results = query_response.points
        else:
            results = await client.search(
                collection_name=self._collection_name,
                query_vector=query_embedding,
                limit=limit,
                score_threshold=score_threshold,
            )

        documents = []
        for result in results:
            doc = {
                "id": result.id,
                "score": result.score,
                "url": result.payload.get("url", ""),
                "content": result.payload.get("content", ""),
                "title": result.payload.get("title", ""),
                "query": result.payload.get("query", ""),
                "crawl_time": result.payload.get("crawl_time", ""),
            }
            documents.append(doc)

        logger.debug(f"Search returned {len(documents)} results")
        return documents

    async def get_by_url(self, url: str) -> dict[str, Any] | None:
        from qdrant_client.models import FieldCondition, Filter, MatchValue

        client = await self._get_client()
        points, _ = await client.scroll(
            collection_name=self._collection_name,
            scroll_filter=Filter(must=[FieldCondition(key="url", match=MatchValue(value=url))]),
            limit=1,
            with_payload=True,
            with_vectors=False,
        )

        if not points:
            return None

        point = points[0]
        return {
            "id": point.id,
            "url": point.payload.get("url", ""),
            "content": point.payload.get("content", ""),
            "title": point.payload.get("title", ""),
            "query": point.payload.get("query", ""),
            "crawl_time": point.payload.get("crawl_time", ""),
        }

    async def delete_by_url(self, url: str) -> bool:
        from qdrant_client.models import FieldCondition, Filter, MatchValue

        client = await self._get_client()

        await client.delete(
            collection_name=self._collection_name,
            points_selector=Filter(must=[FieldCondition(key="url", match=MatchValue(value=url))]),
        )

        logger.debug(f"Deleted document: {url[:80]}...")
        return True

    async def get_stats(self) -> dict[str, Any]:
        client = await self._get_client()

        try:
            info = await client.get_collection(self._collection_name)
            return {
                "collection_name": self._collection_name,
                "vectors_count": info.vectors_count,
                "points_count": info.points_count,
                "status": info.status.value if info.status else "unknown",
            }
        except Exception as e:
            logger.warning(f"Failed to get collection stats: {e}")
            return {
                "collection_name": self._collection_name,
                "error": str(e),
            }

    async def close(self) -> None:
        if self._client is not None:
            await self._client.close()
            self._client = None
            logger.debug("Closed Qdrant connection")
