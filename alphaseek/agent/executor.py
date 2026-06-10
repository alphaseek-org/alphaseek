"""Agent execution for Alphaseek.

This module provides the AgentExecutor which runs agents remotely
using Flame's distributed runtime. All agent execution in Alphaseek
goes through this module.

Public API:
    - AgentExecutor: High-level executor for bridges (CLI, GitHub, etc.)

Usage:
    from alphaseek.agent import AgentExecutor

    # Create executor with config and optional session_id
    executor = AgentExecutor(config, session_id="my-session-123")

    # Send messages and get responses
    for choice_idx, chunk, is_complete in executor.send_message("Hello"):
        print(chunk, end="")

    # Clean up
    executor.close()

Security Model:
    - Filesystem is sandboxed to the executor's working directory
    - Only read_fs and write_fs (if enabled) work within the sandbox
    - HTTP functions have full network access
    - Skills are auto-downloaded from xflops/skills repo if needed
"""

from __future__ import annotations

import asyncio
import logging
from collections.abc import Iterator
from datetime import datetime
from typing import TYPE_CHECKING, Any

from flamepy import FlameError, FlameErrorCode
from flamepy.runner import Runner

if TYPE_CHECKING:
    from alphaseek.config import Config
    from alphaseek.models import AgentSessionContext, Message
logger = logging.getLogger(__name__)

# Optional skill manager support
_SkillManager: Any = None
_SKILLS_AVAILABLE = False
try:
    from alphaseek.skills.manager import SkillManager as _SkillManagerClass

    _SkillManager = _SkillManagerClass
    _SKILLS_AVAILABLE = True
except ImportError:
    pass


# =============================================================================
# Internal Implementation Classes (not part of public API)
# =============================================================================


class _RunnerError(Exception):
    """Raised when a remote runner operation fails.

    Attributes:
        code: FlameErrorCode indicating the type of error
        message: Human-readable error message
    """

    def __init__(self, message: str, code: FlameErrorCode | None = None):
        super().__init__(message)
        self.code = code
        self.message = message

    @classmethod
    def from_flame_error(cls, error: FlameError) -> _RunnerError:
        """Create a _RunnerError from a FlameError."""
        return cls(str(error), error.code)


