"""Built-in team functions for agent access to team capabilities.

This module provides functions that allow the agent to:
- Load full member introductions (including role specs)
- Assign tasks to team members for execution

Security: Team paths are validated within the team directory structure.
"""

from __future__ import annotations

import logging
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from alphaseek.models import AgentSessionContext

logger = logging.getLogger(__name__)


def _get_config_safe(context: Any) -> Any:
    """Get config from context, supporting both AgentSessionContext and mock objects."""
    if hasattr(context, "get_config") and callable(context.get_config):
        return context.get_config()
    return getattr(context, "config", None)


def intro_member(
    context: AgentSessionContext,
    name: str,
) -> dict[str, Any]:
    """Load full introduction for a team member.

    This function provides access to team member profiles, independent of
    filesystem_allowed_paths. Uses Result pattern for error handling.

    The introduction includes:
    - Member's INTRO.md content
    - Role's SPEC.md content (if member has a role)

    Args:
        context: AgentSessionContext with config and team_manager
        name: Member name or ID (e.g., "k82cn", "alice")

    Returns:
        Dictionary with Result-like structure:
        - Success: {"ok": True, "content": "full introduction...", "error": None}
        - Failure: {"ok": False, "content": None, "error": "error message"}

    Error Messages:
        - "Member '{name}' not found"
        - "Failed to load introduction for '{name}': ..."
        - "Team features not enabled"

    Examples:
        >>> # Get member introduction
        >>> result = intro_member(context, "k82cn")
        >>> if result["ok"]:
        ...     print(result["content"])
        ... else:
        ...     print(f"Error: {result['error']}")
    """
    try:
        # Team is always enabled - use team_manager from context if available, otherwise create one
        # Use team_manager from context if available, otherwise create one
        team_manager = context.team_manager
        if team_manager is None:
            from alphaseek.team import TeamManager

            config = _get_config_safe(context)
            team_path = getattr(config, "team_path", None) if config else None
            discovery_paths = [team_path] if team_path else None
            logger.info(
                f"[INTRO_MEMBER] Creating TeamManager: team_path={team_path}, "
                f"discovery_paths={discovery_paths}"
            )
            team_manager = TeamManager(discovery_paths=discovery_paths, config=config)

            # Log discovered members for debugging
            members = team_manager.discover_members()
            logger.info(f"[INTRO_MEMBER] Discovered {len(members)} members: {list(members.keys())}")

        from alphaseek.team import TeamManagerError

        # Load member introduction
        try:
            member = team_manager.get_member(name)
            if member:
                logger.info(
                    f"[INTRO_MEMBER] Loading intro for '{name}' (role: {member.metadata.role})"
                )

            content = team_manager.intro_member(name)

            logger.debug(f"[INTRO_MEMBER] Successfully loaded intro for '{name}'")

            result: dict[str, Any] = {
                "ok": True,
                "content": content,
                "error": None,
            }

            if member:
                result["metadata"] = {
                    "name": member.metadata.name,
                    "description": member.metadata.description,
                    "role": member.metadata.role,
                    "full_name": member.metadata.full_name,
                    "email": member.metadata.email,
                }

            return result
        except TeamManagerError as e:
            logger.warning(f"[INTRO_MEMBER] {e}")
            return {
                "ok": False,
                "content": None,
                "error": str(e),
            }

    except Exception as e:
        logger.error(f"[INTRO_MEMBER] Unexpected error: {e}", exc_info=True)
        return {
            "ok": False,
            "content": None,
            "error": f"Internal error: {str(e)}",
        }


def assign_tasks(
    context: AgentSessionContext,
    assignments: list[dict[str, str]],
) -> dict[str, Any]:
    """Assign tasks to team members for parallel execution."""
    try:
        session_id = context.session_id
        messages_ref = context.messages_ref

        if session_id is None:
            logger.error("[ASSIGN_TASKS] No session context available")
            return {
                "ok": False,
                "results": None,
                "error": "No session context available. assign_tasks requires a session context.",
            }

        if messages_ref is None:
            logger.error("[ASSIGN_TASKS] No messages_ref available")
            return {
                "ok": False,
                "results": None,
                "error": "No messages_ref available. assign_tasks requires messages_ref for Flame cache.",
            }

        if not assignments:
            return {
                "ok": False,
                "results": None,
                "error": "No assignments provided. assignments list cannot be empty.",
            }

        logger.info(
            f"[ASSIGN_TASKS] Starting parallel execution of {len(assignments)} task(s) "
            f"(session_id={session_id})"
        )

        team_manager = context.team_manager
        if team_manager is None:
            from alphaseek.team import TeamManager

            config = _get_config_safe(context)
            team_path = getattr(config, "team_path", None) if config else None
            discovery_paths = [team_path] if team_path else None
            team_manager = TeamManager(
                discovery_paths=discovery_paths,
                config=config,
            )

        from alphaseek.team import TeamManagerError

        try:
            results = team_manager.assign_tasks(
                ssn=session_id,
                assignments=assignments,
                messages_ref=messages_ref,
            )
            successful = sum(1 for r in results if r["ok"])
            logger.info(f"[ASSIGN_TASKS] Completed: {successful}/{len(results)} succeeded")
            return {
                "ok": True,
                "results": results,
                "error": None,
            }
        except TeamManagerError as e:
            logger.warning(f"[ASSIGN_TASKS] {e}")
            return {
                "ok": False,
                "results": None,
                "error": str(e),
            }

    except Exception as e:
        logger.error(f"[ASSIGN_TASKS] Unexpected error: {e}", exc_info=True)
        return {
            "ok": False,
            "results": None,
            "error": f"Internal error: {str(e)}",
        }
