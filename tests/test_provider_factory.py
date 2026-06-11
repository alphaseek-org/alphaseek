"""Tests for provider factory."""

import pytest

from alphaseek.models import ProviderConfig
from alphaseek.providers.agent_provider import (
    DEFAULT_MAX_TOOL_TURNS,
    AgentProvider,
    _resolve_max_tool_turns,
    _stringify_for_size,
    _truncate_tool_result,
)
from alphaseek.providers.base import BaseProvider
from alphaseek.providers.factory import (
    get_default_models,
    get_provider,
    list_supported_providers,
)


@pytest.fixture(autouse=True)
def clear_proxy_env(monkeypatch):
    """Keep provider construction tests independent of local proxy settings."""
    for key in (
        "http_proxy",
        "https_proxy",
        "all_proxy",
        "HTTP_PROXY",
        "HTTPS_PROXY",
        "ALL_PROXY",
    ):
        monkeypatch.delenv(key, raising=False)


class TestGetProvider:
    """Test cases for get_provider factory function."""

    def test_get_openai_provider(self):
        """Test creating OpenAI provider returns AgentProvider."""
        config = ProviderConfig(
            provider="openai",
            model="gpt-4",
            api_key="test_key",
        )
        provider = get_provider(config)

        assert isinstance(provider, AgentProvider)
        assert isinstance(provider, BaseProvider)
        assert provider.config.model == "gpt-4"
        assert provider.config.provider == "openai"

    def test_get_kimi_provider(self):
        """Test creating Kimi provider returns AgentProvider with Kimi base_url."""
        config = ProviderConfig(
            provider="kimi",
            model="moonshot-v1-8k",
            api_key="test_key",
        )
        provider = get_provider(config)

        assert isinstance(provider, AgentProvider)
        assert provider.config.model == "moonshot-v1-8k"
        assert provider.config.base_url == "https://api.moonshot.cn/v1"

    def test_get_custom_provider(self):
        """Test creating Custom provider requires base_url."""
        config = ProviderConfig(
            provider="custom",
            model="custom-model",
            api_key="test_key",
            base_url="https://api.custom.com/v1",
        )
        provider = get_provider(config)

        assert isinstance(provider, AgentProvider)
        assert provider.config.model == "custom-model"
        assert provider.config.base_url == "https://api.custom.com/v1"

    def test_get_anthropic_provider(self):
        """Test creating Anthropic provider returns AgentProvider."""
        config = ProviderConfig(
            provider="anthropic",
            model="claude-3-5-sonnet-20241022",
            api_key="test_key",
        )
        provider = get_provider(config)

        assert isinstance(provider, AgentProvider)
        assert provider.config.model == "claude-3-5-sonnet-20241022"
        assert provider.config.base_url == "https://api.anthropic.com/v1"

    def test_get_provider_with_function_manager(self):
        """Test creating provider with function manager."""
        from unittest.mock import MagicMock

        config = ProviderConfig(
            provider="openai",
            model="gpt-4",
            api_key="test_key",
        )
        mock_fm = MagicMock()
        mock_fm.functions = {}
        provider = get_provider(config, function_manager=mock_fm)

        assert isinstance(provider, AgentProvider)
        assert provider.function_manager == mock_fm

    def test_get_unknown_provider(self):
        """Test creating unknown provider raises ValueError."""
        config = ProviderConfig(
            provider="unknown_provider",
            model="some-model",
            api_key="test_key",
        )

        with pytest.raises(ValueError) as exc_info:
            get_provider(config)

        assert "Unknown provider: unknown_provider" in str(exc_info.value)
        assert "Supported" in str(exc_info.value)

    def test_custom_provider_without_base_url_raises(self):
        """Test that custom provider without base_url raises ValueError."""
        config = ProviderConfig(
            provider="custom",
            model="some-model",
            api_key="test_key",
        )

        with pytest.raises(ValueError) as exc_info:
            get_provider(config)

        assert "base_url" in str(exc_info.value)

    def test_endpoint_chat_completions(self):
        """Test provider with chat completions endpoint."""
        config = ProviderConfig(
            provider="openai",
            model="gpt-4",
            api_key="test_key",
            endpoint_url="/v1/chat/completions",
        )
        provider = get_provider(config)

        assert isinstance(provider, AgentProvider)
        assert not provider._is_responses_endpoint(config)

    def test_endpoint_responses(self):
        """Test provider with responses endpoint."""
        config = ProviderConfig(
            provider="openai",
            model="gpt-4",
            api_key="test_key",
            endpoint_url="/v1/responses",
        )
        provider = get_provider(config)

        assert isinstance(provider, AgentProvider)
        assert provider._is_responses_endpoint(config)

    def test_provider_uses_configured_max_tool_turns(self):
        """Test provider uses configured tool-turn budget."""
        config = ProviderConfig(
            provider="openai",
            model="gpt-4",
            api_key="test_key",
            extra_params={"max_tool_turns": 40},
        )
        provider = get_provider(config)

        assert isinstance(provider, AgentProvider)
        assert provider.max_tool_turns == 40

    def test_provider_max_tool_turns_invalid_value_uses_default(self):
        """Test invalid tool-turn budget falls back to default."""
        assert _resolve_max_tool_turns("invalid") == DEFAULT_MAX_TOOL_TURNS
        assert _resolve_max_tool_turns(0) == DEFAULT_MAX_TOOL_TURNS
        assert _resolve_max_tool_turns(-1) == DEFAULT_MAX_TOOL_TURNS


