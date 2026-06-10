"""Team Manager - Discovery and task assignment for agent teams.

This module provides TeamManager which focuses on:
- Team discovery from configured paths
- Providing team context to the agent
- Task assignment to team members via AgentExecutor
- Issue team assignment for GitHub bridge

Default Team:
- Default team members are bundled with the alphaseek package at alphaseek/data/team/
- Use get_default_team_path() to get the default team directory
- Custom team members with the same name will override default team members
"""

from __future__ import annotations

import logging
import random
from pathlib import Path
from typing import TYPE_CHECKING, Any

from alphaseek.team.discovery import TeamDiscovery
from alphaseek.team.models import IssueTeamAssignment, Member, Role
from alphaseek.utils.resources import get_default_data_path

if TYPE_CHECKING:
    from alphaseek.config import Config

logger = logging.getLogger(__name__)


_default_team_path_cache: Path | None = None
_default_team_path_checked: bool = False


def get_default_team_path() -> Path | None:
    """Get the default team directory path from the alphaseek package."""
    global _default_team_path_cache, _default_team_path_checked

    if _default_team_path_checked:
        return _default_team_path_cache

    _default_team_path_checked = True
    _default_team_path_cache = get_default_data_path("team")
    return _default_team_path_cache


def clear_default_team_path_cache() -> None:
    """Clear the cached default team path. Useful for testing."""
    global _default_team_path_cache, _default_team_path_checked
    _default_team_path_cache = None
    _default_team_path_checked = False


class TeamManagerError(Exception):
    """Raised when team manager operation fails."""

    pass


