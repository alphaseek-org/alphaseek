"""Team discovery from configured paths.

Discovers roles and members from the team directory structure:
  team/
  ├── roles/
  │   ├── <role-name>/
  │   │   └── SPEC.md
  │   └── ...
  └── members/
      ├── <member-name>/
      │   └── INTRO.md
      └── ...

Supports multiple discovery paths with priority handling:
- Later paths override earlier paths for the same role/member ID
- This allows project-local teams to override default/global teams
"""

from __future__ import annotations

import logging
from pathlib import Path
from typing import Any

import frontmatter

from alphaseek.team.models import Member, MemberMetadata, Role, RoleMetadata
from alphaseek.utils.discovery import BaseDiscovery

logger = logging.getLogger(__name__)


class TeamLoadError(Exception):
    """Raised when team role or member cannot be loaded."""

    pass


class TeamDiscovery(BaseDiscovery):
    """Discovers team roles and members from configured paths."""

    def __init__(self, discovery_paths: list[Path] | None = None):
        """Initialize team discovery.

        Args:
            discovery_paths: List of paths to search for team directories.
                           Each path should contain roles/ and/or members/ subdirs.
                           Later paths override earlier ones for same role/member ID.
        """
        super().__init__(discovery_paths)

    def discover_roles(self) -> dict[str, Role]:
        """Discover roles from team/roles/ directories across all discovery paths.

        Roles are discovered with priority handling:
        - Later paths override earlier paths for the same role ID
        - This allows project-local roles to override global roles

        Returns:
            Dictionary mapping role IDs to Role objects
        """
        discovered: dict[str, Role] = {}

        for base_path in self.discovery_paths:
            roles_path = base_path / "roles"

            if not roles_path.exists():
                logger.debug(f"Roles path does not exist: {roles_path}")
                continue

            logger.debug(f"Discovering roles in: {roles_path}")

            for role_dir in roles_path.iterdir():
                if not role_dir.is_dir():
                    continue

                spec_file = role_dir / "SPEC.md"
                if not spec_file.exists():
                    logger.debug(f"Skipping {role_dir.name}: no SPEC.md found")
                    continue

                try:
                    role = self._load_role(role_dir)

                    # Higher priority paths override
                    if role.id in discovered:
                        logger.debug(
                            f"Overriding role '{role.id}' from {discovered[role.id].path} "
                            f"with version from {role_dir}"
                        )

                    discovered[role.id] = role
                    logger.debug(f"Discovered role: {role.id}")
                except TeamLoadError as e:
                    logger.warning(f"Failed to load role from {role_dir}: {e}")
                    continue

        logger.info(f"Discovered {len(discovered)} role(s)")
        return discovered

    def discover_members(self, roles: dict[str, Role] | None = None) -> dict[str, Member]:
        """Discover members from team/members/ directories across all discovery paths.

        Members are discovered with priority handling:
        - Later paths override earlier paths for the same member ID
        - This allows project-local members to override global members

        Args:
            roles: Optional roles dictionary for resolving role references

        Returns:
            Dictionary mapping member IDs to Member objects
        """
        discovered: dict[str, Member] = {}

        for base_path in self.discovery_paths:
            members_path = base_path / "members"

            if not members_path.exists():
                logger.debug(f"Members path does not exist: {members_path}")
                continue

            logger.debug(f"Discovering members in: {members_path}")

            for member_dir in members_path.iterdir():
                if not member_dir.is_dir():
                    continue

                intro_file = member_dir / "INTRO.md"
                if not intro_file.exists():
                    logger.debug(f"Skipping {member_dir.name}: no INTRO.md found")
                    continue

                try:
                    member = self._load_member(member_dir, roles)

                    # Higher priority paths override
                    if member.id in discovered:
                        logger.debug(
                            f"Overriding member '{member.id}' from {discovered[member.id].path} "
                            f"with version from {member_dir}"
                        )

                    discovered[member.id] = member
                    logger.debug(f"Discovered member: {member.id} (role: {member.metadata.role})")
                except TeamLoadError as e:
                    logger.warning(f"Failed to load member from {member_dir}: {e}")
                    continue

        logger.info(f"Discovered {len(discovered)} member(s)")
        return discovered

    def discover_all(self) -> tuple[dict[str, Role], dict[str, Member]]:
        """Discover all roles and members from all discovery paths.

        Returns:
            Tuple of (roles_dict, members_dict)
        """
        roles = self.discover_roles()
        members = self.discover_members(roles)
        return roles, members

    def _load_role(self, role_dir: Path) -> Role:
        """Load a role from a directory.

        Args:
            role_dir: Path to role directory containing SPEC.md

        Returns:
            Loaded Role object

        Raises:
            TeamLoadError: If role cannot be loaded or parsed
        """
        spec_file = role_dir / "SPEC.md"

        try:
            content = spec_file.read_text(encoding="utf-8")
            post = frontmatter.loads(content)
            metadata = self._parse_role_metadata(post.metadata)

            return Role(
                id=role_dir.name,
                path=role_dir,
                metadata=metadata,
            )
        except Exception as e:
            raise TeamLoadError(f"Failed to load role from {role_dir}: {e}") from e

    def _load_member(self, member_dir: Path, roles: dict[str, Role] | None = None) -> Member:
        """Load a member from a directory.

        Args:
            member_dir: Path to member directory containing INTRO.md
            roles: Optional roles dictionary for resolving role reference

        Returns:
            Loaded Member object

        Raises:
            TeamLoadError: If member cannot be loaded or parsed
        """
        intro_file = member_dir / "INTRO.md"

        try:
            content = intro_file.read_text(encoding="utf-8")
            post = frontmatter.loads(content)
            metadata = self._parse_member_metadata(post.metadata)

            # Resolve role reference
            role = None
            if roles and metadata.role:
                role = roles.get(metadata.role)
                if role is None:
                    logger.warning(
                        f"Member {member_dir.name} references unknown role: {metadata.role}"
                    )

            return Member(
                id=member_dir.name,
                path=member_dir,
                metadata=metadata,
                role=role,
            )
        except Exception as e:
            raise TeamLoadError(f"Failed to load member from {member_dir}: {e}") from e

    def _parse_role_metadata(self, frontmatter_data: dict[str, Any]) -> RoleMetadata:
        """Parse role metadata from frontmatter.

        Args:
            frontmatter_data: Dictionary from YAML frontmatter

        Returns:
            RoleMetadata object

        Raises:
            TeamLoadError: If required fields are missing
        """
        required_fields = ["name", "description"]
        missing_fields = [f for f in required_fields if f not in frontmatter_data]

        if missing_fields:
            raise TeamLoadError(f"Missing required role fields: {', '.join(missing_fields)}")

        # Parse skills (can be list or comma-separated string)
        skills = frontmatter_data.get("skills", [])
        if isinstance(skills, str):
            skills = [s.strip() for s in skills.split(",") if s.strip()]

        # Parse model_tags (can be list or comma-separated string)
        model_tags = frontmatter_data.get("model_tags", [])
        if isinstance(model_tags, str):
            model_tags = [t.strip() for t in model_tags.split(",") if t.strip()]

        return RoleMetadata(
            name=frontmatter_data["name"],
            description=frontmatter_data["description"],
            skills=skills,
            model_tags=model_tags,
        )  # End of return RoleMetadata

    def _parse_member_metadata(self, frontmatter_data: dict[str, Any]) -> MemberMetadata:
        """Parse member metadata from frontmatter.

        Args:
            frontmatter_data: Dictionary from YAML frontmatter

        Returns:
            MemberMetadata object

        Raises:
            TeamLoadError: If required fields are missing
        """
        required_fields = ["name", "description", "role"]
        missing_fields = [f for f in required_fields if f not in frontmatter_data]

        if missing_fields:
            raise TeamLoadError(f"Missing required member fields: {', '.join(missing_fields)}")

        return MemberMetadata(
            name=frontmatter_data["name"],
            description=frontmatter_data["description"],
            role=frontmatter_data["role"],
            full_name=frontmatter_data.get("full_name"),
            email=frontmatter_data.get("email"),
        )
