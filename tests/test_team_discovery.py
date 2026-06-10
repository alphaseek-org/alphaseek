"""Tests for Agent Team discovery."""

from pathlib import Path

import pytest

from alphaseek.team.discovery import TeamDiscovery


class TestTeamDiscovery:
    """Tests for TeamDiscovery class."""

    @pytest.fixture
    def fixtures_path(self) -> Path:
        """Get the path to test fixtures."""
        return Path(__file__).parent / "fixtures" / "team"

    @pytest.fixture
    def discovery(self, fixtures_path: Path) -> TeamDiscovery:
        """Create a TeamDiscovery instance with fixtures."""
        return TeamDiscovery([fixtures_path])

    def test_discover_roles(self, discovery: TeamDiscovery):
        """Test discovering roles from fixtures."""
        roles = discovery.discover_roles()

        assert len(roles) == 4
        assert "programme-manager" in roles
        assert "developer" in roles
        assert "architect" in roles
        assert "qa" in roles

    def test_role_metadata(self, discovery: TeamDiscovery):
        """Test role metadata is parsed correctly."""
        roles = discovery.discover_roles()
        role = roles["programme-manager"]

        assert role.metadata.name == "programme-manager"
        assert "programme" in role.metadata.description.lower()
        assert "project_management" in role.metadata.skills

    def test_discover_members(self, discovery: TeamDiscovery):
        """Test discovering members from fixtures."""
        roles = discovery.discover_roles()
        members = discovery.discover_members(roles)

        assert len(members) == 5
        assert "klaus" in members
        assert "alice" in members
        assert "bob" in members
        assert "charlie" in members
        assert "diana" in members

    def test_member_metadata(self, discovery: TeamDiscovery):
        """Test member metadata is parsed correctly."""
        roles = discovery.discover_roles()
        members = discovery.discover_members(roles)
        member = members["klaus"]

        assert member.metadata.name == "klaus"
        assert member.metadata.role == "programme-manager"
        assert member.metadata.full_name == "Klaus Test"
        assert member.metadata.email == "klaus@test.example.com"
        assert member.role is not None
        assert member.role.id == "programme-manager"

    def test_member_role_resolution(self, discovery: TeamDiscovery):
        """Test that member roles are resolved correctly."""
        roles = discovery.discover_roles()
        members = discovery.discover_members(roles)

        # klaus should have programme-manager role
        klaus = members["klaus"]
        assert klaus.role is not None
        assert klaus.role.metadata.name == "programme-manager"

        # alice should have developer role
        alice = members["alice"]
        assert alice.role is not None
        assert alice.role.metadata.name == "developer"

    def test_discover_all(self, discovery: TeamDiscovery):
        """Test discovering all roles and members at once."""
        roles, members = discovery.discover_all()

        assert len(roles) == 4
        assert len(members) == 5

    def test_empty_team_path(self, tmp_path: Path):
        """Test discovery with empty team path."""
        discovery = TeamDiscovery([tmp_path])
        roles = discovery.discover_roles()
        members = discovery.discover_members()

        assert len(roles) == 0
        assert len(members) == 0

    def test_nonexistent_team_path(self, tmp_path: Path):
        """Test discovery with nonexistent team path."""
        nonexistent = tmp_path / "nonexistent"
        discovery = TeamDiscovery([nonexistent])
        roles = discovery.discover_roles()
        members = discovery.discover_members()

        assert len(roles) == 0
        assert len(members) == 0

    def test_invalid_role_frontmatter(self, tmp_path: Path):
        """Test handling of invalid role frontmatter."""
        # Create invalid role (missing required fields)
        roles_dir = tmp_path / "roles" / "invalid-role"
        roles_dir.mkdir(parents=True)
        spec_file = roles_dir / "SPEC.md"
        spec_file.write_text("---\nonly_name: test\n---\n\nInvalid spec")

        discovery = TeamDiscovery([tmp_path])
        roles = discovery.discover_roles()

        # Should skip invalid role
        assert len(roles) == 0

    def test_invalid_member_frontmatter(self, tmp_path: Path):
        """Test handling of invalid member frontmatter."""
        # Create invalid member (missing required fields)
        members_dir = tmp_path / "members" / "invalid-member"
        members_dir.mkdir(parents=True)
        intro_file = members_dir / "INTRO.md"
        intro_file.write_text("---\nonly_name: test\n---\n\nInvalid intro")

        discovery = TeamDiscovery([tmp_path])
        members = discovery.discover_members()

        # Should skip invalid member
        assert len(members) == 0

    def test_member_with_unknown_role(self, tmp_path: Path):
        """Test member with unknown role reference."""
        # Create member with unknown role
        members_dir = tmp_path / "members" / "orphan"
        members_dir.mkdir(parents=True)
        intro_file = members_dir / "INTRO.md"
        intro_file.write_text(
            "---\nname: orphan\ndescription: Test\nrole: nonexistent-role\n---\n\nOrphan member"
        )

        discovery = TeamDiscovery([tmp_path])
        roles = discovery.discover_roles()
        members = discovery.discover_members(roles)

        # Should still discover member, but role should be None
        assert "orphan" in members
        assert members["orphan"].role is None

    def test_multiple_discovery_paths_override(self, tmp_path: Path, fixtures_path: Path):
        """Test that later discovery paths override earlier ones."""
        # Create a custom team path with a member that overrides fixtures
        custom_path = tmp_path / "custom_team"
        members_dir = custom_path / "members" / "klaus"
        members_dir.mkdir(parents=True)
        intro_file = members_dir / "INTRO.md"
        intro_file.write_text(
            "---\nname: Custom Klaus\ndescription: Overridden member\nrole: developer\n---\n\n"
            "Custom Klaus from override path"
        )

        # fixtures_path first (lower priority), then custom_path (higher priority)
        discovery = TeamDiscovery([fixtures_path, custom_path])
        roles = discovery.discover_roles()
        members = discovery.discover_members(roles)

        # klaus should be overridden by custom path
        assert "klaus" in members
        assert members["klaus"].metadata.name == "Custom Klaus"
        assert members["klaus"].metadata.description == "Overridden member"

    def test_add_and_remove_discovery_path(self, tmp_path: Path, fixtures_path: Path):
        """Test adding and removing discovery paths."""
        discovery = TeamDiscovery([fixtures_path])

        new_path = tmp_path / "new_team"
        new_path.mkdir()

        result = discovery.add_discovery_path(new_path)
        assert result is True
        assert new_path in discovery.discovery_paths

        result = discovery.remove_discovery_path(new_path)
        assert result is True
        assert new_path not in discovery.discovery_paths

        result = discovery.remove_discovery_path(new_path)
        assert result is False
