"""Tests for web search and crawl functions."""

import json
from unittest.mock import MagicMock, patch

from alphaseek.config import Config
from alphaseek.functions.web import web_crawl, web_search
from alphaseek.models import AgentSessionContext


def _context(session_id: str | None = None) -> AgentSessionContext:
    config = Config()
    config.filesystem_base_path = "."
    return AgentSessionContext(config=config, session_id=session_id)


class TestWebSearch:
    def test_web_search_rejects_empty_query(self):
        result = web_search(_context(), "")
        assert result["success"] is False
        assert "empty" in result["error"].lower()

    def test_web_search_rejects_whitespace_query(self):
        result = web_search(_context(), "   ")
        assert result["success"] is False
        assert "empty" in result["error"].lower()

    def test_web_search_rejects_zero_max_results(self):
        result = web_search(_context(), "test query", max_results=0)
        assert result["success"] is False
        assert "max_results" in result["error"]

    def test_web_search_caps_max_results_at_10(self):
        mock_ddgs = MagicMock()
        mock_ddgs.__enter__ = MagicMock(return_value=mock_ddgs)
        mock_ddgs.__exit__ = MagicMock(return_value=False)
        mock_ddgs.text.return_value = []

        with patch("ddgs.DDGS", return_value=mock_ddgs):
            web_search(_context(), "test", max_results=100)
            mock_ddgs.text.assert_called_once()
            call_kwargs = mock_ddgs.text.call_args
            assert call_kwargs[1]["max_results"] == 10

    def test_web_search_returns_no_results(self):
        mock_ddgs = MagicMock()
        mock_ddgs.__enter__ = MagicMock(return_value=mock_ddgs)
        mock_ddgs.__exit__ = MagicMock(return_value=False)
        mock_ddgs.text.return_value = []

        with patch("ddgs.DDGS", return_value=mock_ddgs):
            result = web_search(_context(), "nonexistent query xyz")

        assert result["success"] is False
        assert "No results" in result["error"]

    def test_web_search_success_with_crawl(self):
        mock_results = [
            {"title": "Test Title", "href": "https://example.com", "body": "Test snippet"},
            {"title": "Another", "href": "https://test.com", "body": "Another snippet"},
        ]
        mock_ddgs = MagicMock()
        mock_ddgs.__enter__ = MagicMock(return_value=mock_ddgs)
        mock_ddgs.__exit__ = MagicMock(return_value=False)
        mock_ddgs.text.return_value = mock_results

        crawl_output = [
            {
                "url": "https://example.com",
                "status": 200,
                "content": "<html>Content1</html>",
                "success": True,
            },
            {
                "url": "https://test.com",
                "status": 200,
                "content": "<html>Content2</html>",
                "success": True,
            },
        ]

        async def mock_run(code, input=None, timeout=600):
            return {"output": json.dumps(crawl_output), "status": 0, "message": None}

        mock_sandbox = MagicMock()
        mock_sandbox.run = mock_run

        with (
            patch("ddgs.DDGS", return_value=mock_ddgs),
            patch("alphaseek.functions.sandbox.Sandbox", return_value=mock_sandbox),
        ):
            result = web_search(_context(), "python programming", max_results=5)

        assert result["success"] is True
        assert result["query"] == "python programming"
        assert result["count"] == 2
        assert result["crawled"] == 2
        assert result["results"][0]["title"] == "Test Title"
        assert result["results"][0]["content"] == "<html>Content1</html>"

    def test_web_search_fallback_on_crawl_failure(self):
        mock_results = [
            {"title": "Test Title", "href": "https://example.com", "body": "Test snippet"},
        ]
        mock_ddgs = MagicMock()
        mock_ddgs.__enter__ = MagicMock(return_value=mock_ddgs)
        mock_ddgs.__exit__ = MagicMock(return_value=False)
        mock_ddgs.text.return_value = mock_results

        async def mock_run(code, input=None, timeout=600):
            return {"output": "", "status": 1, "message": "Sandbox error"}

        mock_sandbox = MagicMock()
        mock_sandbox.run = mock_run

        with (
            patch("ddgs.DDGS", return_value=mock_ddgs),
            patch("alphaseek.functions.sandbox.Sandbox", return_value=mock_sandbox),
        ):
            result = web_search(_context(), "test query")

        assert result["success"] is True
        assert result["crawl_error"] is not None
        assert len(result["results"]) == 1

    def test_web_search_handles_rate_limit(self):
        from ddgs.exceptions import RatelimitException

        with patch("ddgs.DDGS") as mock_ddgs_class:
            mock_ddgs_class.side_effect = RatelimitException("rate limited")
            result = web_search(_context(), "test")

        assert result["success"] is False
        assert "rate limit" in result["error"].lower()

    def test_web_search_handles_timeout(self):
        from ddgs.exceptions import TimeoutException

        with patch("ddgs.DDGS") as mock_ddgs_class:
            mock_ddgs_class.side_effect = TimeoutException("timeout")
            result = web_search(_context(), "test")

        assert result["success"] is False
        assert "timed out" in result["error"].lower()


