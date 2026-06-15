"""Unified Agent Provider using OpenAI Agents SDK.

This provider replaces the separate OpenAI, Kimi, and Custom providers with a unified
implementation that leverages the OpenAI Agents SDK for:
- Multi-provider support via base_url configuration
- Automatic tool/function calling
- Streaming responses
- Session management

All OpenAI-compatible APIs (OpenAI, Kimi/Moonshot, DeepSeek, Ollama, etc.) are supported
through the same codebase by configuring the appropriate base_url.
"""

import asyncio
import json
import logging
from collections.abc import AsyncIterator
from typing import TYPE_CHECKING, Any

from openai import AsyncOpenAI

from alphaseek.models import Message, ProviderConfig
from alphaseek.providers.base import BaseProvider

if TYPE_CHECKING:
    from alphaseek.functions.manager import FunctionManager

logger = logging.getLogger(__name__)

MAX_TOOL_RESULT_CHARS = 50_000
DEFAULT_MAX_TOOL_TURNS = 12
MAX_TOOL_TURNS = DEFAULT_MAX_TOOL_TURNS


def _stringify_for_size(value: Any) -> str:
    """Serialize a tool result for size checks without failing on custom objects."""
    try:
        return json.dumps(value, ensure_ascii=False, default=str)
    except (TypeError, ValueError):
        return str(value)


def _truncate_large_strings(value: Any, max_string_chars: int) -> Any:
    """Recursively truncate large strings while preserving container shape."""
    if isinstance(value, str):
        if len(value) <= max_string_chars:
            return value
        omitted = len(value) - max_string_chars
        return f"{value[:max_string_chars]}\n\n[truncated {omitted} characters]"

    if isinstance(value, list):
        return [_truncate_large_strings(item, max_string_chars) for item in value]

    if isinstance(value, tuple):
        return [_truncate_large_strings(item, max_string_chars) for item in value]

    if isinstance(value, dict):
        return {key: _truncate_large_strings(item, max_string_chars) for key, item in value.items()}

    return value


