"""Query simplification using LLM to deduplicate and optimize search queries."""

from __future__ import annotations

import json
import logging
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from alphaseek.models import ModelConfig

logger = logging.getLogger(__name__)

SIMPLIFY_SYSTEM_PROMPT = """You are a search query deduplication expert. Your PRIMARY goal is to AGGRESSIVELY reduce the number of queries by merging similar ones.

CRITICAL RULES:
1. MERGE queries about the same topic even if wording differs
2. MERGE queries about the same country/market/index into ONE query
3. MERGE queries about the same time period (Q1 2026, first quarter 2026, etc.)
4. SIMPLIFY to short, keyword-focused search terms (5-10 words max)
5. REMOVE all filler words, questions formats, verbose phrasing
6. If 5 queries are about "China economy 2026", output ONLY ONE: "China economy 2026"

Example transformations:
- "What is China's GDP growth rate in Q1 2026?" → "China GDP Q1 2026"
- "How is the Chinese economy performing in early 2026?" → "China GDP Q1 2026" (SAME as above!)
- "China economic growth first quarter" → "China GDP Q1 2026" (SAME as above!)

Your output MUST have FEWER queries than input. If you return the same count, you have FAILED."""

SIMPLIFY_USER_PROMPT = """DEDUPLICATE these {count} queries into as FEW as possible:

{queries}

Rules:
- Output should have SIGNIFICANTLY fewer queries than input
- Merge ALL variations of the same topic
- Use short keyword format (5-10 words)

Return JSON:
{{"simplified": ["query1", "query2", ...], "mapping": {{"original": "simplified", ...}}}}

JSON only, no explanation:"""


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
    ) -> tuple[list[str], dict[str, str]]:
        """Simplify and deduplicate queries using LLM.

        Args:
            queries: List of search queries to process

        Returns:
            Tuple of (simplified_queries, original_to_simplified_mapping)
        """
        if not queries:
            return [], {}

        if len(queries) <= 2:
            return queries, {q: q for q in queries}

        try:
            simplified, mapping = await self._simplify_batch(queries)
            return simplified, mapping
        except Exception as e:
            logger.warning(f"Failed to simplify queries: {e}")
            return queries, {q: q for q in queries}

    async def _simplify_batch(
        self, queries: list[str]
    ) -> tuple[list[str], dict[str, str]]:
        client = self._get_client()

        queries_text = "\n".join(f"- {q}" for q in queries)
        user_prompt = SIMPLIFY_USER_PROMPT.format(count=len(queries), queries=queries_text)

        response = await client.chat.completions.create(
            model=self._model_config.model,
            messages=[
                {"role": "system", "content": SIMPLIFY_SYSTEM_PROMPT},
                {"role": "user", "content": user_prompt},
            ],
            temperature=0.1,
            max_tokens=8000,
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
