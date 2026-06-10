"""Skill loader for parsing SKILL.md files."""

import logging
from pathlib import Path
from typing import Any

import frontmatter

from alphaseek.skills.internal import _read_skill_file
from alphaseek.skills.models import Skill, SkillMetadata

logger = logging.getLogger(__name__)


class SkillLoadError(Exception):
    """Raised when skill cannot be loaded."""

    pass


class SkillLoader:
    """Loads and parses skills from disk."""

    @staticmethod
    def load(skill_dir: Path) -> Skill:
        """Load a skill from a directory.

        Args:
            skill_dir: Path to skill directory containing SKILL.md

        Returns:
            Loaded Skill object

        Raises:
            SkillLoadError: If skill cannot be loaded or parsed
        """
        if not skill_dir.exists():
            raise SkillLoadError(f"Skill directory not found: {skill_dir}")

        if not skill_dir.is_dir():
            raise SkillLoadError(f"Not a directory: {skill_dir}")

        skill_file = skill_dir / "SKILL.md"
        if not skill_file.exists():
            raise SkillLoadError(f"SKILL.md not found in {skill_dir}")

        try:
            # Parse SKILL.md with frontmatter using internal function
            content = _read_skill_file(skill_file)
            post = frontmatter.loads(content)

            # Extract metadata from frontmatter
            metadata = SkillLoader._parse_metadata(post.metadata)

            # Generate skill ID from directory name or metadata
            skill_id = SkillLoader._generate_skill_id(skill_dir, metadata)

            # Determine source (if available)
            source = SkillLoader._detect_source(skill_dir)

            return Skill(
                id=skill_id,
                path=skill_dir,
                metadata=metadata,
                enabled=True,
                source=source,
            )

        except Exception as e:
            raise SkillLoadError(f"Failed to load skill from {skill_dir}: {e}") from e

    @staticmethod
    def _parse_metadata(frontmatter_data: dict[str, Any]) -> SkillMetadata:
        """Parse metadata from frontmatter.

        Args:
            frontmatter_data: Dictionary from YAML frontmatter

        Returns:
            SkillMetadata object

        Raises:
            SkillLoadError: If required fields are missing
        """
        # Required fields
        required_fields = ["name", "version", "description"]
        missing_fields = [f for f in required_fields if f not in frontmatter_data]

        if missing_fields:
            raise SkillLoadError(f"Missing required metadata fields: {', '.join(missing_fields)}")

        # Parse tags (can be list or comma-separated string)
        tags = frontmatter_data.get("tags", [])
        if isinstance(tags, str):
            tags = [t.strip() for t in tags.split(",")]

        # Parse dependencies
        dependencies = frontmatter_data.get("dependencies", [])
        if not isinstance(dependencies, list):
            dependencies = []

        # Parse compatibility
        compatibility = frontmatter_data.get("compatibility", {})
        if not isinstance(compatibility, dict):
            compatibility = {}

        return SkillMetadata(
            name=frontmatter_data["name"],
            version=frontmatter_data["version"],
            description=frontmatter_data["description"],
            author=frontmatter_data.get("author"),
            license=frontmatter_data.get("license"),
            repository=frontmatter_data.get("repository"),
            tags=tags,
            dependencies=dependencies,
            compatibility=compatibility,
        )

    @staticmethod
    def _generate_skill_id(skill_dir: Path, metadata: SkillMetadata) -> str:
        """Generate skill ID from metadata name.

        Normalizes the name to lowercase with underscores (spaces become underscores).

        Args:
            skill_dir: Skill directory path (unused, kept for API compatibility)
            metadata: Skill metadata containing the name

        Returns:
            Normalized skill ID (e.g., "project_management")
        """
        # Normalize: lowercase, spaces to underscores
        return metadata.name.lower().replace(" ", "_")

    @staticmethod
    def _detect_source(skill_dir: Path) -> str | None:
        """Detect skill source from directory (e.g., Git URL).

        Args:
            skill_dir: Skill directory path

        Returns:
            Source URL or path, or None if not detected
        """
        # Check if skill is in a Git repository
        git_dir = skill_dir
        while git_dir != git_dir.parent:
            if (git_dir / ".git").exists():
                # Try to read Git remote URL
                try:
                    config_file = git_dir / ".git" / "config"
                    if config_file.exists():
                        content = config_file.read_text()
                        # Simple parsing of Git config for remote URL
                        for line in content.split("\n"):
                            if "url = " in line:
                                return line.split("url = ", 1)[1].strip()
                except Exception:
                    pass
                break
            git_dir = git_dir.parent

        # Return local path as fallback
        return f"local:{skill_dir}"

    @staticmethod
    def load_instructions(skill: Skill) -> str:
        """Load skill instructions (content without frontmatter).

        Args:
            skill: Skill object

        Returns:
            Skill instructions text

        Raises:
            SkillLoadError: If instructions cannot be loaded
        """
        skill_file = skill.path / "SKILL.md"
        if not skill_file.exists():
            raise SkillLoadError(f"SKILL.md not found at {skill_file}")

        try:
            with open(skill_file, encoding="utf-8") as f:
                post = frontmatter.load(f)
            return post.content
        except Exception as e:
            raise SkillLoadError(f"Failed to load instructions: {e}") from e

    @staticmethod
    def create_skill_template(skill_dir: Path, skill_name: str, **kwargs: Any) -> None:
        """Create a new skill from template.

        Args:
            skill_dir: Directory to create skill in
            skill_name: Name of the skill
            **kwargs: Additional metadata fields
        """
        skill_dir.mkdir(parents=True, exist_ok=True)

        # Default metadata
        author = kwargs.get("author", "Your Name")
        description = kwargs.get("description", "A helpful skill for agents")
        version = kwargs.get("version", "1.0.0")
        tags = kwargs.get("tags", [])

        # Generate SKILL.md template
        template = f"""---
name: {skill_name}
version: {version}
description: {description}
author: {author}
license: MIT
tags: {tags}
dependencies: []
compatibility:
  alphaseek: ">=0.1.0"
---

# {skill_name}

## Overview

[Describe what this skill does and when agents should use it]

## When to Use This Skill

Use this skill when:
- [Condition 1]
- [Condition 2]
- [Condition 3]

## Instructions

[Detailed instructions for the agent on how to use this skill]

### Step 1: [First Step]

[Instructions for first step]

### Step 2: [Second Step]

[Instructions for second step]

## Examples

### Example 1: [Example Name]

[Describe the example scenario]

```
[Example code or workflow]
```

## References

- [Reference 1]
- [Reference 2]
"""

        skill_file = skill_dir / "SKILL.md"
        skill_file.write_text(template, encoding="utf-8")

        logger.info(f"Created skill template at {skill_file}")