class _RemoteAgent:
    """Agent that runs on Flame executors (internal).

    Supports loading conversation history from Flame's distributed cache
    via ObjectRef for on-demand message loading.
    """

    def __init__(self, context: AgentSessionContext):
        """Initialize _RemoteAgent.

        Args:
            context: AgentSessionContext with session info and managers
        """
        self._context = context
        self._loaded_messages: list[dict[str, Any]] | None = None  # Cached loaded messages

        # Debug: Log context state on remote agent creation
        logger.debug(
            f"[REMOTE-AGENT] Context received - session_id={context.session_id}, "
            f"messages_ref={'set' if context.messages_ref else 'None'}"
        )

        # Set custom session context for Flame to use Alphaseek's session ID
        if context.session_id:
            from flamepy.runner.types import SessionContext

            self._session_context = SessionContext(
                session_id=context.session_id,
                application_name="alphaseek-agent",
            )

    def _load_messages_from_ref(self) -> list[dict[str, Any]]:
        """Load messages from Flame cache using ObjectRef.

        Returns:
            List of message dictionaries loaded from the cache

        Note:
            Messages are cached after first load to avoid repeated network calls.
        """
        if self._loaded_messages is not None:
            return self._loaded_messages

        if not self._context.has_messages_ref():
            self._loaded_messages = []
            return self._loaded_messages

        try:
            from flamepy.core import get_object

            logger.debug(
                f"[REMOTE-AGENT] Loading messages from ObjectRef: {self._context.messages_ref.key}"
            )
            messages_data = get_object(self._context.messages_ref)

            # messages_data is {"messages": [Message.to_dict(), ...]}
            loaded = messages_data.get("messages", [])
            self._loaded_messages = loaded
            logger.info(f"[REMOTE-AGENT] Loaded {len(loaded)} messages from Flame cache")
            return loaded

        except Exception as e:
            logger.warning(f"[REMOTE-AGENT] Failed to load messages from ObjectRef: {e}")
            self._loaded_messages = []
            return []

    def _build_functions_prompt(self, function_manager: Any) -> str | None:
        """Build the functions section of system prompt.

        Args:
            function_manager: FunctionManager instance

        Returns:
            Functions prompt section or None if no functions available
        """
        if not function_manager or not function_manager.list_functions():
            return None

        functions = function_manager.list_functions()

        # Build function list
        function_items = []
        for func_name in functions:
            func_info = function_manager.get_function_info(func_name)
            if func_info:
                function_items.append(f"- **{func_name}**: {func_info['description']}")

        functions_list = "\n".join(function_items)

        functions_section = f"""

## Available Functions

**CRITICAL:** ALWAYS use these built-in functions instead of writing Python code or importing libraries.

You have access to the following functions to interact with the system:

{functions_list}

**Usage Rules:**
1. ALWAYS use these functions first - do NOT write Python code or import libraries
2. When users ask you to read/write files, make HTTP requests, or access environment variables, use these functions directly
3. The functions are available through OpenAI function calling - call them directly and receive execution results
4. Only suggest writing code if the task is truly beyond the available functions' capabilities

**⚠️ LARGE FILE WRITES (IMPORTANT):**
When writing files larger than ~4KB, you MUST use chunked writes to avoid truncation:
1. First call: `write_file(path="file.md", content="<first ~4KB chunk>")`
2. Then call: `append_file(path="file.md", content="<next ~4KB chunk>")`
3. Repeat `append_file` for remaining chunks
Split content at logical boundaries (paragraphs, sections). Each chunk should be under 4KB.

**⚠️ DISTRIBUTED EXECUTION WARNING:**
Filesystem functions (`read_file`, `write_file`, `github_clone`) operate on YOUR LOCAL filesystem only.
If you clone a repo and then spawn a remote agent (via `assign_tasks`), the remote agent CANNOT access
those files because it runs on a different machine. Solutions:
- Have remote agents clone repos themselves if they need file access
- Pass file CONTENTS (not paths) to remote agents
- Do all file operations in a single agent context"""

        logger.debug(f"Added {len(functions)} function(s) to system prompt")
        return functions_section

    def _build_skills_prompt(self) -> str | None:
        """Build the skills section of system prompt.

        Returns:
            Skills prompt section or None if no skills available
        """
        skill_manager = self._context.skill_manager
        if not skill_manager:
            return None

        skills = skill_manager.list_skills(enabled_only=True)
        if not skills:
            return None

        # Build skill items
        skill_items = []
        for skill in skills:
            skill_entry = f"### {skill.metadata.name}\n{skill.metadata.description}\n"

            if skill.metadata.tags:
                skill_entry += f"\n**Tags:** {', '.join(skill.metadata.tags)}\n"

            skill_entry += f'\n**Access:** Use `load_skill(name="{skill.id}")` to read the full skill documentation'
            skill_items.append(skill_entry)

        skills_list = "\n\n".join(skill_items)

        skills_section = f"""

## Available Skills

**IMPORTANT:** Skills are essential capabilities that extend your functionality. You should actively use these skills when they are relevant to the user's task.

You have access to the following skills:

{skills_list}

**Usage Guidelines:**
- When a task matches a skill's purpose, **immediately** call `load_skill()` to get full instructions
- Use the skill's ID (shown above) with the load_skill() function
- Follow the instructions in the skill documentation exactly
- Skills provide step-by-step instructions for completing tasks"""

        logger.debug(f"Added {len(skills)} skill(s) to system prompt")
        return skills_section

    def _get_team_manager(self) -> Any:
        """Get team manager, creating on-demand if needed.

        Returns:
            TeamManager instance or None
        """
        team_manager = self._context.team_manager
        if team_manager is not None:
            return team_manager

        # Create on-demand as fallback
        try:
            from alphaseek.team import TeamManager

            config = self._context.get_config()
            team_path = getattr(config, "team_path", None)
            discovery_paths = [team_path] if team_path else None
            team_manager = TeamManager(discovery_paths=discovery_paths, config=config)
            logger.info("[REMOTE-AGENT] Created TeamManager on-demand")
            return team_manager
        except Exception as e:
            logger.warning(f"[REMOTE-AGENT] Failed to create TeamManager: {e}")
            return None

    def _build_team_prompt(self, team_manager: Any) -> str | None:
        """Build the team context section of system prompt.

        Args:
            team_manager: TeamManager instance

        Returns:
            Team context prompt section or None
        """
        if not team_manager:
            return None

        try:
            team_context = team_manager.get_team_context()
            if team_context:
                logger.debug("Added team context to system prompt")
                return f"\n\n{team_context}"
        except Exception as e:
            logger.warning(f"Failed to add team context: {e}")

        return None

    def _build_member_prompt(self, team_manager: Any, member_name: str | None) -> str | None:
        """Build the member-specific section of system prompt.

        Args:
            team_manager: TeamManager instance
            member_name: Member name to load context for (or None)

        Returns:
            Member context prompt section or None
        """
        if not team_manager or not member_name:
            return None

        try:
            member_obj = team_manager.get_member(member_name)
            if not member_obj:
                return None

            member_intro = member_obj.get_full_intro()
            member_section = f"""

## Your Role

You are now responding as **{member_obj.metadata.name}** ({member_obj.metadata.role}).

### Member Profile
{member_intro}

### Instructions
- Complete tasks based on the role and expertise described above
- Respond in character as {member_obj.metadata.name}
- Be concise and focused on the task"""

            logger.info(f"[REMOTE-AGENT] Added member context for {member_name}")
            return member_section
        except Exception as e:
            logger.warning(f"[REMOTE-AGENT] Failed to load member context: {e}")
            return None

    def _build_system_prompt(self, function_manager: Any, member_name: str | None = None) -> str:
        """Build system prompt including function capabilities, skills, and optional member context.

        Args:
            function_manager: FunctionManager instance
            member_name: Optional member name to include role-specific context

        Returns:
            Complete system prompt with function, skill, and member instructions
        """
        config = self._context.get_config()
        prompt_parts: list[str] = []

        # 1. Base prompt from config
        base_prompt = getattr(config, "system_prompt", "") or ""
        if base_prompt:
            prompt_parts.append(base_prompt)

        # 2. Provider-specific instructions
        provider_name = getattr(config, "provider", "")
        if provider_name == "kimi":
            prompt_parts.append("""

**IMPORTANT FOR TOOL USAGE:**
- When you need to use a function/tool, call it directly using tool_calls - don't describe what you'll do first
- Don't say 'Let me check...' or 'I'll fetch...' - just call the tool immediately
- After getting tool results, provide the final answer to the user
- NEVER show tool call syntax or internal details to the user""")

        # 3. Bridge-specific formatting instructions
        bridge_configs = getattr(config, "_bridge_configs", None) or []
        if bridge_configs:
            response_format_prompt = bridge_configs[0].get("response_format_prompt")
            if response_format_prompt:
                prompt_parts.append(f"\n{response_format_prompt}")

        # 4. Functions section
        functions_prompt = self._build_functions_prompt(function_manager)
        if functions_prompt:
            prompt_parts.append(functions_prompt)

        # 5. Skills section
        skills_prompt = self._build_skills_prompt()
        if skills_prompt:
            prompt_parts.append(skills_prompt)

        # 6. Team and member context
        team_manager = self._get_team_manager()
        if team_manager:
            team_prompt = self._build_team_prompt(team_manager)
            if team_prompt:
                prompt_parts.append(team_prompt)

            member_prompt = self._build_member_prompt(team_manager, member_name)
            if member_prompt:
                prompt_parts.append(member_prompt)

        enhanced_prompt = "".join(prompt_parts)
        logger.debug(f"System prompt built (length: {len(enhanced_prompt)} chars)")
        return enhanced_prompt

    def _create_components(self, member_name: str | None = None) -> tuple[Any, Any]:
        """Create fresh FunctionManager and Provider instances.

        Creates fresh instances on each call to avoid serialization issues
        with unpicklable objects (httpx clients, thread locks, etc.).

        Args:
            member_name: Optional member name to load role-specific model

        Returns:
            Tuple of (function_manager, provider)
        """
        from alphaseek.functions.manager import FunctionManager
        from alphaseek.models import ProviderConfig
        from alphaseek.providers import get_provider

        logger.debug(f"[REMOTE-AGENT] Creating components (member={member_name})")

        config = self._context.get_config()

        # Ensure token registry is populated (may be empty after serialization)
        if not getattr(config, "_token_registry", None):
            try:
                from alphaseek.functions.tokens import extract_tokens_from_bridge_configs

                bridge_configs = config.get_bridge_configs()
                if bridge_configs:
                    config._token_registry = extract_tokens_from_bridge_configs(bridge_configs)
                    logger.debug(
                        f"[REMOTE-AGENT] Token registry populated with {len(config._token_registry)} token(s)"
                    )
            except Exception as e:
                logger.warning(f"[REMOTE-AGENT] Failed to populate token registry: {e}")

        # Create function manager with context
        logger.info(
            f"[REMOTE-AGENT] Creating FunctionManager - messages_ref="
            f"{'set:' + self._context.messages_ref.key if self._context.messages_ref and hasattr(self._context.messages_ref, 'key') else 'None'}"
        )
        function_manager = FunctionManager(self._context)

        # Select model based on member's role tags (if member specified)
        model_config = None
        if member_name and self._context.team_manager:
            try:
                member = self._context.team_manager.get_member(member_name)
                if member and member.role and member.role.metadata.model_tags:
                    role_tags = member.role.metadata.model_tags
                    model_config = config.get_random_model_for_tags(role_tags)
                    logger.info(
                        f"[REMOTE-AGENT] Selected model '{model_config.name}' "
                        f"(tags: {model_config.tags}) for member '{member_name}'"
                    )
            except Exception as e:
                logger.warning(f"[REMOTE-AGENT] Failed to get member model: {e}")

        # Fallback to default model selection
        if model_config is None:
            model_config = config.get_random_model()
            logger.info(f"[REMOTE-AGENT] Using default model: {model_config.name}")

        # Create provider config with the model and endpoint URL
        provider_config = ProviderConfig(
            provider=config.provider,  # type: ignore
            model=model_config.model,
            api_key=config.api_key,
            base_url=config.base_url,
            endpoint_url=model_config.endpoint,
            temperature=config.temperature,
            max_tokens=config.max_tokens,
        )

        logger.info(
            f"[REMOTE-AGENT] Using model: {model_config.name} ({model_config.model}) "
            f"endpoint: {model_config.endpoint}"
        )

        # Create provider with function manager
        provider = get_provider(provider_config, function_manager)
        logger.info(
            f"[REMOTE-AGENT] Provider created: {provider_config.provider}/{provider_config.model}"
        )

        return function_manager, provider

    def chat(self, messages: list[dict[str, Any]], member: str | None = None) -> str:
        """Process chat messages and return response.

        If messages_ref is set, loads existing conversation history from Flame cache
        and merges with the provided messages. This enables on-demand loading of
        session history in distributed execution.

        Args:
            messages: List of message dictionaries with 'role' and 'content'
                     (typically just the new user message)
            member: Optional member name to use role-specific model and context

        Returns:
            Response string from the agent
        """
        return asyncio.run(self._chat_async(messages, member))

    async def _chat_async(self, messages: list[dict[str, Any]], member: str | None = None) -> str:
        from alphaseek.models import Message

        logger.info(f"[REMOTE-AGENT] chat() called with member={member}")

        function_manager, provider = self._create_components(member_name=member)

        cached_messages = self._load_messages_from_ref()

        all_input_messages = cached_messages + messages
        logger.debug(
            f"[REMOTE-AGENT] Merged messages: {len(cached_messages)} cached + "
            f"{len(messages)} new = {len(all_input_messages)} total"
        )

        msg_objects = [Message.from_dict(m) for m in all_input_messages]

        logger.debug(f"[REMOTE-AGENT] Processing {len(msg_objects)} message(s)")

        all_messages: list[Message] = []

        system_prompt = self._build_system_prompt(function_manager, member_name=member)
        if system_prompt:
            logger.debug(f"Adding system prompt ({len(system_prompt)} chars)")
            all_messages.append(
                Message(
                    role="system",
                    content=system_prompt,
                    timestamp=datetime.now(),
                )
            )

        all_messages.extend(msg_objects)

        logger.info(f"[REMOTE-AGENT] Sending {len(all_messages)} message(s) to provider")

        response_parts: list[str] = []
        async for choice_idx, chunk in provider.send_message(all_messages):
            if choice_idx == 0:
                response_parts.append(chunk)

        response = "".join(response_parts)
        logger.debug(f"[REMOTE-AGENT] Response length: {len(response)} chars")
        return response

    def get_state(self) -> dict[str, Any]:
        """Get current agent state for persistence.

        Returns:
            Dictionary containing serializable agent state
        """
        loaded_count = len(self._loaded_messages) if self._loaded_messages else 0
        return {
            "message_count": loaded_count,
            "has_messages_ref": self._context.has_messages_ref(),
        }