class TestToolResultTruncation:
    """Test tool result payload guards."""

    def test_small_tool_result_unchanged(self):
        result = {"success": True, "body": "short result"}

        truncated = _truncate_tool_result(result, max_chars=1000)

        assert truncated is result

    def test_large_tool_result_is_bounded(self):
        result = {
            "success": True,
            "status_code": 200,
            "body": "x" * 5000,
            "url": "https://example.com/large",
        }

        truncated = _truncate_tool_result(result, max_chars=1000)

        assert truncated["success"] is True
        assert truncated["truncated"] is True
        assert truncated["original_size_chars"] > 1000
        assert truncated["max_result_chars"] == 1000
        assert len(_stringify_for_size(truncated)) <= 1000

    def test_large_plain_string_result_is_bounded(self):
        truncated = _truncate_tool_result("x" * 5000, max_chars=1000)

        assert truncated["success"] is True
        assert truncated["truncated"] is True
        assert truncated["original_size_chars"] > 1000
        assert len(_stringify_for_size(truncated)) <= 1000


class TestListSupportedProviders:
    """Test cases for list_supported_providers."""

    def test_list_providers(self):
        """Test listing supported providers includes all unified providers."""
        providers = list_supported_providers()

        assert "openai" in providers
        assert "kimi" in providers
        assert "anthropic" in providers
        assert "custom" in providers
        assert len(providers) == 4


class TestGetDefaultModels:
    """Test cases for get_default_models."""

    def test_get_openai_models(self):
        """Test getting OpenAI default models."""
        models = get_default_models("openai")

        assert len(models) > 0
        assert "gpt-4" in models
        assert "gpt-4o" in models

    def test_get_kimi_models(self):
        """Test getting Kimi default models."""
        models = get_default_models("kimi")

        assert len(models) > 0
        assert "kimi-k2.5" in models

    def test_get_anthropic_models(self):
        """Test getting Anthropic default models."""
        models = get_default_models("anthropic")

        assert len(models) > 0
        assert "claude-3-5-sonnet-20241022" in models

    def test_get_custom_models(self):
        """Test getting Custom provider default models returns empty (no defaults)."""
        models = get_default_models("custom")

        assert models == []

    def test_get_unknown_provider_models(self):
        """Test getting models for unknown provider returns empty."""
        models = get_default_models("unknown")

        assert models == []
