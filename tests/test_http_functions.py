"""Tests for HTTP functions."""

from unittest.mock import Mock, patch

import pytest

from alphaseek.config import Config
from alphaseek.functions.http import http_delete, http_get, http_post, http_put
from alphaseek.models import AgentSessionContext


@pytest.fixture
def context():
    """Create test context with configuration."""
    config = Config()
    config.http_timeout = 10
    config.http_allowed_domains = []  # Allow all domains for testing
    return AgentSessionContext(config=config)


@pytest.fixture
def restricted_context():
    """Create test context with restricted domains."""
    config = Config()
    config.http_timeout = 10
    config.http_allowed_domains = ["api.example.com", "*.github.com"]
    return AgentSessionContext(config=config)


class TestHttpGet:
    """Tests for http_get function."""

    @patch("alphaseek.functions.http.httpx.Client")
    def test_get_success_json(self, mock_client_class, context):
        """Test successful GET request with JSON response."""
        # Mock response
        mock_response = Mock()
        mock_response.status_code = 200
        mock_response.headers = {"content-type": "application/json"}
        mock_response.json.return_value = {"key": "value"}
        mock_response.content = b'{"key": "value"}'

        mock_client = Mock()
        mock_client.request.return_value = mock_response
        mock_client.__enter__ = Mock(return_value=mock_client)
        mock_client.__exit__ = Mock(return_value=False)
        mock_client_class.return_value = mock_client

        # Test
        result = http_get(context, "https://api.example.com/data")

        assert result["success"] is True
        assert result["status_code"] == 200
        assert result["body"] == {"key": "value"}
        assert result["body_type"] == "json"
        assert result["url"] == "https://api.example.com/data"

    @patch("alphaseek.functions.http.httpx.Client")
    def test_get_success_text(self, mock_client_class, context):
        """Test successful GET request with text response."""
        # Mock response
        mock_response = Mock()
        mock_response.status_code = 200
        mock_response.headers = {"content-type": "text/plain"}
        mock_response.json.side_effect = ValueError("Not JSON")
        mock_response.text = "Hello, World!"
        mock_response.content = b"Hello, World!"

        mock_client = Mock()
        mock_client.request.return_value = mock_response
        mock_client.__enter__ = Mock(return_value=mock_client)
        mock_client.__exit__ = Mock(return_value=False)
        mock_client_class.return_value = mock_client

        # Test
        result = http_get(context, "https://example.com")

        assert result["success"] is True
        assert result["status_code"] == 200
        assert result["body"] == "Hello, World!"
        assert result["body_type"] == "text"

    def test_get_invalid_url_scheme(self, context):
        """Test GET request with invalid URL scheme."""
        result = http_get(context, "ftp://example.com")

        assert result["success"] is False
        assert "Invalid URL scheme" in result["error"]

    def test_get_restricted_domain(self, restricted_context):
        """Test GET request to non-allowed domain."""
        result = http_get(restricted_context, "https://forbidden.com/api")

        assert result["success"] is False
        assert "not in allowed domains" in result["error"]

    def test_get_allowed_domain(self, restricted_context):
        """Test GET request to allowed domain."""
        with patch("alphaseek.functions.http.httpx.Client") as mock_client_class:
            # Mock response
            mock_response = Mock()
            mock_response.status_code = 200
            mock_response.headers = {}
            mock_response.json.return_value = {}
            mock_response.content = b"{}"

            mock_client = Mock()
            mock_client.request.return_value = mock_response
            mock_client.__enter__ = Mock(return_value=mock_client)
            mock_client.__exit__ = Mock(return_value=False)
            mock_client_class.return_value = mock_client

            result = http_get(restricted_context, "https://api.example.com/data")
            assert result["success"] is True

    def test_get_wildcard_subdomain(self, restricted_context):
        """Test GET request to wildcard subdomain."""
        with patch("alphaseek.functions.http.httpx.Client") as mock_client_class:
            # Mock response
            mock_response = Mock()
            mock_response.status_code = 200
            mock_response.headers = {}
            mock_response.json.return_value = {}
            mock_response.content = b"{}"

            mock_client = Mock()
            mock_client.request.return_value = mock_response
            mock_client.__enter__ = Mock(return_value=mock_client)
            mock_client.__exit__ = Mock(return_value=False)
            mock_client_class.return_value = mock_client

            # Test subdomain
            result = http_get(restricted_context, "https://api.github.com/repos")
            assert result["success"] is True

            # Test base domain
            result = http_get(restricted_context, "https://github.com")
            assert result["success"] is True

    @patch("alphaseek.functions.http.httpx.Client")
    def test_get_with_headers(self, mock_client_class, context):
        """Test GET request with custom headers."""
        # Mock response
        mock_response = Mock()
        mock_response.status_code = 200
        mock_response.headers = {}
        mock_response.json.return_value = {}
        mock_response.content = b"{}"

        mock_client = Mock()
        mock_client.request.return_value = mock_response
        mock_client.__enter__ = Mock(return_value=mock_client)
        mock_client.__exit__ = Mock(return_value=False)
        mock_client_class.return_value = mock_client

        # Test
        headers = {"Authorization": "Bearer token123"}
        result = http_get(context, "https://api.example.com/data", headers=headers)

        assert result["success"] is True
        # Verify headers were passed
        call_kwargs = mock_client.request.call_args[1]
        assert call_kwargs["headers"] == headers


