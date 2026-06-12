"""Agent execution for Alphaseek.

This module provides AgentExecutor, which runs agents locally. Flame remains
available to tools such as run_script and to optional cached session refs.

Public API:
    - AgentExecutor: High-level executor for bridges (CLI, GitHub, etc.)

Usage:
    from alphaseek.agent import AgentExecutor

    # Create executor with config and optional session_id
    executor = AgentExecutor(config, session_id="my-session-123")

    # Send messages and get responses
    async for choice_idx, chunk, is_complete in executor.send_message("Hello"):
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

import logging
from collections.abc import AsyncIterator
from datetime import datetime
from typing import TYPE_CHECKING, Any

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


class _LocalAgent:
    """Agent that runs in the current process (internal).

    Supports loading conversation history from Flame's distributed cache
    via ObjectRef when a bridge/session provides one.
    """

    def __init__(self, context: AgentSessionContext):
        """Initialize _LocalAgent.

        Args:
            context: AgentSessionContext with session info and managers
        """
        self._context = context
        self._loaded_messages: list[dict[str, Any]] | None = None  # Cached loaded messages

        logger.debug(
            f"[LOCAL-AGENT] Context received - session_id={context.session_id}, "
            f"messages_ref={'set' if context.messages_ref else 'None'}"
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
                f"[LOCAL-AGENT] Loading messages from ObjectRef: {self._context.messages_ref.key}"
            )
            messages_data = get_object(self._context.messages_ref)

            # messages_data is {"messages": [Message.to_dict(), ...]}
            loaded = messages_data.get("messages", [])
            self._loaded_messages = loaded
            logger.info(f"[LOCAL-AGENT] Loaded {len(loaded)} messages from Flame cache")
            return loaded

        except Exception as e:
            logger.warning(f"[LOCAL-AGENT] Failed to load messages from ObjectRef: {e}")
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

        functions_section = """

## Available Capabilities

**CRITICAL:** Prefer the built-in capabilities over writing ad hoc code or importing libraries.

You have access to structured capabilities for filesystem work, network requests,
environment lookups, script execution, skill loading, token-aware authentication,
and local team delegation.

**Usage Rules:**
1. Use the built-in capability that matches the user's request before writing custom code
2. When users ask you to read or write files, make network requests, or access environment variables, use the matching structured capability directly
3. Capabilities are available through tool calling; call the appropriate capability directly and use the returned result
4. Only suggest writing code if the task is truly beyond the available built-in capabilities

**⚠️ LARGE FILE WRITES (IMPORTANT):**
When writing files larger than ~4KB, use chunked writes to avoid truncation:
1. Create the file with the first chunk
2. Continue with append operations for later chunks
3. Repeat until all chunks are written
Split content at logical boundaries (paragraphs, sections). Each chunk should be under 4KB.

**Execution Notes:**
- Agent and team-member conversations run locally in this Alphaseek process.
- Script execution is the exception: it runs through Flame flmexec."""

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

            skill_entry += f"\n**Skill ID:** {skill.id}"
            skill_items.append(skill_entry)

        skills_list = "\n\n".join(skill_items)

        skills_section = f"""

## Available Skills

**IMPORTANT:** Skills are essential capabilities that extend your functionality. You should actively use these skills when they are relevant to the user's task.

You have access to the following skills:

{skills_list}