def _truncate_tool_result(result: Any, max_chars: int = MAX_TOOL_RESULT_CHARS) -> Any:
    """Bound tool output before returning it to the model context."""
    original = _stringify_for_size(result)
    if len(original) <= max_chars:
        return result

    string_cap = max(500, min(10_000, max_chars // 4))

    while True:
        truncated = _truncate_large_strings(result, string_cap)
        if isinstance(truncated, dict):
            truncated = {
                **truncated,
                "truncated": True,
                "original_size_chars": len(original),
                "max_result_chars": max_chars,
            }
        else:
            truncated = {
                "success": True,
                "truncated": True,
                "original_size_chars": len(original),
                "max_result_chars": max_chars,
                "result": truncated,
            }

        if len(_stringify_for_size(truncated)) <= max_chars or string_cap <= 500:
            break
        string_cap //= 2

    if len(_stringify_for_size(truncated)) <= max_chars:
        return truncated

    preview_len = max(0, max_chars - 500)
    success = result.get("success", True) if isinstance(result, dict) else True
    return {
        "success": success,
        "truncated": True,
        "original_size_chars": len(original),
        "max_result_chars": max_chars,
        "preview": original[:preview_len],
        "error": "Tool result exceeded the safe context budget and was truncated.",
    }


def _resolve_max_tool_turns(value: Any, default: int = DEFAULT_MAX_TOOL_TURNS) -> int:
    """Resolve a configured tool-turn budget for Agents SDK runs."""
    if value is None:
        return default

    try:
        max_tool_turns = int(value)
    except (TypeError, ValueError):
        logger.warning("Invalid max_tool_turns value %r; using default %d", value, default)
        return default

    if max_tool_turns <= 0:
        logger.warning("Invalid max_tool_turns value %r; using default %d", value, default)
        return default

    return max_tool_turns


try:
    from agents import (
        Agent,
        FunctionTool,
        ModelSettings,
        OpenAIChatCompletionsModel,
        OpenAIResponsesModel,
        Runner,
        set_default_openai_api,
        set_default_openai_client,
        set_tracing_disabled,
    )

    HAS_AGENTS_SDK = True
except ImportError:
    HAS_AGENTS_SDK = False
    Agent = None  # type: ignore[assignment,misc]
    FunctionTool = None  # type: ignore[assignment,misc]
    ModelSettings = None  # type: ignore[assignment,misc]
    OpenAIChatCompletionsModel = None  # type: ignore[assignment,misc]
    OpenAIResponsesModel = None  # type: ignore[assignment,misc]
    Runner = None  # type: ignore[assignment,misc]
    set_default_openai_api = None  # type: ignore[assignment]
    set_default_openai_client = None  # type: ignore[assignment]
    set_tracing_disabled = None  # type: ignore[assignment]
    logger.warning("openai-agents package not available")

# Provider-specific configurations
PROVIDER_CONFIGS: dict[str, dict[str, Any]] = {
    "openai": {
        "base_url": "https://api.openai.com/v1",
        "default_model": "gpt-4o",
        "available_models": [
            "gpt-4",
            "gpt-4-turbo",
            "gpt-4-turbo-preview",
            "gpt-4o",
            "gpt-4o-mini",
            "gpt-3.5-turbo",
            "gpt-3.5-turbo-16k",
            "o1",
            "o1-mini",
            "o1-preview",
            "o3",
            "o3-mini",
        ],
    },
    "kimi": {
        "base_url": "https://api.moonshot.cn/v1",
        "default_model": "kimi-k2.5",
        "available_models": [
            "kimi-k2.5",
            "moonshot-v1-8k",
            "moonshot-v1-32k",
            "moonshot-v1-128k",
        ],
        # Kimi-specific: disable thinking mode for tool calling
        "extra_body": {"thinking": {"type": "disabled"}},
    },
    "anthropic": {
        "base_url": "https://api.anthropic.com/v1",
        "default_model": "claude-3-5-sonnet-20241022",
        "available_models": [
            "claude-3-5-sonnet-20241022",
            "claude-3-opus-20240229",
            "claude-3-sonnet-20240229",
            "claude-3-haiku-20240307",
        ],
    },
    "custom": {
        "base_url": None,  # Must be provided in config
        "default_model": None,
        "available_models": [],
    },
}


class AgentProvider(BaseProvider):
    """Unified provider using OpenAI Agents SDK.

    Supports all OpenAI-compatible APIs through a single implementation:
    - OpenAI (default)
    - Kimi/Moonshot AI
    - Anthropic Claude (via compatible API)
    - Custom APIs (Ollama, vLLM, etc.)

    Key features:
    - Automatic tool/function calling via Agents SDK
    - Streaming responses
    - Multi-turn conversations
    - Provider-specific optimizations (e.g., Kimi thinking mode)
    """

    def __init__(self, config: ProviderConfig, function_manager: "FunctionManager | None" = None):
        """Initialize the unified agent provider.

        Args:
            config: Provider configuration (provider, model, api_key, base_url, endpoint_url)
            function_manager: Optional FunctionManager for tool registration
        """
        self._apply_provider_defaults(config)

        super().__init__(config, function_manager)
        self.max_tool_turns = _resolve_max_tool_turns(
            config.extra_params.get("max_tool_turns"),
            default=DEFAULT_MAX_TOOL_TURNS,
        )

        if not HAS_AGENTS_SDK:
            logger.warning("OpenAI Agents SDK not available, using mock responses")
            self._client = None
            self._agent = None
            return

        self._client = AsyncOpenAI(
            api_key=config.api_key,
            base_url=config.base_url,
        )

        set_default_openai_client(self._client)
        set_tracing_disabled(True)

        tools = self._build_tools_from_function_manager()

        provider_config = PROVIDER_CONFIGS.get(config.provider, {})
        extra_body = provider_config.get("extra_body")

        model_settings = ModelSettings(
            temperature=config.temperature,
            max_tokens=config.max_tokens,
        )

        if extra_body:
            model_settings.extra_body = extra_body

        model = self._create_model(config)

        self._agent = Agent(
            name="alphaseek-agent",
            model=model,
            tools=tools,
            model_settings=model_settings,
        )

        api_type = "responses" if self._is_responses_endpoint(config) else "chat_completions"
        logger.info(
            f"[AGENT-PROVIDER] Initialized for {config.provider} with model {config.model}, "
            f"endpoint={api_type}, {len(tools)} tool(s), max_tool_turns={self.max_tool_turns}"
        )

    def _is_responses_endpoint(self, config: ProviderConfig) -> bool:
        """Check if the endpoint is a Responses API endpoint."""
        endpoint = config.endpoint_url or "/v1/chat/completions"
        return "responses" in endpoint.lower()

    def _create_model(self, config: ProviderConfig) -> Any:
        """Create the appropriate model based on endpoint configuration.

        Args:
            config: Provider configuration with endpoint_url

        Returns:
            OpenAIChatCompletionsModel or OpenAIResponsesModel instance
        """
        assert self._client is not None
        if self._is_responses_endpoint(config):
            set_default_openai_api("responses")
            return OpenAIResponsesModel(
                model=config.model,
                openai_client=self._client,
            )
        else:
            set_default_openai_api("chat_completions")
            return OpenAIChatCompletionsModel(
                model=config.model,
                openai_client=self._client,
            )

    def _apply_provider_defaults(self, config: ProviderConfig) -> None:
        """Apply provider-specific default configurations.

        Args:
            config: Provider configuration to update in-place
        """
        provider_config = PROVIDER_CONFIGS.get(config.provider, {})

        # Set default base_url if not provided
        if not config.base_url and provider_config.get("base_url"):
            config.base_url = provider_config["base_url"]

        # Validate custom provider has base_url
        if config.provider == "custom" and not config.base_url:
            raise ValueError("base_url must be specified for custom provider")

    def _build_tools_from_function_manager(self) -> list[Any]:
        """Convert FunctionManager functions to Agents SDK FunctionTool objects.

        Returns:
            List of FunctionTool instances for the Agent
        """
        if not self.function_manager:
            return []

        tools = []
        for func_info in self.function_manager.functions.values():
            tool = self._create_function_tool(func_info)
            tools.append(tool)

        logger.debug(f"[AGENT-PROVIDER] Built {len(tools)} tools from FunctionManager")
        return tools

    def _create_function_tool(self, func_info: dict[str, Any]) -> Any:
        """Create a FunctionTool from FunctionManager function info.

        Args:
            func_info: Function info dict with name, description, parameters, implementation

        Returns:
            FunctionTool instance
        """
        name = func_info["name"]
        description = func_info["description"]
        parameters = func_info["parameters"]

        async def invoke_tool(ctx: Any, args_json: str) -> Any:
            """Invoke the tool with parsed arguments."""
            try:
                args = json.loads(args_json) if args_json else {}
            except json.JSONDecodeError as e:
                return {"success": False, "error": f"Invalid JSON arguments: {e}"}

            logger.info(f"[AGENT-PROVIDER] Tool call: {name}({args})")

            assert self.function_manager is not None
            result = await self.function_manager.execute(name, args)
            result = _truncate_tool_result(result, max_chars=MAX_TOOL_RESULT_CHARS)

            result_size = len(_stringify_for_size(result))
            logger.debug(
                "[AGENT-PROVIDER] Tool result: name=%s size_chars=%d truncated=%s",
                name,
                result_size,
                isinstance(result, dict) and result.get("truncated") is True,
            )
            return result

        return FunctionTool(
            name=name,
            description=description,
            params_json_schema=parameters,
            on_invoke_tool=invoke_tool,
            strict_json_schema=False,  # Allow flexible schemas
        )

    async def send_message(self, messages: list[Message]) -> AsyncIterator[tuple[int, str]]:
        """Send messages and stream response using Agents SDK.

        Args:
            messages: List of conversation messages

        Yields:
            Tuples of (choice_index, content_chunk)
        """
        if not self._client or not self._agent:
            for response in self._mock_response(messages):
                yield (0, response)
            return

        # Convert messages to input format
        input_text = self._build_input_from_messages(messages)

        # Update agent instructions from system message if present
        system_prompt = self._extract_system_prompt(messages)
        if system_prompt:
            self._agent.instructions = system_prompt

        try:
            result = Runner.run_streamed(
                self._agent,
                input_text,
                max_turns=self.max_tool_turns,
            )

            async for event in result.stream_events():
                event_type = type(event).__name__

                if event_type == "RawResponsesStreamEvent":
                    if hasattr(event, "data") and hasattr(event.data, "delta"):
                        delta = event.data.delta
                        if hasattr(delta, "content") and delta.content:
                            yield (0, delta.content)

                elif event_type == "RunItemStreamEvent" and hasattr(event, "item"):
                    item = event.item
                    item_type = type(item).__name__

                    if item_type == "MessageOutputItem" and hasattr(item, "raw_item"):
                        raw = item.raw_item
                        raw_content = getattr(raw, "content", None)
                        if raw_content:
                            for content_block in raw_content:
                                if hasattr(content_block, "text"):
                                    yield (0, content_block.text)

            if result.is_complete:
                final = result.final_output
                if final and not isinstance(final, str):
                    final = str(final)

        except Exception as e:
            logger.error(f"[AGENT-PROVIDER] Streaming error: {e}", exc_info=True)
            raise

    def _build_input_from_messages(self, messages: list[Message]) -> str:
        """Build input text from conversation messages.

        For multi-turn conversations, we concatenate user/assistant messages
        to provide context. The last user message is the primary input.

        Args:
            messages: List of conversation messages

        Returns:
            Input string for the agent
        """
        # Filter out system messages (handled separately as instructions)
        conversation = [m for m in messages if m.role != "system"]

        if not conversation:
            return "Hello"

        # If only one message, use it directly
        if len(conversation) == 1:
            return conversation[-1].content or "Hello"

        # For multi-turn, build a conversation context
        parts = []
        for msg in conversation:
            role = "User" if msg.role == "user" else "Assistant"
            parts.append(f"{role}: {msg.content}")

        return "\n\n".join(parts)

    def _extract_system_prompt(self, messages: list[Message]) -> str | None:
        """Extract system prompt from messages.

        Args:
            messages: List of conversation messages

        Returns:
            System prompt content or None
        """
        for msg in messages:
            if msg.role == "system":
                return msg.content
        return None

    def _mock_response(self, messages: list[Message]) -> list[str]:
        """Generate mock response when Agents SDK is not available.

        Args:
            messages: List of messages

        Returns:
            List with mock response
        """
        if not messages:
            return [
                f"Hello! I'm a mock agent ({self.config.provider}). "
                "Install openai-agents for full functionality."
            ]

        last_message = messages[-1].content
        return [
            f"I received: '{last_message[:50]}...' "
            f"This is a mock response from {self.config.provider} provider. "
            "Install openai-agents package for actual API calls."
        ]

    def validate_api_key(self) -> bool:
        """Validate API key with the provider.

        Returns:
            True if API key is valid, False otherwise
        """
        if not self._client:
            logger.warning("Cannot validate API key: Agents SDK not available")
            return bool(self.config.api_key)

        try:
            # Run a quick validation by listing models
            loop = asyncio.new_event_loop()
            try:
                asyncio.set_event_loop(loop)
                loop.run_until_complete(self._client.models.list())
                return True
            finally:
                loop.close()
        except Exception as e:
            logger.error(f"API key validation failed: {e}")
            return False

    def list_models(self) -> list[str]:
        """List available models for this provider.

        Returns:
            List of model names
        """
        provider_config = PROVIDER_CONFIGS.get(self.config.provider, {})
        available = provider_config.get("available_models", [])

        if available:
            return available

        # For custom providers, try to fetch from API
        if self._client and self.config.provider == "custom":
            try:
                loop = asyncio.new_event_loop()
                try:
                    asyncio.set_event_loop(loop)
                    response = loop.run_until_complete(self._client.models.list())
                    return [m.id for m in response.data]
                finally:
                    loop.close()
            except Exception as e:
                logger.warning(f"Failed to list models: {e}")

        # Fallback to configured model
        return [self.config.model] if self.config.model else []