def _remote_agent_chat(
    context: AgentSessionContext,
    messages: list[dict[str, Any]],
    member: str | None = None,
) -> str:
    """Stateless Flame entrypoint for remote agent chat.

    The full AgentSessionContext is passed per invocation so autoscaled workers
    have the session id, cached message ref, token/config state, and team/member
    context needed for nested task execution.
    """
    agent = _RemoteAgent(context)
    return agent.chat(messages, member)


def _build_remote_agent_chat_function(
    session_id: str | None,
    application_name: str,
) -> Any:
    """Build an autoscale-capable callable scoped to an optional Flame session."""

    def remote_agent_chat(
        context: AgentSessionContext,
        messages: list[dict[str, Any]],
        member: str | None = None,
    ) -> str:
        return _remote_agent_chat(context, messages, member)

    if session_id:
        from flamepy.runner.types import SessionContext

        remote_agent_chat._session_context = SessionContext(  # type: ignore[attr-defined]
            session_id=session_id,
            application_name=application_name,
        )

    return remote_agent_chat


class _RemoteAgentService:
    """Wrapper for remote agent invocations (internal)."""

    def __init__(self, service: Any, runner: Any, context: AgentSessionContext):
        """Initialize _RemoteAgentService.

        Args:
            service: Flame RunnerService object
            runner: Parent Flame Runner
            context: AgentSessionContext to pass into each stateless invocation
        """
        self._service = service
        self._runner = runner
        self._context = context

    def chat(self, messages: list[Message], member: str | None = None) -> str:
        """Send messages and get response synchronously.

        Args:
            messages: List of Message objects
            member: Optional member name to use role-specific model

        Returns:
            Response string from the remote agent

        Raises:
            _RunnerError: If remote execution returns None or fails
        """
        messages_data = [m.to_dict() for m in messages]
        future = self._service(self._context, messages_data, member)

        try:
            result = future.get()
        except TypeError as e:
            # flamepy raises TypeError when trying to decode None result
            # This typically indicates the remote executor failed or returned nothing
            raise _RunnerError(
                f"Remote agent execution failed: {e}. "
                "This may indicate a failure on the remote executor, "
                "rate limiting, or the model returned no response."
            ) from e

        # Handle None result from remote execution (defensive check)
        if result is None:
            raise _RunnerError(
                "Remote agent execution returned None. "
                "This may indicate a failure on the remote executor or rate limiting."
            )

        return result

    def chat_async(self, messages: list[Message], member: str | None = None) -> Any:
        """Send messages and return future for async handling.

        Args:
            messages: List of Message objects
            member: Optional member name to use role-specific model

        Returns:
            ObjectFuture that resolves to response string
        """
        messages_data = [m.to_dict() for m in messages]
        return self._service(self._context, messages_data, member)


