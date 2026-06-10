"""Provider factory for creating provider instances."""

import logging
from typing import TYPE_CHECKING

from alphaseek.models import ProviderConfig
from alphaseek.providers.agent_provider import PROVIDER_CONFIGS, AgentProvider
from alphaseek.providers.base import BaseProvider

if TYPE_CHECKING:
    from alphaseek.functions.manager import FunctionManager

logger = logging.getLogger(__name__)

SUPPORTED_PROVIDERS = ["openai", "kimi", "anthropic", "custom"]


def get_provider(
    config: ProviderConfig, function_manager: "FunctionManager | None" = None
) -> BaseProvider:
    """Factory function to create provider instance.

    Args:
        config: Provider configuration
        function_manager: Optional FunctionManager for function calling support

    Returns:
        AgentProvider instance

    Raises:
        ValueError: If provider is unknown
    """
    if config.provider not in SUPPORTED_PROVIDERS:
        raise ValueError(
            f"Unknown provider: {config.provider}. Supported: {', '.join(SUPPORTED_PROVIDERS)}"
        )

    try:
        provider = AgentProvider(config, function_manager)
        logger.info(f"Created AgentProvider for {config.provider} with model {config.model}")
        return provider
    except Exception as e:
        logger.error(f"Failed to create AgentProvider for {config.provider}: {e}")
        raise


def list_supported_providers() -> list[str]:
    """List all supported provider names."""
    return SUPPORTED_PROVIDERS.copy()


def get_default_models(provider: str) -> list[str]:
    """Get default model list for a provider."""
    provider_config = PROVIDER_CONFIGS.get(provider, {})
    return provider_config.get("available_models", [])
