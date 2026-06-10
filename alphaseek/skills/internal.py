"""Internal privileged functions for skill loading.

These functions are used internally by Alphaseek to load skills.
They bypass filesystem function restrictions (allowed_paths) by design.

SECURITY: These functions should NEVER be exposed to the agent.
They are only for internal use by SkillManager, SkillDiscovery, and SkillLoader.
"""

import logging
from pathlib import Path

logger = logging.getLogger(__name__)


def _read_skill_file(skill_path: Path) -> str:
    """Read a skill file directly.

    This is an internal privileged function that bypasses allowed_paths
    restrictions. It's used only for loading skills at startup.

    Args:
        skill_path: Path to the file to read (typically SKILL.md)

    Returns:
        File contents as string

    Raises:
        FileNotFoundError: If file doesn't exist
        PermissionError: If file can't be read
        UnicodeDecodeError: If file isn't valid UTF-8

    Security:
        - Only used by Alphaseek internals
        - Never exposed to agent
        - Called only at startup during skill discovery
    """
    return skill_path.read_text(encoding="utf-8")


def _list_skill_directories(base_path: Path) -> list[Path]:
    """Find all SKILL.md files recursively in a directory.

    This is an internal privileged function that bypasses allowed_paths
    restrictions. It's used only for skill discovery at startup.

    Args:
        base_path: Base directory to search for skills

    Returns:
        List of paths to SKILL.md files found

    Security:
        - Only used by Alphaseek internals
        - Never exposed to agent
        - Called only at startup during skill discovery
    """
    if not base_path.exists():
        return []
    skill_files = list(base_path.rglob("SKILL.md"))
    return skill_files


def _validate_skill_path(path: Path, skill_dir: Path) -> bool:
    """Validate that a path is within the skill directory (no traversal).

    Args:
        path: Path to validate
        skill_dir: Skill directory root

    Returns:
        True if path is safe (within skill_dir), False otherwise

    Security:
        - Prevents path traversal attacks
        - Used by load_skill() function
    """
    try:
        # Resolve both paths to absolute
        resolved_path = path.resolve()
        resolved_skill_dir = skill_dir.resolve()

        # Check if path is relative to skill_dir
        resolved_path.relative_to(resolved_skill_dir)
        return True
    except (ValueError, RuntimeError):
        # Path is outside skill directory or couldn't be resolved
        return False