class _RemoteAgentRunner:
    """Manages remote agent execution via Flame (internal)."""

    def __init__(self, app_name: str = "alphaseek-agent", fail_if_exists: bool = False):
        """Initialize _RemoteAgentRunner.

        Args:
            app_name: Application name for Flame deployment
            fail_if_exists: If True, raise error when app exists;
                           if False (default), skip registration silently

        Raises:
            _RunnerError: If runner initialization fails
        """
        self.app_name = app_name
        self._runner: Runner | None = None
        self._services: dict[str, _RemoteAgentService] = {}

        logger.debug(f"[REMOTE-RUNNER] Creating Runner for app: {app_name}")
        try:
            self._runner = Runner(app_name, fail_if_exists=fail_if_exists)
            logger.info(f"[REMOTE-RUNNER] Initialized _RemoteAgentRunner for {app_name}")
        except FlameError as e:
            logger.error(f"[REMOTE-RUNNER] Flame error initializing runner: {e}")
            raise _RunnerError.from_flame_error(e) from e
        except Exception as e:
            logger.error(f"[REMOTE-RUNNER] Failed to initialize runner: {e}")
            raise _RunnerError(f"Failed to initialize runner for {app_name}: {e}") from e

    def __enter__(self) -> _RemoteAgentRunner:
        """Context manager entry (runner already started).

        Returns:
            Self
        """
        return self

    def __exit__(self, exc_type: Any, exc_val: Any, exc_tb: Any) -> None:
        """Context manager exit - calls close()."""
        self.close()

    def create_agent(
        self,
        context: AgentSessionContext,
    ) -> _RemoteAgentService:
        """Create a remote agent service.

        Args:
            context: AgentSessionContext with session info and config

        Returns:
            _RemoteAgentService for interacting with the remote agent

        Raises:
            _RunnerError: If runner has been closed or service creation fails
        """
        if self._runner is None:
            raise _RunnerError("_RemoteAgentRunner has been closed")

        logger.debug("[REMOTE-RUNNER] Creating agent")

        try:
            logger.info(
                f"[REMOTE-RUNNER] Context before agent function creation - "
                f"session_id={context.session_id}, "
                f"messages_ref={'set:' + context.messages_ref.key if context.messages_ref and hasattr(context.messages_ref, 'key') else 'None'}"
            )

            # Flame 0.6 derives statefulness from the execution object type.
            # Function execution objects are stateless and can autoscale; the
            # AgentSessionContext is passed with every invocation.
            service = self._runner.service(
                _build_remote_agent_chat_function(context.session_id, self.app_name),
                autoscale=True,
            )

            remote_service = _RemoteAgentService(service, self._runner, context)
            logger.info("[REMOTE-RUNNER] Created autoscaled remote agent function service")

            return remote_service
        except FlameError as e:
            logger.error(f"[REMOTE-RUNNER] Flame error creating agent: {e}")
            raise _RunnerError.from_flame_error(e) from e
        except Exception as e:
            logger.error(f"[REMOTE-RUNNER] Failed to create agent: {e}")
            raise _RunnerError(f"Failed to create agent service: {e}") from e

    def close(self) -> None:
        """Release runner resources without unregistering the Flame app.

        The Flame application is intentionally preserved for reuse.
        Use `alphaseek --clean-bridge-app` to explicitly remove the app.

        Safe to call multiple times (idempotent).
        """
        if self._runner:
            logger.debug(f"[REMOTE-RUNNER] Releasing runner for {self.app_name} (app preserved)")
            # Don't call self._runner.close() - that would unregister the Flame app
            self._runner = None
            logger.info(f"[REMOTE-RUNNER] Released runner for {self.app_name}")

    @property
    def is_active(self) -> bool:
        """Check if the runner is still active.

        Returns:
            True if runner is active, False if closed
        """
        return self._runner is not None