class TestWebCrawl:
    def test_web_crawl_rejects_empty_urls(self):
        result = web_crawl(_context(), [])
        assert result["success"] is False
        assert "empty" in result["error"].lower()

    def test_web_crawl_rejects_too_many_urls(self):
        urls = [f"https://example{i}.com" for i in range(25)]
        result = web_crawl(_context(), urls)
        assert result["success"] is False
        assert "20" in result["error"]

    def test_web_crawl_rejects_invalid_url_scheme(self):
        result = web_crawl(_context(), ["ftp://example.com"])
        assert result["success"] is False
        assert "http" in result["error"].lower()

    def test_web_crawl_success(self):
        crawl_output = [
            {
                "url": "https://example.com",
                "status": 200,
                "content": "<html>Test</html>",
                "success": True,
            },
            {
                "url": "https://test.com",
                "status": 200,
                "content": "<html>Test2</html>",
                "success": True,
            },
        ]

        async def mock_run(code, input=None, timeout=600):
            return {"output": json.dumps(crawl_output), "status": 0, "message": None}

        mock_sandbox = MagicMock()
        mock_sandbox.run = mock_run

        with patch("alphaseek.functions.sandbox.Sandbox", return_value=mock_sandbox):
            result = web_crawl(_context(), ["https://example.com", "https://test.com"])

        assert result["success"] is True
        assert result["total"] == 2
        assert result["successful"] == 2
        assert result["failed"] == 0
        assert len(result["results"]) == 2
        assert result["results"][0]["url"] == "https://example.com"
        assert result["results"][0]["content"] == "<html>Test</html>"

    def test_web_crawl_partial_failure(self):
        crawl_output = [
            {
                "url": "https://example.com",
                "status": 200,
                "content": "<html>Test</html>",
                "success": True,
            },
            {
                "url": "https://bad.com",
                "status": None,
                "content": None,
                "success": False,
                "error": "Connection refused",
            },
        ]

        async def mock_run(code, input=None, timeout=600):
            return {"output": json.dumps(crawl_output), "status": 0, "message": None}

        mock_sandbox = MagicMock()
        mock_sandbox.run = mock_run

        with patch("alphaseek.functions.sandbox.Sandbox", return_value=mock_sandbox):
            result = web_crawl(_context(), ["https://example.com", "https://bad.com"])

        assert result["success"] is True
        assert result["total"] == 2
        assert result["successful"] == 1
        assert result["failed"] == 1
        assert result["results"][0]["success"] is True
        assert result["results"][1]["success"] is False

    def test_web_crawl_sandbox_error(self):
        async def mock_run(code, input=None, timeout=600):
            return {"output": "", "status": 1, "message": "Flame error"}

        mock_sandbox = MagicMock()
        mock_sandbox.run = mock_run

        with patch("alphaseek.functions.sandbox.Sandbox", return_value=mock_sandbox):
            result = web_crawl(_context(), ["https://example.com"])

        assert result["success"] is False
        assert "Flame" in result["error"]

    def test_web_crawl_invalid_json_output(self):
        async def mock_run(code, input=None, timeout=600):
            return {"output": "not valid json", "status": 0, "message": None}

        mock_sandbox = MagicMock()
        mock_sandbox.run = mock_run

        with patch("alphaseek.functions.sandbox.Sandbox", return_value=mock_sandbox):
            result = web_crawl(_context(), ["https://example.com"])

        assert result["success"] is False
        assert "parse" in result["error"].lower()


class TestWebFunctionsRegistration:
    def test_web_functions_registered(self):
        from alphaseek.functions.manager import FunctionManager

        manager = FunctionManager(_context())
        assert manager.has_function("web_search")
        assert manager.has_function("web_crawl")

    def test_web_search_schema(self):
        from alphaseek.functions.manager import FunctionManager

        manager = FunctionManager(_context())
        info = manager.get_function_info("web_search")

        assert info is not None
        assert "query" in info["parameters"]["properties"]
        assert "max_results" in info["parameters"]["properties"]
        assert info["parameters"]["required"] == ["query"]

    def test_web_crawl_schema(self):
        from alphaseek.functions.manager import FunctionManager

        manager = FunctionManager(_context())
        info = manager.get_function_info("web_crawl")

        assert info is not None
        assert "urls" in info["parameters"]["properties"]
        assert info["parameters"]["properties"]["urls"]["type"] == "array"
        assert info["parameters"]["required"] == ["urls"]
