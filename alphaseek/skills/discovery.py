"""Skill discovery from configured paths."""

import logging
from pathlib import Path

from alphaseek.skills.internal import _list_skill_directories
from alphaseek.skills.loader import SkillLoader, SkillLoadError
from alphaseek.skills.models import Skill
from alphaseek.utils.discovery import BaseDiscovery

logger = logging.getLogger(__name__)


class SkillDiscovery(BaseDiscovery):
    """Discovers skills from configured paths."""

    def __init__(self, discovery_paths: list[Path] | None = None):
        """Initialize skill discovery.

        Args:
            discovery_paths: List of paths to search for skills.
                             Later paths override earlier ones for same skill ID.
        """
        super().__init__(discovery_paths)

    def discover_skills(self) -> dict[str, Skill]:
        """Discover skills from all configured paths.

        Skills are discovered with priority handling:
        - Later paths override earlier paths for the same skill ID
        - This allows project-local skills to override global skills

        Returns:
            Dictionary mapping skill IDs to Skill objects
        """
        discovered: dict[str, Skill] = {}

        for base_path in self.discovery_paths:
            if not base_path.exists():
                logger.debug(f"Discovery path does not exist: {base_path}")
                continue

            logger.debug(f"Discovering skills in: {base_path}")

            # Find all SKILL.md files in this path using internal function
            skill_count = 0
            skill_files = _list_skill_directories(base_path)
            for skill_file in skill_files:
                skill_dir = skill_file.parent

                try:
                    skill = SkillLoader.load(skill_dir)

                    # Higher priority paths override
                    if skill.id in discovered:
                        logger.debug(
                            f"Overriding skill '{skill.id}' from {discovered[skill.id].path} "
                            f"with version from {skill_dir}"
                        )

                    discovered[skill.id] = skill
                    skill_count += 1

                except SkillLoadError as e:
                    logger.warning(f"Failed to load skill from {skill_dir}: {e}")
                    continue

            logger.debug(f"Found {skill_count} skill(s) in {base_path}")

        logger.debug(f"Discovered {len(discovered)} total skill(s)")
        return discovered

    def find_skill_by_name(self, name: str) -> Skill | None:
        """Find a skill by name (case-insensitive).

        Args:
            name: Skill name to search for

        Returns:
            Skill object if found, None otherwise
        """
        name_lower = name.lower()

        for skill in self.discover_skills().values():
            if skill.metadata.name.lower() == name_lower:
                return skill

        return None

    def find_skills_by_tag(self, tag: str) -> list[Skill]:
        """Find skills by tag.

        Args:
            tag: Tag to search for (case-insensitive)

        Returns:
            List of skills with the specified tag
        """
        tag_lower = tag.lower()
        results = []

        for skill in self.discover_skills().values():
            if any(t.lower() == tag_lower for t in skill.metadata.tags):
                results.append(skill)

        return results

    def search_skills(self, query: str) -> list[Skill]:
        """Search skills by query string.

        Searches in:
        - Skill name
        - Skill description
        - Tags

        Args:
            query: Search query (case-insensitive)

        Returns:
            List of matching skills
        """
        query_lower = query.lower()
        results = []

        for skill in self.discover_skills().values():
            # Search in name
            if query_lower in skill.metadata.name.lower():
                results.append(skill)
                continue

            # Search in description
            if query_lower in skill.metadata.description.lower():
                results.append(skill)
                continue

            # Search in tags
            if any(query_lower in tag.lower() for tag in skill.metadata.tags):
                results.append(skill)
                continue

        return results

    @staticmethod
    def get_default_discovery_paths() -> list[Path]:
        """Get default skill discovery paths.

        Returns:
            List of default paths in priority order (low to high)
        """
        paths = [
            Path.home() / ".alphaseek" / "skills",
            Path.home() / ".cursor" / "skills",
            Path.cwd() / "skills",
        ]

        return [p for p in paths if p.exists()]
