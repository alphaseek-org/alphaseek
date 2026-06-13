"""Tests for web search and crawl functions."""

import json
from unittest.mock import MagicMock, patch

from alphaseek.config import Config
from alphaseek.functions.web import (
    _extract_links_from_html,
    _is_search_engine_url,
    web_crawl,
    web_search,
)
from alphaseek.models import AgentSessionContext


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


class TestExtractLinksFromHtml:
    def test_extracts_absolute_links(self):
        html = '<a href="https://example.com/page1">Link 1</a><a href="https://test.com/page2">Link 2</a>'
        links = _extract_links_from_html(html, "https://base.com")
        assert "https://example.com/page1" in links
        assert "https://test.com/page2" in links

    def test_resolves_relative_links(self):
        html = '<a href="/page1">Link 1</a><a href="page2">Link 2</a>'
        links = _extract_links_from_html(html, "https://example.com/dir/")
        assert "https://example.com/page1" in links
        assert "https://example.com/dir/page2" in links

    def test_filters_search_engine_links(self):
        html = '<a href="https://example.com">Good</a><a href="https://google.com/search?q=test">Bad</a>'
        links = _extract_links_from_html(html, "https://base.com")
        assert "https://example.com" in links
        assert "https://google.com/search?q=test" not in links

    def test_skips_javascript_and_mailto(self):
        html = '<a href="javascript:void(0)">JS</a><a href="mailto:test@example.com">Email</a><a href="https://example.com">Good</a>'
        links = _extract_links_from_html(html, "https://base.com")
        assert links == ["https://example.com"]

    def test_deduplicates_links(self):
        html = '<a href="https://example.com">Link 1</a><a href="https://example.com">Link 2</a>'
        links = _extract_links_from_html(html, "https://base.com")
        assert links == ["https://example.com"]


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

        crawl_output = [
            {"url": "https://example.com", "status": 200, "content": "Content", "message": None},
        ]

        async def mock_run(code, input=None, timeout=600):
            return {"output": json.dumps(crawl_output), "status": 0, "message": None}

        mock_sandbox = MagicMock()
        mock_sandbox.run = mock_run

        with (
            patch.dict("os.environ", {}, clear=True),
            patch("ddgs.DDGS", return_value=mock_ddgs),
            patch("alphaseek.functions.sandbox.Sandbox", return_value=mock_sandbox),
        ):
            result = await web_search(_context(), "test query")

        assert result == crawl_output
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

        crawl_output = [
            {"url": "https://example.com", "status": 200, "content": "Content", "message": None},
        ]

        async def mock_run(code, input=None, timeout=600):
            return {"output": json.dumps(crawl_output), "status": 0, "message": None}

        mock_sandbox = MagicMock()
        mock_sandbox.run = mock_run

        with (
            patch.dict("os.environ", {"TAVILY_API_KEY": "test-key"}),
            patch("tavily.TavilyClient", return_value=mock_client),
            patch("ddgs.DDGS", return_value=mock_ddgs),
            patch("alphaseek.functions.sandbox.Sandbox", return_value=mock_sandbox),
        ):
            result = await web_search(_context(), "test query")

        assert result == crawl_output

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


class TestWebCrawl:
    async def test_web_crawl_rejects_empty_urls(self):
        result = await web_crawl(_context(), [])
        assert result == []

    async def test_web_crawl_rejects_too_many_urls(self):
        urls = [f"https://example{i}.com" for i in range(25)]
        result = await web_crawl(_context(), urls)
        assert len(result) == 25
        assert all(item["content"] is None for item in result)
        assert all(item["status"] is None for item in result)
        assert all("20" in item["message"] for item in result)

    async def test_web_crawl_rejects_invalid_url_scheme(self):
        result = await web_crawl(_context(), ["ftp://example.com"])
        assert result == [
            {
                "url": "ftp://example.com",
                "content": None,
                "status": None,
                "message": "Invalid URL scheme. Only http:// and https:// allowed: ftp://example.com",
            }
        ]

    async def test_web_crawl_success(self):
        crawl_output = [
            {
                "url": "https://example.com",
                "status": 200,
                "content": "<html>Test</html>",
                "message": None,
            },
            {
                "url": "https://test.com",
                "status": 200,
                "content": "<html>Test2</html>",
                "message": None,
            },
        ]

        async def mock_run(code, input=None, timeout=600):
            return {"output": json.dumps(crawl_output), "status": 0, "message": None}

        mock_sandbox = MagicMock()
        mock_sandbox.run = mock_run

        with patch("alphaseek.functions.sandbox.Sandbox", return_value=mock_sandbox):
            result = await web_crawl(_context(), ["https://example.com", "https://test.com"])

        assert result == crawl_output

    async def test_web_crawl_partial_failure(self):
        crawl_output = [
            {
                "url": "https://example.com",
                "status": 200,
                "content": "<html>Test</html>",
                "message": None,
            },
            {
                "url": "https://bad.com",
                "status": 404,
                "content": None,
                "message": "Not Found",
            },
        ]

        async def mock_run(code, input=None, timeout=600):
            return {"output": json.dumps(crawl_output), "status": 0, "message": None}

        mock_sandbox = MagicMock()
        mock_sandbox.run = mock_run

        with patch("alphaseek.functions.sandbox.Sandbox", return_value=mock_sandbox):
            result = await web_crawl(_context(), ["https://example.com", "https://bad.com"])

        assert result == crawl_output

    async def test_web_crawl_sandbox_error(self):
        async def mock_run(code, input=None, timeout=600):
            return {"output": "", "status": 1, "message": "Flame error"}

        mock_sandbox = MagicMock()
        mock_sandbox.run = mock_run

        with patch("alphaseek.functions.sandbox.Sandbox", return_value=mock_sandbox):
            result = await web_crawl(_context(), ["https://example.com"])

        assert result == [
            {
                "url": "https://example.com",
                "content": None,
                "status": None,
                "message": "Flame error",
            }
        ]

    async def test_web_crawl_invalid_json_output(self):
        async def mock_run(code, input=None, timeout=600):
            return {"output": "not valid json", "status": 0, "message": None}

        mock_sandbox = MagicMock()
        mock_sandbox.run = mock_run

        with patch("alphaseek.functions.sandbox.Sandbox", return_value=mock_sandbox):
            result = await web_crawl(_context(), ["https://example.com"])

        assert result[0]["url"] == "https://example.com"
        assert result[0]["content"] is None
        assert result[0]["status"] is None
        assert "parse" in result[0]["message"].lower()


class TestWebFunctionsRegistration:
    async def test_web_functions_registered(self):
        from alphaseek.functions.manager import FunctionManager

        manager = FunctionManager(_context())
        assert manager.has_function("web_search")
        assert manager.has_function("web_crawl")

    async def test_web_search_schema(self):
        from alphaseek.functions.manager import FunctionManager

        manager = FunctionManager(_context())
        info = manager.get_function_info("web_search")

        assert info is not None
        assert "query" in info["parameters"]["properties"]
        assert "max_results" in info["parameters"]["properties"]
        assert info["parameters"]["required"] == ["query"]

    async def test_web_crawl_schema(self):
        from alphaseek.functions.manager import FunctionManager

        manager = FunctionManager(_context())
        info = manager.get_function_info("web_crawl")

        assert info is not None
        assert "urls" in info["parameters"]["properties"]
        assert info["parameters"]["properties"]["urls"]["type"] == "array"
        assert info["parameters"]["required"] == ["urls"]