class TestHttpPost:
    """Tests for http_post function."""

    @patch("alphaseek.functions.http.httpx.Client")
    def test_post_with_json_body(self, mock_client_class, context):
        """Test POST request with JSON body."""
        # Mock response
        mock_response = Mock()
        mock_response.status_code = 201
        mock_response.headers = {}
        mock_response.json.return_value = {"id": 123, "created": True}
        mock_response.content = b'{"id": 123}'

        mock_client = Mock()
        mock_client.request.return_value = mock_response
        mock_client.__enter__ = Mock(return_value=mock_client)
        mock_client.__exit__ = Mock(return_value=False)
        mock_client_class.return_value = mock_client

        # Test
        json_body = {"name": "Test", "value": 42}
        result = http_post(context, "https://api.example.com/items", json_body=json_body)

        assert result["success"] is True
        assert result["status_code"] == 201
        # Verify JSON body was passed
        call_kwargs = mock_client.request.call_args[1]
        assert call_kwargs["json"] == json_body

    @patch("alphaseek.functions.http.httpx.Client")
    def test_post_with_raw_body(self, mock_client_class, context):
        """Test POST request with raw string body."""
        # Mock response
        mock_response = Mock()
        mock_response.status_code = 200
        mock_response.headers = {}
        mock_response.json.side_effect = ValueError()
        mock_response.text = "OK"
        mock_response.content = b"OK"

        mock_client = Mock()
        mock_client.request.return_value = mock_response
        mock_client.__enter__ = Mock(return_value=mock_client)
        mock_client.__exit__ = Mock(return_value=False)
        mock_client_class.return_value = mock_client

        # Test
        body = "raw data string"
        result = http_post(context, "https://api.example.com/data", body=body)

        assert result["success"] is True
        # Verify raw body was passed
        call_kwargs = mock_client.request.call_args[1]
        assert call_kwargs["content"] == body


class TestHttpPut:
    """Tests for http_put function."""

    @patch("alphaseek.functions.http.httpx.Client")
    def test_put_success(self, mock_client_class, context):
        """Test successful PUT request."""
        # Mock response
        mock_response = Mock()
        mock_response.status_code = 200
        mock_response.headers = {}
        mock_response.json.return_value = {"updated": True}
        mock_response.content = b'{"updated": true}'

        mock_client = Mock()
        mock_client.request.return_value = mock_response
        mock_client.__enter__ = Mock(return_value=mock_client)
        mock_client.__exit__ = Mock(return_value=False)
        mock_client_class.return_value = mock_client

        # Test
        json_body = {"name": "Updated"}
        result = http_put(context, "https://api.example.com/items/123", json_body=json_body)

        assert result["success"] is True
        assert result["status_code"] == 200
        assert result["body"]["updated"] is True


class TestHttpDelete:
    """Tests for http_delete function."""

    @patch("alphaseek.functions.http.httpx.Client")
    def test_delete_success(self, mock_client_class, context):
        """Test successful DELETE request."""
        # Mock response
        mock_response = Mock()
        mock_response.status_code = 204
        mock_response.headers = {}
        mock_response.json.side_effect = ValueError()
        mock_response.text = ""
        mock_response.content = b""

        mock_client = Mock()
        mock_client.request.return_value = mock_response
        mock_client.__enter__ = Mock(return_value=mock_client)
        mock_client.__exit__ = Mock(return_value=False)
        mock_client_class.return_value = mock_client

        # Test
        result = http_delete(context, "https://api.example.com/items/123")

        assert result["success"] is True
        assert result["status_code"] == 204


class TestFunctionManager:
    """Tests for HTTP functions integration with FunctionManager."""

    def test_http_functions_registered(self):
        """Test that HTTP functions are registered in FunctionManager."""
        from alphaseek.functions.manager import FunctionManager

        config = Config()
        context = AgentSessionContext(config=config)
        manager = FunctionManager(context)
        # Check that HTTP functions are registered
        assert manager.has_function("http_get")
        assert manager.has_function("http_post")
        assert manager.has_function("http_put")
        assert manager.has_function("http_delete")

        # Check function info
        get_info = manager.get_function_info("http_get")
        assert get_info is not None
        assert "GET" in get_info["description"]
        assert "url" in get_info["parameters"]["properties"]

    @patch("alphaseek.functions.http.httpx.Client")
    def test_execute_http_get_via_manager(self, mock_client_class):
        """Test executing http_get through FunctionManager."""
        from alphaseek.functions.manager import FunctionManager

        # Mock response
        mock_response = Mock()
        mock_response.status_code = 200
        mock_response.headers = {}
        mock_response.json.return_value = {"data": "test"}
        mock_response.content = b'{"data": "test"}'

        mock_client = Mock()
        mock_client.request.return_value = mock_response
        mock_client.__enter__ = Mock(return_value=mock_client)
        mock_client.__exit__ = Mock(return_value=False)
        mock_client_class.return_value = mock_client

        # Test
        config = Config()
        context = AgentSessionContext(config=config)
        manager = FunctionManager(context)
        result = manager.execute("http_get", {"url": "https://api.example.com/test"})

        assert result["success"] is True
        assert result["body"] == {"data": "test"}
