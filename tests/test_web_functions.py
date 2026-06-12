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
    async def test_web_search_rejects_empty_query(self):
        result = await web_search(_context(), "")
        assert result == []

    async def test_web_search_rejects_whitespace_query(self):
        result = await web_search(_context(), "   ")
        assert result == []

    async def test_web_search_rejects_zero_max_results(self):
        result = await web_search(_context(), "test query", max_results=0)
        assert result == []

    async def test_web_search_caps_max_results_at_10(self):
        mock_ddgs = MagicMock()
        mock_ddgs.__enter__ = MagicMock(return_value=mock_ddgs)
        mock_ddgs.__exit__ = MagicMock(return_value=False)
        mock_ddgs.text.return_value = []

        with patch("ddgs.DDGS", return_value=mock_ddgs):
            await web_search(_context(), "test", max_results=100)
            mock_ddgs.text.assert_called_once()
            call_kwargs = mock_ddgs.text.call_args
            assert call_kwargs[1]["max_results"] == 10

    async def test_web_search_returns_no_results(self):
        mock_ddgs = MagicMock()
        mock_ddgs.__enter__ = MagicMock(return_value=mock_ddgs)
        mock_ddgs.__exit__ = MagicMock(return_value=False)
        mock_ddgs.text.return_value = []

        with patch("ddgs.DDGS", return_value=mock_ddgs):
            result = await web_search(_context(), "nonexistent query xyz")

        assert result == []

    async def test_web_search_success_with_crawl(self):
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
                "message": None,
            },
            {
                "url": "https://test.com",
                "status": 200,
                "content": "<html>Content2</html>",
                "message": None,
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
            result = await web_search(_context(), "python programming", max_results=5)

        assert result == crawl_output

    async def test_web_search_returns_crawl_failures(self):
        mock_results = [
            {"title": "Test Title", "href": "https://example.com", "body": "Test snippet"},
        ]
        mock_ddgs = MagicMock()
        mock_ddgs.__enter__ = MagicMock(return_value=mock_ddgs)
        mock_ddgs.__exit__ = MagicMock(return_value=False)
        mock_ddgs.text.return_value = mock_results

        async def mock_run(code, input=None, timeout=600):
            return {
                "output": json.dumps(
                    [
                        {
                            "url": "https://example.com",
                            "content": None,
                            "status": 500,
                            "message": "Internal Server Error",
                        }
                    ]
                ),
                "status": 0,
                "message": None,
            }

        mock_sandbox = MagicMock()
        mock_sandbox.run = mock_run

        with (
            patch("ddgs.DDGS", return_value=mock_ddgs),
            patch("alphaseek.functions.sandbox.Sandbox", return_value=mock_sandbox),
        ):
            result = await web_search(_context(), "test query")

        assert result == [
            {
                "url": "https://example.com",
                "content": None,
                "status": 500,
                "message": "Internal Server Error",
            }
        ]

    async def test_web_search_returns_crawl_items_without_content(self):
        mock_results = [
            {"title": "Test Title", "href": "https://example.com", "body": "Test snippet"},
        ]
        mock_ddgs = MagicMock()
        mock_ddgs.__enter__ = MagicMock(return_value=mock_ddgs)
        mock_ddgs.__exit__ = MagicMock(return_value=False)
        mock_ddgs.text.return_value = mock_results

        async def mock_run(code, input=None, timeout=600):
            return {
                "output": json.dumps(
                    [
                        {
                            "url": "https://example.com",
                            "content": None,
                            "status": 200,
                            "message": None,
                        }
                    ]
                ),
                "status": 0,
                "message": None,
            }

        mock_sandbox = MagicMock()
        mock_sandbox.run = mock_run

        with (
            patch("ddgs.DDGS", return_value=mock_ddgs),
            patch("alphaseek.functions.sandbox.Sandbox", return_value=mock_sandbox),
        ):
            result = await web_search(_context(), "test query")

        assert result == [
            {
                "url": "https://example.com",
                "content": None,
                "status": 200,
                "message": None,
            }
        ]

    async def test_web_search_handles_rate_limit(self):
        from ddgs.exceptions import RatelimitException

        with patch("ddgs.DDGS") as mock_ddgs_class:
            mock_ddgs_class.side_effect = RatelimitException("rate limited")
            result = await web_search(_context(), "test")

        assert result == []

    async def test_web_search_handles_timeout(self):
        from ddgs.exceptions import TimeoutException

        with patch("ddgs.DDGS") as mock_ddgs_class:
            mock_ddgs_class.side_effect = TimeoutException("timeout")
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
