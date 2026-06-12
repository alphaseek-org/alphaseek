"""Base provider interface for LLM providers."""

import json
import logging
from abc import ABC, abstractmethod
from collections.abc import AsyncIterator
from typing import TYPE_CHECKING, Any

from alphaseek.functions.manager import format_function_result_for_debug
from alphaseek.models import Message, ProviderConfig

if TYPE_CHECKING:
    from alphaseek.functions.manager import FunctionManager

logger = logging.getLogger(__name__)


class BaseProvider(ABC):
    """Abstract base class for LLM providers with function calling support."""

    def __init__(self, config: ProviderConfig, function_manager: "FunctionManager | None" = None):
        """Initialize provider with configuration.

        Args:
            config: Provider configuration
            function_manager: Optional FunctionManager for function calling support
        """
        self.config = config
        self.function_manager = function_manager
        self._validate_config()

        if self.function_manager:
            functions = self.function_manager.list_functions()
            logger.info(
                f"[{self.get_provider_name().upper()}] Initialized with {len(functions)} function(s): {functions}"
            )

    def _validate_config(self) -> None:
        """Validate provider configuration.

        Raises:
            ValueError: If configuration is invalid
        """
        if not self.config.model:
            raise ValueError("Model must be specified")

        if not self.config.api_key:
            raise ValueError(f"API key required for {self.config.provider}")

    @abstractmethod
    async def send_message(self, messages: list[Message]) -> AsyncIterator[tuple[int, str]]:
        """Send messages to provider and stream response(s) with function calling support.

        Args:
            messages: List of messages in conversation

        Yields:
            Tuples of (choice_index, content_chunk) for each chunk.
            Handles function calling automatically - if model requests a function,
            it will be executed and final response will be streamed.

        Raises:
            Exception: If API request fails
        """
        if False:  # pragma: no cover
            yield (0, "")

    @abstractmethod
    def validate_api_key(self) -> bool:
        """Validate API key with the provider.

        Returns:
            True if API key is valid, False otherwise
        """
        pass

    @abstractmethod
    def list_models(self) -> list[str]:
        """List available models for this provider.

        Returns:
            List of model names
        """
        pass

    def get_provider_name(self) -> str:
        """Get the provider name.

        Returns:
            Provider name
        """
        return self.config.provider

    def get_model_name(self) -> str:
        """Get the model name.

        Returns:
            Model name
        """
        return self.config.model

    def _convert_messages_to_dict(self, messages: list[Message]) -> list[dict[str, Any]]:
        """Convert Message objects to API format (dict).

        Args:
            messages: List of Message objects

        Returns:
            List of message dicts in API format
        """
        api_messages = []

        for msg in messages:
            message_dict: dict[str, Any] = {
                "role": msg.role,
                "content": msg.content or "",
            }

            # Handle function message (has name in metadata)
            if msg.role == "function" and msg.metadata and "name" in msg.metadata:
                message_dict["name"] = msg.metadata["name"]

            api_messages.append(message_dict)

        return api_messages

    async def _execute_function_call_async(
        self,
        function_name: str,
        function_arguments: str,
    ) -> dict[str, Any]:
        """Execute a function call via FunctionManager.

        Args:
            function_name: Name of function to execute
            function_arguments: JSON string of function arguments

        Returns:
            Function execution result
        """
        try:
            function_args = json.loads(function_arguments)
        except json.JSONDecodeError as e:
            error_msg = f"Failed to parse function arguments: {e}. Raw arguments: {function_arguments[:200]}..."
            logger.error(f"[{self.get_provider_name().upper()}] {error_msg}")
            # Return error to model so it can retry with valid JSON
            return {
                "success": False,
                "error": f"Invalid JSON in function arguments: {e}. Please provide valid JSON with all required fields.",
            }

        logger.info(
            f"[{self.get_provider_name().upper()}] Function call requested: {function_name}({function_args})"
        )

        if not self.function_manager:
            logger.error(
                f"[{self.get_provider_name().upper()}] Function call requested but no FunctionManager available"
            )
            return {"success": False, "error": "Function calling not supported"}

        result = await self.function_manager.execute(function_name, function_args)
        if logger.isEnabledFor(logging.DEBUG):
            logger.debug(
                "[%s] Function result: %s",
                self.get_provider_name().upper(),
                format_function_result_for_debug(result),
            )

        return result