**Usage Guidelines:**
- When a task matches a skill's purpose, **immediately** load its full instructions
- Use the skill ID shown above with the skill-loading capability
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
            logger.info("[LOCAL-AGENT] Created TeamManager on-demand")
            return team_manager
        except Exception as e:
            logger.warning(f"[LOCAL-AGENT] Failed to create TeamManager: {e}")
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

            logger.info(f"[LOCAL-AGENT] Added member context for {member_name}")
            return member_section
        except Exception as e:
            logger.warning(f"[LOCAL-AGENT] Failed to load member context: {e}")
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

        logger.debug(f"[LOCAL-AGENT] Creating components (member={member_name})")

        config = self._context.get_config()

        # Ensure token registry is populated (may be empty after serialization)
        if not getattr(config, "_token_registry", None):
            try:
                from alphaseek.functions.tokens import extract_tokens_from_bridge_configs

                bridge_configs = config.get_bridge_configs()
                if bridge_configs:
                    config._token_registry = extract_tokens_from_bridge_configs(bridge_configs)
                    logger.debug(
                        f"[LOCAL-AGENT] Token registry populated with {len(config._token_registry)} token(s)"
                    )
            except Exception as e:
                logger.warning(f"[LOCAL-AGENT] Failed to populate token registry: {e}")

        # Create function manager with context
        logger.info(
            f"[LOCAL-AGENT] Creating FunctionManager - messages_ref="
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
                        f"[LOCAL-AGENT] Selected model '{model_config.name}' "
                        f"(tags: {model_config.tags}) for member '{member_name}'"
                    )
            except Exception as e:
                logger.warning(f"[LOCAL-AGENT] Failed to get member model: {e}")

        # Fallback to default model selection
        if model_config is None:
            model_config = config.get_random_model()
            logger.info(f"[LOCAL-AGENT] Using default model: {model_config.name}")

        # Create provider config with the model and endpoint URL
        provider_config = ProviderConfig(
            provider=config.provider,  # type: ignore
            model=model_config.model,
            api_key=config.api_key,
            base_url=config.base_url,
            endpoint_url=model_config.endpoint,
            temperature=config.temperature,
            max_tokens=config.max_tokens,
            extra_params={"max_tool_turns": config.max_tool_turns},
        )

        logger.info(
            f"[LOCAL-AGENT] Using model: {model_config.name} ({model_config.model}) "
            f"endpoint: {model_config.endpoint}"
        )

        # Create provider with function manager
        provider = get_provider(provider_config, function_manager)
        logger.info(
            f"[LOCAL-AGENT] Provider created: {provider_config.provider}/{provider_config.model}"
        )

        return function_manager, provider

    async def chat(self, messages: list[Any], member: str | None = None) -> str:
        """Process chat messages and return response.

        If messages_ref is set, loads existing conversation history from Flame cache
        and merges with the provided messages.

        Args:
            messages: List of Message objects or message dictionaries.
            member: Optional member name to use role-specific model and context

        Returns:
            Response string from the agent
        """
        messages_data = [m.to_dict() if hasattr(m, "to_dict") else m for m in messages]
        from alphaseek.models import Message

        logger.info(f"[LOCAL-AGENT] chat() called with member={member}")

        function_manager, provider = self._create_components(member_name=member)

        cached_messages = self._load_messages_from_ref()

        all_input_messages = cached_messages + messages_data
        logger.debug(
            f"[LOCAL-AGENT] Merged messages: {len(cached_messages)} cached + "
            f"{len(messages)} new = {len(all_input_messages)} total"
        )

        msg_objects = [Message.from_dict(m) for m in all_input_messages]

        logger.debug(f"[LOCAL-AGENT] Processing {len(msg_objects)} message(s)")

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

        logger.info(f"[LOCAL-AGENT] Sending {len(all_messages)} message(s) to provider")

        response_parts: list[str] = []
        async for choice_idx, chunk in provider.send_message(all_messages):
            if choice_idx == 0:
                response_parts.append(chunk)

        response = "".join(response_parts)
        logger.debug(f"[LOCAL-AGENT] Response length: {len(response)} chars")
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


# =============================================================================
# High-level Executor API (for bridges)
# =============================================================================


class AgentExecutor:
    """High-level agent executor for bridges.

    Provides a simple interface for bridges (CLI, GitHub, etc.) to execute
    agent requests locally.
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

        # Create context for local execution
        self._context = AgentSessionContext(
            session_id=session_id,
            messages_ref=messages_ref,
            config=config,
            skill_manager=skill_manager,
            team_manager=team_manager,
        )

        # Initialize local agent
        self._agent = _LocalAgent(self._context)

        logger.info(
            f"[AGENT-EXECUTOR] Initialized with session={self._context.session_id or 'new'}"
        )

    @property
    def context(self) -> AgentSessionContext:
        """Get the agent session context."""
        return self._context

    async def send_message(
        self, content: str, member: str | None = None
    ) -> AsyncIterator[tuple[int, str, bool]]:
        """Send a message and get response chunks.

        Args:
            content: User message content
            member: Optional member name to use role-specific model and context

        Yields:
            Tuples of (choice_index, content_chunk, is_complete)
        """
        from alphaseek.models import Message

        user_msg = Message(role="user", content=content, timestamp=datetime.now())

        logger.debug(f"[AGENT-EXECUTOR] Sending message (member={member})")
        response = await self._agent.chat([user_msg], member=member)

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
        """Release executor resources."""
        self._agent = None  # type: ignore
        logger.debug("[AGENT-EXECUTOR] Closed")
