"""Built-in skill loading function for agent access to skill files.

This function allows the agent to load skill files (SKILL.md and other resources)
from discovered skills, regardless of filesystem_allowed_paths configuration.

Security: Skill paths are validated to prevent traversal outside skill directories.
"""

import logging
from typing import Any

from alphaseek.skills.internal import _read_skill_file, _validate_skill_path

logger = logging.getLogger(__name__)


async def load_skill(
    context: Any,  # AgentSessionContext from FunctionManager
    name: str,
    path: str | None = None,
) -> dict[str, Any]:
    """Load a file from a discovered skill.

    This function provides controlled access to skill files from any discovery path,
    independent of filesystem_allowed_paths. Uses Result pattern for error handling.

    Args:
        context: AgentSessionContext with config containing skill settings
        name: Skill name or ID (e.g., "python-refactoring", "core/testing")
        path: Optional relative path to file within skill directory
              If None, returns SKILL.md content
              If provided, returns content of that file

    Returns:
        Dictionary with Result-like structure:
        - Success: {"ok": True, "content": "file content...", "error": None}
        - Failure: {"ok": False, "content": None, "error": "error message"}

    Error Messages:
        - "Skill '{name}' not found"
        - "File '{path}' not found in skill '{name}'"
        - "Path '{path}' attempts to escape skill directory"
        - "Permission denied reading '{path}'"

    Security:
        - Path validation prevents traversal outside skill directory
        - Read-only access (no writes)
        - Skills can be in ANY discovery path (not restricted by allowed_paths)

    Examples:
        >>> # Get skill instructions
        >>> result = load_skill(context, "python-refactoring")
        >>> if result["ok"]:
        ...     print(result["content"])

        >>> # Get template file
        >>> result = load_skill(context, "python-refactoring", "templates/class.py")
        >>> if result["ok"]:
        ...     template = result["content"]
        ... else:
        ...     print(f"Error: {result['error']}")
    """
    try:
        from alphaseek.skills.manager import SkillManager

        config = context.config
        discovery_paths = config.skills_discovery_paths
        skill_manager = SkillManager(
            discovery_paths=discovery_paths,
            max_skill_size_mb=getattr(config, "skills_max_size_mb", 10),
        )

        # Find the skill by name
        discovered_skills = skill_manager.discover_skills()
        skill = discovered_skills.get(name)

        # Try alternate forms if not found:
        # - underscores <-> hyphens (e.g., project_management <-> project-management)
        # - underscores <-> slashes (e.g., project_management <-> project/management)
        if not skill:
            alternates = [
                name.replace("_", "-"),  # underscore -> hyphen
                name.replace("-", "_"),  # hyphen -> underscore
                name.replace("_", "/"),  # underscore -> slash
                name.replace("/", "_"),  # slash -> underscore
                name.replace("-", "/"),  # hyphen -> slash
                name.replace("/", "-"),  # slash -> hyphen
            ]
            for alternate_name in alternates:
                skill = discovered_skills.get(alternate_name)
                if skill:
                    logger.debug(
                        f"[LOAD_SKILL] Found skill '{name}' using alternate ID '{alternate_name}'"
                    )
                    break

        if not skill:
            # Log more debug info to help diagnose
            tried_alternates = set(alternates) - {name}
            logger.warning(
                f"[LOAD_SKILL] Skill not found: '{name}'. "
                f"Available skills: {list(discovered_skills.keys())}. "
                f"Tried alternates: {list(tried_alternates)} (none found)."
            )
            # Check for similar names that might help
            similar = [
                k for k in discovered_skills if name.split("/")[-1] in k or name.split("-")[-1] in k
            ]
            if similar:
                logger.info(f"[LOAD_SKILL] Similar skills found: {similar}")
            return {
                "ok": False,
                "content": None,
                "error": f"Skill '{name}' not found. Available: {list(discovered_skills.keys())}",
            }
        # Determine which file to load
        if path is None:
            # Load SKILL.md
            skill_file = skill.path / "SKILL.md"
        else:
            # Load specific file within skill directory
            skill_file = skill.path / path

            # Validate path is within skill directory (security)
            if not _validate_skill_path(skill_file, skill.path):
                logger.warning(f"[LOAD_SKILL] Path traversal attempt: {path} in skill {name}")
                return {
                    "ok": False,
                    "content": None,
                    "error": f"Path '{path}' attempts to escape skill directory",
                }

        if not skill_file.exists():
            file_desc = "SKILL.md" if path is None else f"'{path}'"
            logger.warning(f"[LOAD_SKILL] File not found: {file_desc} in skill {name}")
            logger.warning(f"[LOAD_SKILL] Expected path: {skill_file}")
            return {
                "ok": False,
                "content": None,
                "error": f"File {file_desc} not found in skill '{name}'",
            }

        # Read file using internal function (bypasses allowed_paths)
        try:
            content = _read_skill_file(skill_file)
            logger.debug(
                f"[LOAD_SKILL] Successfully loaded {skill_file.name} "
                f"from skill '{name}' ({len(content)} bytes)"
            )
            return {
                "ok": True,
                "content": content,
                "error": None,
            }
        except PermissionError:
            logger.error(f"[LOAD_SKILL] Permission denied reading: {skill_file}")
            return {
                "ok": False,
                "content": None,
                "error": f"Permission denied reading '{path or 'SKILL.md'}'",
            }
        except UnicodeDecodeError as e:
            logger.error(f"[LOAD_SKILL] Unicode decode error: {skill_file}: {e}")
            return {
                "ok": False,
                "content": None,
                "error": f"File '{path or 'SKILL.md'}' is not valid UTF-8 text",
            }
        except Exception as e:
            logger.error(
                f"[LOAD_SKILL] Unexpected error reading {skill_file}: {e}",
                exc_info=True,
            )
            return {
                "ok": False,
                "content": None,
                "error": f"Error reading file: {str(e)}",
            }

    except Exception as e:
        # Catch-all for unexpected errors in skill resolution
        logger.error(
            f"[LOAD_SKILL] Unexpected error loading skill '{name}': {e}",
            exc_info=True,
        )
        return {
            "ok": False,
            "content": None,
            "error": f"Internal error: {str(e)}",
        }
