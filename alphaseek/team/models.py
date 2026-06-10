"""Data models for Agent Team management.

This module provides dataclasses for representing team roles and members,
following the same patterns as the skills module.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any


@dataclass
class RoleMetadata:
    """Metadata parsed from role SPEC.md frontmatter.

    Attributes:
        name: Role identifier (e.g., "release-manager")
        description: Brief description of the role
        skills: List of skills this role should have access to
        model_tags: List of tags for filtering which models to use
    """

    name: str
    description: str
    skills: list[str] = field(default_factory=list)
    model_tags: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        """Serialize metadata to dictionary."""
        return {
            "name": self.name,
            "description": self.description,
            "skills": self.skills,
            "model_tags": self.model_tags,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> RoleMetadata:
        """Deserialize metadata from dictionary."""
        return cls(
            name=data["name"],
            description=data["description"],
            skills=data.get("skills", []),
            model_tags=data.get("model_tags", []),
        )


@dataclass
class MemberMetadata:
    """Metadata parsed from member INTRO.md frontmatter.

    Attributes:
        name: Member identifier (e.g., "k82cn")
        description: Brief description of the member
        role: Reference to the role this member has
        full_name: Full display name of the member (optional)
        email: Email address of the member (optional)
    """

    name: str
    description: str
    role: str  # Reference to role name
    full_name: str | None = None
    email: str | None = None

    def to_dict(self) -> dict[str, Any]:
        """Serialize metadata to dictionary."""
        result = {
            "name": self.name,
            "description": self.description,
            "role": self.role,
        }
        if self.full_name is not None:
            result["full_name"] = self.full_name
        if self.email is not None:
            result["email"] = self.email
        return result

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> MemberMetadata:
        """Deserialize metadata from dictionary."""
        return cls(
            name=data["name"],
            description=data["description"],
            role=data["role"],
            full_name=data.get("full_name"),
            email=data.get("email"),
        )


@dataclass
class IssueTeamAssignment:
    """Team assignment for a GitHub issue session.

    Tracks which team members are assigned to work on an issue.
    The assignment is stable for the lifetime of the issue session.

    Attributes:
        tpm: TPM member ID responsible for driving both issue AND PR lifecycle
        architect: Architect member ID for design decisions
        dev_coder: Developer member ID for coding
        dev_reviewer: Developer member ID for code review
        qa: QA member ID for testing
    """

    tpm: str
    architect: str
    dev_coder: str
    dev_reviewer: str
    qa: str

    def to_dict(self) -> dict[str, Any]:
        """Serialize to dictionary."""
        return {
            "tpm": self.tpm,
            "architect": self.architect,
            "dev_coder": self.dev_coder,
            "dev_reviewer": self.dev_reviewer,
            "qa": self.qa,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> IssueTeamAssignment:
        """Deserialize from dictionary."""
        return cls(
            tpm=data["tpm"],
            architect=data["architect"],
            dev_coder=data["dev_coder"],
            dev_reviewer=data["dev_reviewer"],
            qa=data["qa"],
        )

    def get_all_members(self) -> list[str]:
        """Get list of all assigned member IDs."""
        return [self.tpm, self.architect, self.dev_coder, self.dev_reviewer, self.qa]

    def is_member_assigned(self, member_id: str) -> bool:
        """Check if a member is assigned to this issue."""
        return member_id in self.get_all_members()

    def get_member_role_in_issue(self, member_id: str) -> str | None:
        """Get the role a member has in this issue assignment.

        Returns:
            Role name (tpm, architect, dev_coder, dev_reviewer, qa) or None
        """
        if member_id == self.tpm:
            return "tpm"
        elif member_id == self.architect:
            return "architect"
        elif member_id == self.dev_coder:
            return "dev_coder"
        elif member_id == self.dev_reviewer:
            return "dev_reviewer"
        elif member_id == self.qa:
            return "qa"
        return None


@dataclass
class TeamAssignmentConfig:
    """Configuration for team assignment.

    Uses a simple dictionary mapping role names to counts.
    The role names should match the role metadata in team/roles/.

    Example config.toml:
        [team.assignment]
        tpm = 1
        architect = 1
        developer = 2
        qa = 1

    Attributes:
        roles: Dictionary mapping role name to count of members to assign
    """

    roles: dict[str, int] = field(
        default_factory=lambda: {
            "tpm": 1,
            "architect": 1,
            "developer": 2,  # 1 for coding, 1 for reviewing
            "qa": 1,
        }
    )

    def to_dict(self) -> dict[str, int]:
        """Serialize to dictionary (just the roles dict)."""
        return self.roles.copy()

    @classmethod
    def from_dict(cls, data: dict[str, int]) -> TeamAssignmentConfig:
        """Deserialize from dictionary.

        Args:
            data: Dictionary mapping role names to counts

        Returns:
            TeamAssignmentConfig instance
        """
        return cls(roles=data.copy())

    @classmethod
    def from_config(cls, config: Any) -> TeamAssignmentConfig:
        """Create from alphaseek Config object.

        Args:
            config: Alphaseek Config instance with team_assignment attribute

        Returns:
            TeamAssignmentConfig instance
        """
        roles = getattr(
            config,
            "team_assignment",
            {"tpm": 1, "architect": 1, "developer": 2, "qa": 1},
        )
        return cls(roles=roles.copy())

    def get_role_count(self, role: str) -> int:
        """Get the count for a specific role.

        Args:
            role: Role name (case-insensitive)

        Returns:
            Count for the role, or 0 if not configured
        """
        # Try exact match first
        if role in self.roles:
            return self.roles[role]
        # Try lowercase match
        role_lower = role.lower()
        for r, count in self.roles.items():
            if r.lower() == role_lower:
                return count
        return 0

    def get_all_roles(self) -> list[str]:
        """Get list of all configured roles."""
        return list(self.roles.keys())


@dataclass
class Role:
    """Represents a discovered role.

    Attributes:
        id: Directory name used as identifier
        path: Path to the role directory
        metadata: Parsed frontmatter metadata
    """

    id: str
    path: Path
    metadata: RoleMetadata

    def get_spec(self) -> str:
        """Load full SPEC.md content.

        Returns:
            The full content of SPEC.md file

        Raises:
            FileNotFoundError: If SPEC.md doesn't exist
        """
        spec_file = self.path / "SPEC.md"
        if not spec_file.exists():
            raise FileNotFoundError(f"SPEC.md not found at {spec_file}")
        return spec_file.read_text(encoding="utf-8")

    def to_dict(self) -> dict[str, Any]:
        """Serialize role to dictionary."""
        return {
            "id": self.id,
            "path": str(self.path),
            "metadata": self.metadata.to_dict(),
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> Role:
        """Deserialize role from dictionary."""
        return cls(
            id=data["id"],
            path=Path(data["path"]),
            metadata=RoleMetadata.from_dict(data["metadata"]),
        )


@dataclass
class Member:
    """Represents a discovered team member.

    Attributes:
        id: Directory name used as identifier
        path: Path to the member directory
        metadata: Parsed frontmatter metadata
        role: Resolved Role object (or None if role not found)
        model: Assigned model for this member (selected randomly on discovery)
    """

    id: str
    path: Path
    metadata: MemberMetadata
    role: Role | None = None
    model: str | None = None  # Model assigned to this member

    def get_intro(self) -> str:
        """Load full INTRO.md content.

        Returns:
            The full content of INTRO.md file

        Raises:
            FileNotFoundError: If INTRO.md doesn't exist
        """
        intro_file = self.path / "INTRO.md"
        if not intro_file.exists():
            raise FileNotFoundError(f"INTRO.md not found at {intro_file}")
        return intro_file.read_text(encoding="utf-8")

    def get_full_intro(self) -> str:
        """Load full introduction including role specification.

        Returns the member's INTRO.md content followed by their role's SPEC.md.
        Member names are prefixed with 'xflops-bot' to avoid accidentally
        mentioning unrelated GitHub users when posted to GitHub.

        Returns:
            Combined introduction and role specification

        Raises:
            FileNotFoundError: If INTRO.md doesn't exist
        """
        intro = self.get_intro()
        prefixed_name = f"xflops-bot-{self.metadata.name}"
        result = f"# {prefixed_name}\n\n{intro}"

        if self.role:
            try:
                role_spec = self.role.get_spec()
                return f"{result}\n\n---\n## Role: {self.role.metadata.name}\n---\n\n{role_spec}"
            except FileNotFoundError:
                pass

        return result

    def to_dict(self) -> dict[str, Any]:
        """Serialize member to dictionary."""
        return {
            "id": self.id,
            "path": str(self.path),
            "metadata": self.metadata.to_dict(),
            "role_id": self.role.id if self.role else None,
            "model": self.model,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any], roles: dict[str, Role] | None = None) -> Member:
        """Deserialize member from dictionary.

        Args:
            data: Dictionary data
            roles: Optional roles dictionary for resolving role reference

        Returns:
            Member instance
        """
        role = None
        if roles and data.get("role_id"):
            role = roles.get(data["role_id"])

        return cls(
            id=data["id"],
            path=Path(data["path"]),
            metadata=MemberMetadata.from_dict(data["metadata"]),
            role=role,
            model=data.get("model"),
        )
