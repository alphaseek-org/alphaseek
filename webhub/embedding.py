"""Embedding service for webhub - uses alphaseek config for model lookup."""

from __future__ import annotations

import logging
from typing import TYPE_CHECKING, Any, Literal

from webhub.rag import DEFAULT_VECTOR_SIZE, build_embedding_request

if TYPE_CHECKING:
    from alphaseek.models import ModelConfig

logger = logging.getLogger(__name__)


class EmbeddingService:
    def __init__(
        self,
        api_key: str,
        model_config: ModelConfig,
        base_url: str | None = None,
    ):
        self._api_key = api_key
        self._model_config = model_config
        self._base_url = base_url
        self._client: Any = None

    @property
    def vector_size(self) -> int:
        return self._model_config.vector_size or DEFAULT_VECTOR_SIZE

    @property
    def model(self) -> str:
        return self._model_config.model

    def _get_client(self) -> Any:
        if self._client is None:
            try:
                from openai import AsyncOpenAI

                kwargs = {"api_key": self._api_key}
                if self._base_url:
                    kwargs["base_url"] = self._base_url

                self._client = AsyncOpenAI(**kwargs)
                logger.info(f"Initialized embedding client (model: {self.model})")
            except ImportError as e:
                raise ImportError(
                    "openai is required for webhub embeddings. Install with: pip install openai"
                ) from e
        return self._client

    async def embed(
        self, text: str, input_type: Literal["query", "passage"] = "passage"
    ) -> list[float]:
        client = self._get_client()
        kwargs = build_embedding_request(text, self.model, input_type=input_type)

        response = await client.embeddings.create(**kwargs)

        embedding = response.data[0].embedding
        logger.debug(f"Generated embedding ({len(embedding)} dims)")
        return embedding

    async def embed_query(self, text: str) -> list[float]:
        return await self.embed(text, input_type="query")

    async def embed_document(self, text: str) -> list[float]:
        return await self.embed(text, input_type="passage")

    async def embed_batch(
        self, texts: list[str], input_type: Literal["query", "passage"] = "passage"
    ) -> list[list[float]]:
        client = self._get_client()
        kwargs = build_embedding_request(texts, self.model, input_type=input_type)

        response = await client.embeddings.create(**kwargs)

        embeddings: list[list[float]] = [[] for _ in range(len(texts))]
        for item in response.data:
            embeddings[item.index] = item.embedding

        logger.debug(f"Generated {len(embeddings)} embeddings in batch")
        return embeddings

    async def close(self) -> None:
        if self._client is not None:
            close = getattr(self._client, "close", None)
            if close:
                result = close()
                if hasattr(result, "__await__"):
                    await result
            self._client = None
        logger.debug("Closed embedding service")
