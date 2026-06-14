"""Query simplification using LLM to deduplicate and optimize search queries."""

from __future__ import annotations

import json
import logging
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from alphaseek.models import ModelConfig

logger = logging.getLogger(__name__)

SIMPLIFY_SYSTEM_PROMPT = """You are a search query optimizer. Your task is to:
1. Simplify verbose queries into concise search terms
2. Identify semantically similar queries and merge them
3. Remove redundant or duplicate queries

Rules:
- Keep queries focused on the core search intent
- Preserve important keywords, dates, and specific terms
- Remove filler words and unnecessary context
- Merge queries that would return the same search results
- Output valid JSON only"""

SIMPLIFY_USER_PROMPT = """Given these search queries, simplify and deduplicate them.

Input queries:
{queries}

Return a JSON object with:
- "simplified": list of unique, optimized search queries
- "mapping": object mapping each original query to its simplified version

Example output:
{{
  "simplified": ["China GDP Q1 2026", "PBOC monetary policy 2026"],
  "mapping": {{
    "What is the GDP growth rate of China in Q1 2026?": "China GDP Q1 2026",
    "China's economic growth first quarter 2026": "China GDP Q1 2026"
  }}
}}

Return ONLY valid JSON, no markdown or explanation."""


class QuerySimplifier:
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

    def _get_client(self) -> Any:
        if self._client is None:
            try:
                from openai import AsyncOpenAI

                kwargs = {"api_key": self._api_key}
                if self._base_url:
                    kwargs["base_url"] = self._base_url

                self._client = AsyncOpenAI(**kwargs)
                logger.info(f"Initialized query simplifier (model: {self._model_config.model})")
            except ImportError as e:
                raise ImportError(
                    "openai is required for query simplification. Install with: pip install openai"
                ) from e
        return self._client

    async def simplify_queries(
        self,
        queries: list[str],
        *,
        max_queries_per_batch: int = 50,
    ) -> tuple[list[str], dict[str, str]]:
        """Simplify and deduplicate queries using LLM.

        Args:
            queries: List of search queries to process
            max_queries_per_batch: Maximum queries to process in one LLM call

        Returns:
            Tuple of (simplified_queries, original_to_simplified_mapping)
        """
        if not queries:
            return [], {}

        if len(queries) <= 2:
            return queries, {q: q for q in queries}

        all_simplified: list[str] = []
        all_mapping: dict[str, str] = {}

        for i in range(0, len(queries), max_queries_per_batch):
            batch = queries[i : i + max_queries_per_batch]
            try:
                simplified, mapping = await self._simplify_batch(batch)
                all_simplified.extend(simplified)
                all_mapping.update(mapping)
            except Exception as e:
                logger.warning(f"Failed to simplify query batch: {e}")
                all_simplified.extend(batch)
                all_mapping.update({q: q for q in batch})

        seen: set[str] = set()
        unique_simplified = []
        for q in all_simplified:
            if q not in seen:
                seen.add(q)
                unique_simplified.append(q)

        return unique_simplified, all_mapping

    async def _simplify_batch(
        self, queries: list[str]
    ) -> tuple[list[str], dict[str, str]]:
        client = self._get_client()

        queries_text = "\n".join(f"- {q}" for q in queries)
        user_prompt = SIMPLIFY_USER_PROMPT.format(queries=queries_text)

        response = await client.chat.completions.create(
            model=self._model_config.model,
            messages=[
                {"role": "system", "content": SIMPLIFY_SYSTEM_PROMPT},
                {"role": "user", "content": user_prompt},
            ],
            temperature=0.3,
            max_tokens=2000,
        )

        content = response.choices[0].message.content or "{}"
        content = content.strip()
        if content.startswith("```"):
            content = content.split("\n", 1)[1] if "\n" in content else content[3:]
            if content.endswith("```"):
                content = content[:-3]
            content = content.strip()

        try:
            result = json.loads(content)
        except json.JSONDecodeError as e:
            logger.warning(f"Failed to parse LLM response as JSON: {e}")
            return queries, {q: q for q in queries}

        simplified = result.get("simplified", queries)
        mapping = result.get("mapping", {q: q for q in queries})

        for q in queries:
            if q not in mapping:
                mapping[q] = q

        logger.info(
            f"Simplified {len(queries)} queries to {len(simplified)} unique queries"
        )

        return simplified, mapping

    async def close(self) -> None:
        if self._client is not None:
            close = getattr(self._client, "close", None)
            if close:
                result = close()
                if hasattr(result, "__await__"):
                    await result
            self._client = None
        logger.debug("Closed query simplifier")
