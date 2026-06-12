"""Data models for Agent Skills."""

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from alphaseek.skills.internal import _read_skill_file


@dataclass
class SkillMetadata:
    """Metadata parsed from SKILL.md frontmatter."""

    name: str
    version: str
    description: str
    author: str | None = None
    license: str | None = None
    repository: str | None = None
    tags: list[str] = field(default_factory=list)
    dependencies: list[str] = field(default_factory=list)
    compatibility: dict[str, str] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        """Serialize metadata to dictionary."""
        return {
            "name": self.name,
            "version": self.version,
            "description": self.description,
            "author": self.author,
            "license": self.license,
            "repository": self.repository,
            "tags": self.tags,
            "dependencies": self.dependencies,
            "compatibility": self.compatibility,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "SkillMetadata":
        """Deserialize metadata from dictionary."""
        return cls(
            name=data["name"],
            version=data["version"],
            description=data["description"],
            author=data.get("author"),
            license=data.get("license"),
            repository=data.get("repository"),
            tags=data.get("tags", []),
            dependencies=data.get("dependencies", []),
            compatibility=data.get("compatibility", {}),
        )


@dataclass
class Skill:
    """Represents a discovered skill (simplified - no installation)."""

    id: str  # Unique identifier (e.g., "python/refactoring")
    path: Path  # Path to skill directory
    metadata: SkillMetadata
    enabled: bool = True
    source: str | None = None  # Source URL or path (optional)

    def get_instructions(self) -> str:
        """Load SKILL.md content using internal function.

        Returns:
            The full content of SKILL.md file

        Raises:
            FileNotFoundError: If SKILL.md doesn't exist
        """
        skill_file = self.path / "SKILL.md"
        if not skill_file.exists():
            raise FileNotFoundError(f"SKILL.md not found at {skill_file}")
        return _read_skill_file(skill_file)

    def get_resources(self) -> list[Path]:
        """List all resource files in skill directory.

        Returns:
            List of paths to all files in the skill directory
        """
        if not self.path.exists():
            return []
        return [f for f in self.path.rglob("*") if f.is_file()]

    def to_dict(self) -> dict[str, Any]:
        """Serialize skill to dictionary."""
        return {
            "id": self.id,
            "path": str(self.path),
            "metadata": self.metadata.to_dict(),
            "enabled": self.enabled,
            "source": self.source,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "Skill":
        """Deserialize skill from dictionary."""
        return cls(
            id=data["id"],
            path=Path(data["path"]),
            metadata=SkillMetadata.from_dict(data["metadata"]),
            enabled=data.get("enabled", True),
            source=data.get("source"),
        )
