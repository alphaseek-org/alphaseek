"""Tests for provider base class."""

import logging
from unittest.mock import AsyncMock, MagicMock

import pytest

from alphaseek.models import ProviderConfig
from alphaseek.providers.base import BaseProvider


class ConcreteProvider(BaseProvider):
    """Concrete implementation of BaseProvider for testing."""

    async def send_message(self, messages):
        """Mock implementation."""
        yield (0, "test response")

    def validate_api_key(self):
        """Mock implementation."""
        return True

    def list_models(self):
        """Mock implementation."""
        return ["model-1", "model-2"]

    def get_provider_name(self):
        """Mock implementation."""
        return "test"


class TestBaseProvider:
    """Test cases for BaseProvider abstract class."""

    async def test_init_with_valid_config(self):
        """Test initialization with valid config."""
        config = ProviderConfig(
            provider="openai",
            model="gpt-4",
            api_key="test_key",
        )
        provider = ConcreteProvider(config)

        assert provider.config == config
        assert provider.function_manager is None

    async def test_init_with_function_manager(self):
        """Test initialization with function manager."""
        config = ProviderConfig(
            provider="openai",
            model="gpt-4",
            api_key="test_key",
        )
        mock_fm = MagicMock()
        mock_fm.list_functions.return_value = ["func1", "func2"]

        provider = ConcreteProvider(config, function_manager=mock_fm)

        assert provider.function_manager == mock_fm

    async def test_execute_function_call_truncates_large_result_debug_log(self, caplog):
        """Test provider debug logs truncate large function results."""
        config = ProviderConfig(
            provider="openai",
            model="gpt-4",
            api_key="test_key",
        )
        large_content = ("x" * 2500) + "SECRET_TAIL"
        mock_fm = MagicMock()
        mock_fm.list_functions.return_value = ["large_result"]
        mock_fm.execute = AsyncMock(
            return_value={
                "success": True,
                "content": large_content,
            }
        )
        provider = ConcreteProvider(config, function_manager=mock_fm)

        caplog.set_level(logging.DEBUG, logger="alphaseek.providers.base")
        result = await provider._execute_function_call_async("large_result", "{}")

        assert result["success"] is True
        assert result["content"].endswith("SECRET_TAIL")

        result_logs = [
            record.getMessage()
            for record in caplog.records
            if "[TEST] Function result:" in record.getMessage()
        ]
        assert result_logs
        assert "SECRET_TAIL" not in result_logs[-1]
        assert "[truncated " in result_logs[-1]

    async def test_init_without_model_raises(self):
        """Test that missing model raises ValueError."""
        config = ProviderConfig(
            provider="openai",
            model="",
            api_key="test_key",
        )

        with pytest.raises(ValueError) as exc_info:
            ConcreteProvider(config)

        assert "Model must be specified" in str(exc_info.value)

    async def test_init_without_api_key_raises(self):
        """Test that missing API key raises ValueError."""
        config = ProviderConfig(
            provider="openai",
            model="gpt-4",
            api_key=None,
        )

        with pytest.raises(ValueError) as exc_info:
            ConcreteProvider(config)

        assert "API key required" in str(exc_info.value)

    async def test_get_provider_name(self):
        """Test get_provider_name method."""
        config = ProviderConfig(
            provider="openai",
            model="gpt-4",
            api_key="test_key",
        )
        provider = ConcreteProvider(config)

        assert provider.get_provider_name() == "test"

    async def test_send_message(self):
        """Test send_message method."""
        config = ProviderConfig(
            provider="openai",
            model="gpt-4",
            api_key="test_key",
        )
        provider = ConcreteProvider(config)

        result = [chunk async for chunk in provider.send_message([])]
        assert result == [(0, "test response")]

    async def test_validate_api_key(self):
        """Test validate_api_key method."""
        config = ProviderConfig(
            provider="openai",
            model="gpt-4",
            api_key="test_key",
        )
        provider = ConcreteProvider(config)

        assert provider.validate_api_key() is True

    async def test_list_models(self):
        """Test list_models method."""
        config = ProviderConfig(
            provider="openai",
            model="gpt-4",
            api_key="test_key",
        )
        provider = ConcreteProvider(config)

        models = provider.list_models()
        assert models == ["model-1", "model-2"]