class TeamManager:
    """Manages team discovery and task assignment.

    This class provides:
    - Discovery of roles and members from filesystem
    - Lightweight team context for system prompt injection
    - On-demand loading of full role/member specifications
    - Task assignment to members via AgentExecutor

    Default Team:
        Default team members bundled with the alphaseek package are always included
        in the discovery paths. Custom team members with the same name will override
        the default team members.

    Config:
        The config parameter is stored on the instance and used by methods like
        assign_tasks(). It can be updated after initialization via set_config().
        This allows the same TeamManager instance to be reused with different
        configs (e.g., different API keys).
    """

    def __init__(
        self,
        discovery_paths: list[Path] | None = None,
        config: Config | None = None,
    ):
        """Initialize team manager.

        Args:
            discovery_paths: Paths to discover team from. If None, defaults to
                            ./team in current working directory. Custom team members
                            in these paths will override default team members with the
                            same name.
            config: Optional Config instance for API access. Can be updated later
                   via set_config(). Required for assign_tasks() to work.
        """
        if discovery_paths is None:
            discovery_paths = [Path.cwd() / "team"]

        # Always prepend default team path (lowest priority - can be overridden by custom team)
        default_team_path = get_default_team_path()
        if default_team_path and default_team_path not in discovery_paths:
            discovery_paths = [default_team_path] + list(discovery_paths)

        self._discovery_paths = discovery_paths
        self._discovery = TeamDiscovery(discovery_paths=discovery_paths)
        self._config: Config | None = config

        # Caches
        self._roles_cache: dict[str, Role] | None = None
        self._members_cache: dict[str, Member] | None = None

        logger.debug(f"[TEAM-MANAGER] Initialized with {len(discovery_paths)} discovery path(s)")

    def __getstate__(self) -> dict:
        """Prepare state for pickling.

        Stores user-provided discovery paths (excluding auto-added default path)
        so that the default path can be recalculated on the remote machine.
        """
        # Filter out the default team path - it will be recalculated on unpickle
        default_path = get_default_team_path()
        user_paths = [p for p in self._discovery_paths if p != default_path]

        return {
            "_user_discovery_paths": user_paths,
            "_config": self._config,
            # Don't pickle caches - they'll be rebuilt on demand
        }

    def __setstate__(self, state: dict) -> None:
        """Restore state after unpickling.

        Recalculates the default team path for the current environment
        (which may be a remote machine with different paths).
        """
        # Clear the global cache so we recalculate for this environment
        clear_default_team_path_cache()

        user_paths = state.get("_user_discovery_paths", [])
        config = state.get("_config")

        # Recalculate default path for this environment
        default_team_path = get_default_team_path()
        if default_team_path:
            discovery_paths = [default_team_path] + user_paths
        else:
            discovery_paths = user_paths if user_paths else [Path.cwd() / "team"]
            logger.warning("[TEAM-MANAGER] Unpickle: could not find default team path")

        self._discovery_paths = discovery_paths
        self._discovery = TeamDiscovery(discovery_paths=discovery_paths)
        self._config = config
        self._roles_cache = None  # Clear cache to force re-discovery
        self._members_cache = None

        logger.debug(f"[TEAM-MANAGER] Unpickled with {len(discovery_paths)} discovery path(s)")

    def set_config(self, config: Config) -> None:
        """Set or update the config for this TeamManager instance.

        Args:
            config: Config instance for API access
        """
        self._config = config

    def get_config(self) -> Config | None:
        """Get the current config.

        Returns:
            Current Config instance or None if not set
        """
        return self._config

    def discover_roles(self, force_refresh: bool = False) -> dict[str, Role]:
        """Discover roles from all configured discovery paths.

        Roles are cached after first discovery. Use force_refresh=True to re-scan.

        Args:
            force_refresh: If True, clear cache and re-discover roles

        Returns:
            Dictionary mapping role IDs to Role objects
        """
        if self._roles_cache is not None and not force_refresh:
            return self._roles_cache

        self._roles_cache = self._discovery.discover_roles()

        logger.debug(f"[TEAM-MANAGER] Discovered {len(self._roles_cache)} role(s)")
        return self._roles_cache

    def discover_members(self, force_refresh: bool = False) -> dict[str, Member]:
        """Discover members from all configured discovery paths.

        Members are cached after first discovery. Use force_refresh=True to re-scan.

        Args:
            force_refresh: If True, clear cache and re-discover members

        Returns:
            Dictionary mapping member IDs to Member objects
        """
        if self._members_cache is not None and not force_refresh:
            return self._members_cache

        roles = self.discover_roles(force_refresh=force_refresh)
        self._members_cache = self._discovery.discover_members(roles)

        logger.debug(f"[TEAM-MANAGER] Discovered {len(self._members_cache)} member(s)")
        return self._members_cache

    def list_roles(self) -> list[dict[str, str]]:
        """List all discovered roles (lightweight - name + description only).

        Returns:
            List of dictionaries with role name and description
        """
        roles = self.discover_roles()
        return [
            {"name": role.metadata.name, "description": role.metadata.description}
            for role in roles.values()
        ]

    def list_members(self) -> list[dict[str, str | None]]:
        """List all discovered members (lightweight - name + description + role + contact).

        Returns:
            List of dictionaries with member name, description, role, full_name, and email
        """
        members = self.discover_members()
        return [
            {
                "name": member.metadata.name,
                "description": member.metadata.description,
                "role": member.metadata.role,
                "full_name": member.metadata.full_name,
                "email": member.metadata.email,
            }
            for member in members.values()
        ]

    def get_role(self, role_id: str) -> Role | None:
        """Get a role by ID.

        Args:
            role_id: Role ID (directory name)

        Returns:
            Role object or None if not found
        """
        roles = self.discover_roles()
        return roles.get(role_id)

    def get_member(self, member_id: str) -> Member | None:
        """Get a member by ID.

        Args:
            member_id: Member ID (directory name)

        Returns:
            Member object or None if not found
        """
        members = self.discover_members()
        return members.get(member_id)

    def intro_member(self, name: str) -> str:
        """Load full INTRO.md content for a member (includes role spec).

        Args:
            name: Member ID/name

        Returns:
            Full introduction including role specification

        Raises:
            TeamManagerError: If member not found or cannot be loaded
        """
        member = self.get_member(name)
        if member is None:
            raise TeamManagerError(f"Member '{name}' not found")

        try:
            return member.get_full_intro()
        except FileNotFoundError as e:
            raise TeamManagerError(f"Failed to load introduction for '{name}': {e}") from e

    def assign_tasks(
        self,
        ssn: str,
        assignments: list[dict[str, str]],
        messages_ref: Any,
    ) -> list[dict[str, Any]]:
        """Assign multiple tasks to team members for parallel execution.

        Executes all tasks concurrently using Flame's distributed runtime.
        Each task runs on a separate worker, enabling true parallel execution.

        Args:
            ssn: Session ID to execute tasks within
            assignments: List of task assignments, each with:
                - name: Member ID/name (e.g., 'k82cn', 'alice')
                - task: Task description to execute
            messages_ref: ObjectRef for loading messages from Flame cache (required)

        Returns:
            List of results in the same order as assignments, each with:
                - ok: True if task succeeded, False otherwise
                - name: Member name who executed the task
                - result: Task result string (if ok=True)
                - error: Error message (if ok=False)

        Raises:
            TeamManagerError: If messages_ref is missing or no assignments provided

        Example:
            >>> results = team_manager.assign_tasks(
            ...     ssn="session-123",
            ...     assignments=[
            ...         {"name": "alice", "task": "Review the architecture"},
            ...         {"name": "bob", "task": "Write unit tests"},
            ...     ],
            ...     messages_ref=messages_ref,
            ... )
            >>> for r in results:
            ...     if r["ok"]:
            ...         print(f"{r['name']}: {r['result'][:100]}...")
        """
        from alphaseek.agent import AgentExecutor
        from alphaseek.config import Config

        if messages_ref is None:
            raise TeamManagerError(
                "messages_ref is required for assign_tasks. "
                "This is needed to load conversation history from Flame cache."
            )

        if not assignments:
            raise TeamManagerError("No assignments provided for assign_tasks")

        members = self.discover_members()
        for assignment in assignments:
            name = assignment.get("name", "")
            if name not in members:
                raise TeamManagerError(f"Member '{name}' not found")

        config = self._config
        if config is None:
            config = Config.load()

        logger.info(
            f"[TEAM-MANAGER] Assigning {len(assignments)} tasks in parallel (session: {ssn})"
        )

        from datetime import datetime

        from alphaseek.models import Message

        futures: list[tuple[str, Any, Any]] = []
        for assignment in assignments:
            name = assignment["name"]
            task = assignment["task"]

            logger.debug(f"[TEAM-MANAGER] Firing async task for {name}: {task[:50]}...")

            try:
                executor = AgentExecutor(
                    config,
                    session_id=ssn,
                    messages_ref=messages_ref,
                )
                user_msg = Message(role="user", content=task, timestamp=datetime.now())
                future = executor._agent_service.chat_async([user_msg], member=name)
                futures.append((name, future, executor))

            except Exception as e:
                logger.error(f"[TEAM-MANAGER] Failed to create task for {name}: {e}")
                futures.append((name, e, None))

        results: list[dict[str, Any]] = []
        for name, future, executor in futures:
            if isinstance(future, Exception):
                results.append(
                    {
                        "ok": False,
                        "name": name,
                        "result": None,
                        "error": f"Failed to create task: {future}",
                    }
                )
                continue

            try:
                raw_result = future.get()
                if raw_result is None:
                    results.append(
                        {
                            "ok": False,
                            "name": name,
                            "result": None,
                            "error": "Remote agent execution returned None",
                        }
                    )
                else:
                    results.append(
                        {
                            "ok": True,
                            "name": name,
                            "result": raw_result,
                            "error": None,
                        }
                    )
                    logger.info(
                        f"[TEAM-MANAGER] Task completed by {name} ({len(raw_result)} chars)"
                    )

            except Exception as e:
                logger.error(f"[TEAM-MANAGER] Task execution failed for {name}: {e}")
                results.append(
                    {
                        "ok": False,
                        "name": name,
                        "result": None,
                        "error": str(e),
                    }
                )

            finally:
                if executor:
                    executor.close()

        successful = sum(1 for r in results if r["ok"])
        logger.info(
            f"[TEAM-MANAGER] Parallel execution complete: {successful}/{len(results)} succeeded"
        )

        return results

    def get_team_context(self) -> str:
        """Generate lightweight team context for system prompt.

        Only includes name + description (not full specs).
        Full content loaded on-demand via functions.

        Returns:
            Formatted string with team overview
        """
        roles = self.discover_roles()
        members = self.discover_members()

        if not roles and not members:
            return ""

        context_parts = [
            "## Agent Team",
            "",
            "You have access to a team of specialized agents.",
            "",
            "### Team Member Privacy",
            "When referencing internal team members in conversations with end users:",
            '- DO NOT expose individual team member names (e.g., "Klaus", "Alice", "Bob")',
            '- ONLY reference team members by their ROLE (e.g., "our TPM", "the developer", "the QA engineer")',
            "- This applies to ALL external-facing outputs including summaries, status updates, and reports",
            "- Internal function calls and task assignments may still use member names as needed",
            "",
        ]

        if roles:
            context_parts.append("### Available Roles")
            for role in roles.values():
                context_parts.append(f"- **{role.metadata.name}**: {role.metadata.description}")
            context_parts.append("")

        if members:
            context_parts.append("### Team Members")
            for member in members.values():
                context_parts.append(
                    f"- **{member.metadata.name}** ({member.metadata.role}): "
                    f"{member.metadata.description}"
                )
            context_parts.append("")

        context_parts.extend(
            [
                "### Team Functions",
                "Use `intro_member(name)` to get full member profile (includes role spec).",
                "Use `assign_tasks(assignments)` to delegate work to team members.",
                "",
                "### Team Communication (CRITICAL)",
                "**ALWAYS use `assign_tasks()` to communicate with team members.**",
                "DO NOT create providers or call LLM APIs directly for team communication.",
                "Each team member operates in their own execution context via `assign_tasks()`.",
                "",
            ]
        )

        return "\n".join(context_parts)

    def refresh_discovery(self) -> None:
        """Force refresh of team discovery cache."""
        self._roles_cache = None
        self._members_cache = None
        self.discover_members(force_refresh=True)

    def assign_issue_team(self) -> IssueTeamAssignment:
        """Assign team members for a GitHub issue or PR.

        Assigns all team roles: TPM, Architect, Developers, QA.
        TPM owns both issues and PRs.

        Returns:
            IssueTeamAssignment with all team members assigned

        Raises:
            TeamManagerError: If required roles cannot be filled
        """
        members = self.discover_members()

        if not members:
            raise TeamManagerError("No team members discovered")

        # Group members by role (lowercase for matching)
        members_by_role: dict[str, list[Member]] = {}
        for member in members.values():
            role = member.metadata.role.lower()
            if role not in members_by_role:
                members_by_role[role] = []
            members_by_role[role].append(member)

        assigned: set[str] = set()
        all_member_ids = list(members.keys())

        def select_member_for_role(
            role_keys: list[str], required: bool = False, fallback_id: str = ""
        ) -> str:
            """Select a member matching any of the role keys."""
            for role_key in role_keys:
                role_lower = role_key.lower()
                for member_role, candidates in members_by_role.items():
                    if role_lower in member_role or member_role in role_lower:
                        available = [m for m in candidates if m.id not in assigned]
                        if available:
                            selected = random.choice(available).id
                            assigned.add(selected)
                            return selected
            # Fallback to random unassigned member if required
            if required:
                remaining = [m for m in all_member_ids if m not in assigned]
                if remaining:
                    selected = random.choice(remaining)
                    assigned.add(selected)
                    return selected
                # Last resort: use fallback
                return fallback_id
            return fallback_id

        # Assign TPM
        tpm = select_member_for_role(["tpm", "pm", "manager"], required=True)
        if not tpm:
            raise TeamManagerError("No suitable TPM found")

        # Assign other roles
        architect = select_member_for_role(["architect", "arch"], required=True, fallback_id=tpm)
        dev_coder = select_member_for_role(
            ["developer", "dev", "engineer"], required=True, fallback_id=architect
        )
        dev_reviewer = select_member_for_role(
            ["developer", "dev", "engineer"], required=True, fallback_id=dev_coder
        )
        qa = select_member_for_role(
            ["qa", "tester", "test"], required=True, fallback_id=dev_reviewer
        )

        assignment = IssueTeamAssignment(
            tpm=tpm,
            architect=architect,
            dev_coder=dev_coder,
            dev_reviewer=dev_reviewer,
            qa=qa,
        )

        logger.info(
            f"[TEAM-MANAGER] Team assigned: TPM={tpm}, "
            f"Arch={architect}, Dev(code)={dev_coder}, Dev(review)={dev_reviewer}, QA={qa}"
        )

        return assignment

    def get_issue_team_context(self, assignment: IssueTeamAssignment) -> str:
        """Generate team context for an issue/PR with assigned members.

        Args:
            assignment: The team assignment for the issue/PR

        Returns:
            Formatted string with assigned team details
        """
        members = self.discover_members()

        context_parts = [
            "## Assigned Team",
            "",
            "The following team members are assigned:",
            "",
        ]

        role_display = [
            ("TPM (Issue & PR Owner)", assignment.tpm),
            ("Architect", assignment.architect),
            ("Developer (Coding)", assignment.dev_coder),
            ("Developer (Review)", assignment.dev_reviewer),
            ("QA", assignment.qa),
        ]

        for role_name, member_id in role_display:
            if not member_id:
                continue
            member = members.get(member_id)
            if member:
                context_parts.append(
                    f"- **{role_name}**: {member.metadata.name} - {member.metadata.description}"
                )
            else:
                context_parts.append(f"- **{role_name}**: {member_id} (member not found)")

        context_parts.extend(
            [
                "",
                "### Task Assignment Rules",
                "- Use `assign_tasks(assignments)` to delegate work",
                "- TPM drives both issue AND PR lifecycle",
                "- Load your role spec via `intro_member(name)` for workflow details",
                "",
                "### ⚠️ Team Member Privacy (CRITICAL)",
                "When posting comments:",
                "- **NEVER** use @-mentions for team members (e.g., `@bob`, `@alice`)",
                "- **NEVER** expose member names in user-facing comments",
                "- **ALWAYS** use role descriptions: 'the architect', 'our developer', 'QA'",
                "",
                "Team members are internal AI personas, NOT real GitHub users.",
                "Using @-mentions may ping unrelated people and looks unprofessional.",
                "",
            ]
        )

        return "\n".join(context_parts)
