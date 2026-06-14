"""Tests for web search functions."""

from unittest.mock import AsyncMock, MagicMock, patch

from alphaseek.config import Config
from alphaseek.functions.web import (
    _is_search_engine_url,
    knowledge_search,
    web_search,
)
from alphaseek.models import AgentSessionContext, ModelConfig


def _context(session_id: str | None = None) -> AgentSessionContext:
    config = Config()
    config.filesystem_base_path = "."
    return AgentSessionContext(config=config, session_id=session_id)


class TestSearchEngineDetection:
    def test_detects_google(self):
        assert _is_search_engine_url("https://google.com/search?q=test")
        assert _is_search_engine_url("https://www.google.com/search?q=test")

    def test_detects_bing(self):
        assert _is_search_engine_url("https://bing.com/search?q=test")
        assert _is_search_engine_url("https://www.bing.com/search?q=test")

    def test_detects_other_engines(self):
        assert _is_search_engine_url("https://duckduckgo.com/?q=test")
        assert _is_search_engine_url("https://search.yahoo.com/search?p=test")
        assert _is_search_engine_url("https://yandex.com/search/?text=test")

    def test_rejects_regular_urls(self):
        assert not _is_search_engine_url("https://example.com")
        assert not _is_search_engine_url("https://github.com/search")
        assert not _is_search_engine_url("https://stackoverflow.com/questions")


class TestWebSearch:
    async def test_web_search_rejects_empty_query(self):
        result = await web_search(_context(), "")
        assert result == []

    async def test_web_search_rejects_whitespace_query(self):
        result = await web_search(_context(), "   ")
        assert result == []

    async def test_web_search_rejects_zero_max_results(self):
        result = await web_search(_context(), "test query", max_results=0)
        assert result == []

    async def test_web_search_fallback_to_ddgs_when_no_api_key(self):
        mock_ddgs = MagicMock()
        mock_ddgs.__enter__ = MagicMock(return_value=mock_ddgs)
        mock_ddgs.__exit__ = MagicMock(return_value=False)
        mock_ddgs.text.return_value = [
            {"title": "Test", "href": "https://example.com", "body": "Test"},
        ]

        expected = [
            {"url": "https://example.com", "status": 200, "content": "Test", "message": None}
        ]

        with (
            patch.dict("os.environ", {}, clear=True),
            patch("ddgs.DDGS", return_value=mock_ddgs),
        ):
            result = await web_search(_context(), "test query")

        assert result == expected
        mock_ddgs.text.assert_called_once()

    async def test_web_search_fallback_to_ddgs_when_tavily_fails(self):
        mock_client = MagicMock()
        mock_client.search.side_effect = Exception("API error")

        mock_ddgs = MagicMock()
        mock_ddgs.__enter__ = MagicMock(return_value=mock_ddgs)
        mock_ddgs.__exit__ = MagicMock(return_value=False)
        mock_ddgs.text.return_value = [
            {"title": "Test", "href": "https://example.com", "body": "Test"},
        ]

        expected = [
            {"url": "https://example.com", "status": 200, "content": "Test", "message": None}
        ]

        with (
            patch.dict("os.environ", {"TAVILY_API_KEY": "test-key"}),
            patch("tavily.TavilyClient", return_value=mock_client),
            patch("ddgs.DDGS", return_value=mock_ddgs),
        ):
            result = await web_search(_context(), "test query")

        assert result == expected

    async def test_web_search_caps_max_results_at_10(self):
        mock_client = MagicMock()
        mock_client.search.return_value = {"results": []}

        with (
            patch.dict("os.environ", {"TAVILY_API_KEY": "test-key"}),
            patch("tavily.TavilyClient", return_value=mock_client),
        ):
            await web_search(_context(), "test", max_results=100)
            mock_client.search.assert_called_once()
            call_kwargs = mock_client.search.call_args[1]
            assert call_kwargs["max_results"] == 10

    async def test_web_search_returns_no_results(self):
        mock_client = MagicMock()
        mock_client.search.return_value = {"results": []}

        with (
            patch.dict("os.environ", {"TAVILY_API_KEY": "test-key"}),
            patch("tavily.TavilyClient", return_value=mock_client),
        ):
            result = await web_search(_context(), "nonexistent query xyz")

        assert result == []

    async def test_web_search_success(self):
        mock_results = {
            "results": [
                {
                    "title": "Test Title",
                    "url": "https://example.com",
                    "content": "Test snippet",
                    "raw_content": "Full content here",
                },
                {
                    "title": "Another",
                    "url": "https://test.com",
                    "content": "Another snippet",
                    "raw_content": None,
                },
            ]
        }
        mock_client = MagicMock()
        mock_client.search.return_value = mock_results

        with (
            patch.dict("os.environ", {"TAVILY_API_KEY": "test-key"}),
            patch("tavily.TavilyClient", return_value=mock_client),
        ):
            result = await web_search(_context(), "python programming", max_results=5)

        assert len(result) == 2
        assert result[0]["url"] == "https://example.com"
        assert result[0]["content"] == "Full content here"
        assert result[0]["status"] == 200
        assert result[1]["url"] == "https://test.com"
        assert result[1]["content"] == "Another snippet"

    async def test_web_search_uses_content_when_raw_content_missing(self):
        mock_results = {
            "results": [
                {
                    "title": "Test",
                    "url": "https://example.com",
                    "content": "Snippet content",
                },
            ]
        }
        mock_client = MagicMock()
        mock_client.search.return_value = mock_results

        with (
            patch.dict("os.environ", {"TAVILY_API_KEY": "test-key"}),
            patch("tavily.TavilyClient", return_value=mock_client),
        ):
            result = await web_search(_context(), "test query")

        assert result[0]["content"] == "Snippet content"

    async def test_web_search_handles_tavily_exception_falls_back_to_ddgs(self):
        mock_client = MagicMock()
        mock_client.search.side_effect = Exception("API error")

        mock_ddgs = MagicMock()
        mock_ddgs.__enter__ = MagicMock(return_value=mock_ddgs)
        mock_ddgs.__exit__ = MagicMock(return_value=False)
        mock_ddgs.text.return_value = []

        with (
            patch.dict("os.environ", {"TAVILY_API_KEY": "test-key"}),
            patch("tavily.TavilyClient", return_value=mock_client),
            patch("ddgs.DDGS", return_value=mock_ddgs),
        ):
            result = await web_search(_context(), "test")

        assert result == []