# =============================================================================
# High-level Executor API (for bridges)
# =============================================================================


class AgentExecutor:
    """High-level agent executor for bridges.

    Wraps _RemoteAgentRunner to provide a simpler interface for bridges
    (CLI, GitHub, etc.) to execute agent requests.

    This is the primary interface bridges should use for agent execution.

    Execution Model:
        Uses an autoscaled Flame Runner function service. Conversation history
        is loaded on-demand from Flame cache via messages_ref.
    """

    def __init__(
        self,
        config: Config,
        session_id: str | None = None,
        messages_ref: Any | None = None,
    ):
        """Initialize agent executor.

        Args:
            config: Alphaseek configuration
            session_id: Optional session ID to use for conversation continuity
            messages_ref: Optional ObjectRef for loading messages from Flame cache.
                         If provided, bypasses storage backend lookup.
                         Should be obtained from SessionManager.storage or IssueState.
        """
        from alphaseek.models import AgentSessionContext

        # Create skill manager (always enabled)
        skill_manager = None
        if _SKILLS_AVAILABLE and _SkillManager:
            try:
                skill_manager = _SkillManager(
                    discovery_paths=config.skills_discovery_paths,
                    max_skill_size_mb=getattr(config, "skills_max_size_mb", 10),
                )
                logger.debug(
                    f"[AGENT-EXECUTOR] SkillManager created with {len(skill_manager.list_skills())} skill(s)"
                )
            except Exception as e:
                logger.warning(f"[AGENT-EXECUTOR] Failed to create SkillManager: {e}")

        # Create team manager (always enabled)
        team_manager = None
        try:
            from alphaseek.team import TeamManager

            team_path = getattr(config, "team_path", None)
            discovery_paths = [team_path] if team_path else None
            team_manager = TeamManager(discovery_paths=discovery_paths, config=config)
            logger.debug("[AGENT-EXECUTOR] TeamManager created")
        except Exception as e:
            logger.warning(f"[AGENT-EXECUTOR] Failed to create TeamManager: {e}")

        # Populate token registry from bridge configs
        try:
            from alphaseek.functions.tokens import extract_tokens_from_bridge_configs

            bridge_configs = config.get_bridge_configs()
            if bridge_configs:
                config._token_registry = extract_tokens_from_bridge_configs(bridge_configs)
                logger.debug(
                    f"[AGENT-EXECUTOR] Token registry populated with {len(config._token_registry)} token(s)"
                )
        except Exception as e:
            logger.warning(f"[AGENT-EXECUTOR] Failed to populate token registry: {e}")

        # Store config in Flame cache to avoid duplicate serialization per invocation
        config_ref = None
        try:
            from flamepy.core import put_object

            config_ref = put_object(
                f"config:{session_id or 'default'}",
                config.to_serializable_dict(),
            )
            logger.debug(f"[AGENT-EXECUTOR] Stored config in Flame cache: {config_ref.key}")
        except Exception as e:
            logger.warning(f"[AGENT-EXECUTOR] Failed to store config in Flame cache: {e}")

        # Create context with config_ref for remote execution (avoids duplicate put_object)
        self._context = AgentSessionContext(
            session_id=session_id,
            messages_ref=messages_ref,
            config_ref=config_ref,
            config=config,
            skill_manager=skill_manager,
            team_manager=team_manager,
        )

        # Use provided messages_ref directly (recommended for bridges)
        # This avoids creating a new AgentStorageBackend instance with empty cache
        if messages_ref:
            logger.debug(f"[AGENT-EXECUTOR] Using provided messages_ref: {messages_ref.key}")

        # Initialize runner (reuses existing Flame app if present).
        # Flame 0.6 treats object instances as fixed stateful services.
        self._runner = _RemoteAgentRunner(config.runtime_name)
        self._agent_service = self._runner.create_agent(self._context)

        # Log messages_ref status
        logger.info(
            f"[AGENT-EXECUTOR] Initialized with session={self._context.session_id or 'new'}, "
            f"messages_ref={'set:' + messages_ref.key if messages_ref and hasattr(messages_ref, 'key') else 'None'}"
        )

    @property
    def context(self) -> AgentSessionContext:
        """Get the agent session context."""
        return self._context

    def send_message(
        self, content: str, member: str | None = None
    ) -> Iterator[tuple[int, str, bool]]:
        """Send a message and get response.

        The remote agent loads existing conversation history from Flame cache
        via messages_ref. This method only sends the new user message, which
        gets merged with the cached history by the remote agent.

        Note: Flame execution is not streaming - we get the full response
        and yield it as a single chunk. The caller is responsible for
        appending messages to the session.

        Args:
            content: User message content
            member: Optional member name to use role-specific model and context

        Yields:
            Tuples of (choice_index, content_chunk, is_complete)
        """
        from alphaseek.models import Message

        # Create user message for sending to remote agent
        user_msg = Message(role="user", content=content, timestamp=datetime.now())

        # Send only the new user message to remote agent
        # The remote agent will load existing history from messages_ref
        logger.debug(f"[AGENT-EXECUTOR] Sending message to remote agent (member={member})")
        response = self._agent_service.chat([user_msg], member=member)

        # Yield response as single chunk (Flame doesn't support streaming yet)
        yield (0, response, False)
        yield (0, "", True)

    def set_session_id(self, session_id: str) -> None:
        """Update the session ID in the context.

        Args:
            session_id: New session ID
        """
        self._context.session_id = session_id
        logger.debug(f"[AGENT-EXECUTOR] Updated session_id to {session_id}")

    def close(self) -> None:
        """Release executor resources.

        Note: This intentionally does NOT call runner.close() because that would
        unregister the Flame application. The app should persist for reuse.
        Use `alphaseek --clean-bridge-app` to explicitly remove the Flame app.
        """
        # Don't call self._runner.close() - that would unregister the Flame app
        self._runner = None  # type: ignore
        logger.debug("[AGENT-EXECUTOR] Released runner reference (app preserved)")

    def __del__(self):
        """Cleanup on deletion - releases reference without closing runner."""
        pass
