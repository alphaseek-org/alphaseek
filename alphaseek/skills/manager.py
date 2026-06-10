"""Simplified Skill Manager - Discovery and validation only.

This is the new simplified SkillManager that focuses on:
- Skill discovery from configured paths
- Skill validation
- Providing skill context to the agent

Removed features (from old version):
- Installation workflow
- Registry integration
- Index persistence
- Skills directory management

Note: Singleton pattern was removed due to path caching issues in
distributed environments (e.g., Flame with UV temporary builds).

Default Skills:
- Default skills are bundled with the alphaseek package at alphaseek/data/skills/
- Use get_default_skills_path() to get the default skills directory
- Custom skills with the same name will override default skills
"""

import logging
from pathlib import Path

from alphaseek.skills.discovery import SkillDiscovery
from alphaseek.skills.models import Skill
from alphaseek.skills.validator import SkillValidator
from alphaseek.utils.resources import get_default_data_path

logger = logging.getLogger(__name__)


def get_default_skills_path() -> Path | None:
    """Get the default skills directory path from the alphaseek package."""
    return get_default_data_path("skills")


class SkillManagerError(Exception):
    """Raised when skill manager operation fails."""

    pass


class SkillManager:
    """Manages skill discovery and loading (simplified).

    This version focuses on discovery only - no installation workflow.
    Skills are discovered from configured paths and loaded via internal functions.

    Default Skills:
        Default skills bundled with the alphaseek package are always included
        in the discovery paths. Custom skills with the same name will override
        the default skills.
    """

    def __init__(
        self,
        discovery_paths: list[Path] | None = None,
        max_skill_size_mb: int = 100,
    ):
        """Initialize skill manager.

        Args:
            discovery_paths: Paths to discover skills from. If None, defaults to
                            ./skills in current working directory. Custom skills
                            in these paths will override default skills with the
                            same name.
            max_skill_size_mb: Maximum skill size in MB for validation
        """
        if discovery_paths is None:
            discovery_paths = [Path.cwd() / "skills"]

        # Always prepend default skills path (lowest priority - can be overridden by custom skills)
        default_skills_path = get_default_skills_path()
        if default_skills_path and default_skills_path not in discovery_paths:
            discovery_paths = [default_skills_path] + list(discovery_paths)

        self._discovery_paths = discovery_paths

        self.discovery = SkillDiscovery(discovery_paths=discovery_paths)
        self.validator = SkillValidator(max_size_mb=max_skill_size_mb)
        self._max_skill_size_mb = max_skill_size_mb  # Store for pickle

        self._skill_cache: dict[str, Skill] | None = None

        logger.debug(f"[SKILL-MANAGER] Initialized with {len(discovery_paths)} discovery path(s)")

    def __getstate__(self) -> dict:
        """Prepare state for pickling.

        Stores user-provided discovery paths (excluding auto-added default path)
        so that the default path can be recalculated on the remote machine.
        """
        # Filter out the default skills path - it will be recalculated on unpickle
        default_path = get_default_skills_path()
        user_paths = [p for p in self._discovery_paths if p != default_path]

        return {
            "_user_discovery_paths": user_paths,
            "_max_skill_size_mb": self._max_skill_size_mb,
            # Don't pickle caches - they'll be rebuilt on demand
        }

    def __setstate__(self, state: dict) -> None:
        """Restore state after unpickling.

        Recalculates the default skills path for the current environment
        (which may be a remote machine with different paths).
        """
        user_paths = state.get("_user_discovery_paths", [])
        max_skill_size_mb = state.get("_max_skill_size_mb", 100)

        # Recalculate default path for this environment
        default_skills_path = get_default_skills_path()
        if default_skills_path:
            discovery_paths = [default_skills_path] + user_paths
        else:
            discovery_paths = user_paths if user_paths else [Path.cwd() / "skills"]
            logger.warning("[SKILL-MANAGER] Unpickle: could not find default skills path")

        self._discovery_paths = discovery_paths
        self._max_skill_size_mb = max_skill_size_mb

        self.discovery = SkillDiscovery(discovery_paths=discovery_paths)
        self.validator = SkillValidator(max_size_mb=max_skill_size_mb)

        self._skill_cache: dict[str, Skill] | None = None

        logger.info(f"[SKILL-MANAGER] Initialized with {len(discovery_paths)} discovery path(s)")

    def discover_skills(self, force_refresh: bool = False) -> dict[str, Skill]:
        """Discover skills from all configured paths.

        Skills are cached after first discovery. Use force_refresh=True to re-scan.

        Args:
            force_refresh: If True, clear cache and re-discover skills

        Returns:
            Dictionary mapping skill IDs to Skill objects
        """
        if self._skill_cache is not None and not force_refresh:
            return self._skill_cache

        discovered = self.discovery.discover_skills()
        self._skill_cache = discovered

        logger.info(
            f"[SKILL-MANAGER] Discovered {len(discovered)} skill(s): {list(discovered.keys())}"
        )

        return discovered

    def get_skill(self, skill_id: str) -> Skill | None:
        """Get a skill by ID.

        Args:
            skill_id: Skill ID

        Returns:
            Skill object or None if not found
        """
        discovered = self.discover_skills()
        return discovered.get(skill_id)

    def list_skills(self, enabled_only: bool = False) -> list[Skill]:
        """List discovered skills.

        Args:
            enabled_only: If True, only return enabled skills

        Returns:
            List of skills
        """
        discovered = self.discover_skills()
        skills = list(discovered.values())

        if enabled_only:
            skills = [s for s in skills if s.enabled]

        return skills

    def validate_skill(self, skill_path: Path) -> tuple[bool, list[str]]:
        """Validate a skill directory.

        Args:
            skill_path: Path to skill directory

        Returns:
            Tuple of (is_valid, validation_messages)
        """
        try:
            from alphaseek.skills.loader import SkillLoader

            skill = SkillLoader.load(skill_path)
            return self.validator.validate(skill, strict=False)
        except Exception as e:
            logger.error(f"[SKILL-MANAGER] Validation error: {e}")
            return (False, [f"Failed to load skill: {str(e)}"])

    def get_enabled_skills_context(self) -> str:
        """Get context string for enabled skills to inject into agent.

        Returns:
            Formatted string with skill instructions
        """
        enabled_skills = self.list_skills(enabled_only=True)

        if not enabled_skills:
            return ""

        context_parts = [
            "# Available Skills",
            "",
            "The following skills are available for use:",
            "",
        ]

        for skill in enabled_skills:
            context_parts.append(f"## {skill.metadata.name} ({skill.id})")
            context_parts.append(f"{skill.metadata.description}")
            context_parts.append("")

            # Include full skill instructions
            try:
                instructions = skill.get_instructions()
                context_parts.append(instructions)
                context_parts.append("")
            except Exception as e:
                logger.warning(f"[SKILL-MANAGER] Failed to load instructions for {skill.id}: {e}")

        return "\n".join(context_parts)

    def refresh_discovery(self) -> None:
        """Force refresh of skill discovery cache."""
        self._skill_cache = None
        self.discover_skills(force_refresh=True)

    @classmethod
    @classmethod
    def clear_singleton_cache(cls) -> None:
        """No-op for backwards compatibility.

        Singleton pattern was removed - this method is kept for API compatibility.
        """

    @classmethod
    def get_cached_instances_count(cls) -> int:
        """Returns 0 for backwards compatibility.

        Singleton pattern was removed - this method is kept for API compatibility.
        """
        return 0