class TestWebFunctionsRegistration:
    async def test_web_functions_registered(self):
        from alphaseek.functions.manager import FunctionManager

        manager = FunctionManager(_context())
        assert manager.has_function("knowledge_search")

    async def test_knowledge_search_schema(self):
        from alphaseek.functions.manager import FunctionManager

        manager = FunctionManager(_context())
        info = manager.get_function_info("knowledge_search")

        assert info is not None
        assert "query" in info["parameters"]["properties"]
        assert "max_results" in info["parameters"]["properties"]
        assert info["parameters"]["required"] == ["query"]

    async def test_knowledge_search_uses_rag_cached_results(self):
        config = Config()
        config.api_key = "sk-test"
        config.model_configs = [
            ModelConfig(
                name="Embedding",
                model="text-embedding-3-small",
                endpoint="/v1/embeddings",
                tags=["embedding"],
                vector_size=3,
            )
        ]
        config.rag.max_return_chars_per_result = 7

        fake_redis = MagicMock()
        fake_redis.aclose = AsyncMock()

        fake_embedding = MagicMock()
        fake_embedding.vector_size = 3
        fake_embedding.embed = AsyncMock(return_value=[0.1, 0.2, 0.3])
        fake_embedding.close = AsyncMock()

        fake_vector = MagicMock()
        fake_vector.search = AsyncMock(
            return_value=[
                {
                    "url": "https://cached.example",
                    "content": "cached content",
                    "score": 0.91,
                }
            ]
        )
        fake_vector.close = AsyncMock()

        with (
            patch("redis.asyncio.from_url", return_value=fake_redis),
            patch("webhub.query.QueryManager.add_query", new=AsyncMock(return_value=True)),
            patch("webhub.embedding.EmbeddingService", return_value=fake_embedding),
            patch("webhub.vector.VectorStore", return_value=fake_vector),
        ):
            result = await knowledge_search(
                AgentSessionContext(config=config),
                "test query",
                max_results=1,
            )

        assert result == [
            {
                "url": "https://cached.example",
                "content": "cached ",
                "status": 200,
                "message": None,
                "score": 0.91,
            }
        ]

    async def test_knowledge_search_returns_empty_when_rag_unavailable(self):
        with patch("redis.asyncio.from_url", side_effect=RuntimeError("redis down")):
            result = await knowledge_search(_context(), "test query", max_results=3)

        assert result == []
