"""Tests for Agent Team models."""

from pathlib import Path

import pytest

from alphaseek.team.models import (
    IssueTeamAssignment,
    Member,
    MemberMetadata,
    Role,
    RoleMetadata,
    TeamAssignmentConfig,
)


class TestRoleMetadata:
    """Tests for RoleMetadata model."""

    def test_create_metadata(self):
        """Test creating role metadata."""
        metadata = RoleMetadata(
            name="release-manager",
            description="The owner of project",
            skills=["project_management", "github"],
        )

        assert metadata.name == "release-manager"
        assert metadata.description == "The owner of project"
        assert "project_management" in metadata.skills
        assert "github" in metadata.skills

    def test_metadata_to_dict(self):
        """Test serializing metadata to dictionary."""
        metadata = RoleMetadata(
            name="release-manager",
            description="The owner of project",
            skills=["project_management"],
        )

        data = metadata.to_dict()

        assert data["name"] == "release-manager"
        assert data["description"] == "The owner of project"
        assert "project_management" in data["skills"]

    def test_metadata_from_dict(self):
        """Test deserializing metadata from dictionary."""
        data = {
            "name": "release-manager",
            "description": "The owner of project",
            "skills": ["project_management"],
        }

        metadata = RoleMetadata.from_dict(data)

        assert metadata.name == "release-manager"
        assert metadata.description == "The owner of project"
        assert "project_management" in metadata.skills

    def test_metadata_default_skills(self):
        """Test that skills default to empty list."""
        metadata = RoleMetadata(
            name="test-role",
            description="A test role",
        )

        assert metadata.skills == []


class TestMemberMetadata:
    """Tests for MemberMetadata model."""

    def test_create_metadata(self):
        """Test creating member metadata."""
        metadata = MemberMetadata(
            name="k82cn",
            description="A senior release-manager",
            role="release-manager",
        )

        assert metadata.name == "k82cn"
        assert metadata.description == "A senior release-manager"
        assert metadata.role == "release-manager"
        assert metadata.full_name is None
        assert metadata.email is None

    def test_create_metadata_with_optional_fields(self):
        """Test creating member metadata with full_name and email."""
        metadata = MemberMetadata(
            name="k82cn",
            description="A senior release-manager",
            role="release-manager",
            full_name="Klaus Chen",
            email="klaus@example.com",
        )

        assert metadata.name == "k82cn"
        assert metadata.full_name == "Klaus Chen"
        assert metadata.email == "klaus@example.com"

    def test_metadata_to_dict(self):
        """Test serializing metadata to dictionary."""
        metadata = MemberMetadata(
            name="k82cn",
            description="A senior release-manager",
            role="release-manager",
        )

        data = metadata.to_dict()

        assert data["name"] == "k82cn"
        assert data["description"] == "A senior release-manager"
        assert data["role"] == "release-manager"
        assert "full_name" not in data
        assert "email" not in data

    def test_metadata_to_dict_with_optional_fields(self):
        """Test serializing metadata with optional fields to dictionary."""
        metadata = MemberMetadata(
            name="k82cn",
            description="A senior release-manager",
            role="release-manager",
            full_name="Klaus Chen",
            email="klaus@example.com",
        )

        data = metadata.to_dict()

        assert data["full_name"] == "Klaus Chen"
        assert data["email"] == "klaus@example.com"

    def test_metadata_from_dict(self):
        """Test deserializing metadata from dictionary."""
        data = {
            "name": "k82cn",
            "description": "A senior release-manager",
            "role": "release-manager",
        }

        metadata = MemberMetadata.from_dict(data)

        assert metadata.name == "k82cn"
        assert metadata.description == "A senior release-manager"
        assert metadata.role == "release-manager"
        assert metadata.full_name is None
        assert metadata.email is None

    def test_metadata_from_dict_with_optional_fields(self):
        """Test deserializing metadata with optional fields from dictionary."""
        data = {
            "name": "k82cn",
            "description": "A senior release-manager",
            "role": "release-manager",
            "full_name": "Klaus Chen",
            "email": "klaus@example.com",
        }

        metadata = MemberMetadata.from_dict(data)

        assert metadata.full_name == "Klaus Chen"
        assert metadata.email == "klaus@example.com"


class TestRole:
    """Tests for Role model."""

    def test_create_role(self, tmp_path: Path):
        """Test creating a role."""
        metadata = RoleMetadata(
            name="release-manager",
            description="The owner of project",
        )

        role = Role(
            id="release-manager",
            path=tmp_path,
            metadata=metadata,
        )

        assert role.id == "release-manager"
        assert role.path == tmp_path
        assert role.metadata.name == "release-manager"

    def test_role_to_dict(self, tmp_path: Path):
        """Test serializing role to dictionary."""
        metadata = RoleMetadata(
            name="release-manager",
            description="The owner of project",
        )

        role = Role(
            id="release-manager",
            path=tmp_path,
            metadata=metadata,
        )

        data = role.to_dict()

        assert data["id"] == "release-manager"
        assert data["metadata"]["name"] == "release-manager"
        assert "path" in data

    def test_role_get_spec(self, tmp_path: Path):
        """Test loading role specification."""
        # Create SPEC.md
        spec_content = "---\nname: test\n---\n\nTest spec content"
        spec_file = tmp_path / "SPEC.md"
        spec_file.write_text(spec_content, encoding="utf-8")

        metadata = RoleMetadata(
            name="test",
            description="Test role",
        )

        role = Role(
            id="test",
            path=tmp_path,
            metadata=metadata,
        )

        spec = role.get_spec()

        assert "Test spec content" in spec

    def test_role_get_spec_not_found(self, tmp_path: Path):
        """Test loading role specification when file doesn't exist."""
        metadata = RoleMetadata(
            name="test",
            description="Test role",
        )

        role = Role(
            id="test",
            path=tmp_path,
            metadata=metadata,
        )

        with pytest.raises(FileNotFoundError):
            role.get_spec()


class TestMember:
    """Tests for Member model."""

    def test_create_member(self, tmp_path: Path):
        """Test creating a member."""
        metadata = MemberMetadata(
            name="k82cn",
            description="A senior release-manager",
            role="release-manager",
        )

        member = Member(
            id="k82cn",
            path=tmp_path,
            metadata=metadata,
        )

        assert member.id == "k82cn"
        assert member.path == tmp_path
        assert member.metadata.name == "k82cn"
        assert member.role is None

    def test_member_with_role(self, tmp_path: Path):
        """Test creating a member with resolved role."""
        role_metadata = RoleMetadata(
            name="release-manager",
            description="The owner of project",
        )
        role = Role(
            id="release-manager",
            path=tmp_path / "roles" / "release-manager",
            metadata=role_metadata,
        )

        member_metadata = MemberMetadata(
            name="k82cn",
            description="A senior release-manager",
            role="release-manager",
        )
        member = Member(
            id="k82cn",
            path=tmp_path / "members" / "k82cn",
            metadata=member_metadata,
            role=role,
        )

        assert member.role is not None
        assert member.role.id == "release-manager"

    def test_member_to_dict(self, tmp_path: Path):
        """Test serializing member to dictionary."""
        metadata = MemberMetadata(
            name="k82cn",
            description="A senior release-manager",
            role="release-manager",
        )

        member = Member(
            id="k82cn",
            path=tmp_path,
            metadata=metadata,
        )

        data = member.to_dict()

        assert data["id"] == "k82cn"
        assert data["metadata"]["name"] == "k82cn"
        assert data["role_id"] is None

    def test_member_get_intro(self, tmp_path: Path):
        """Test loading member introduction."""
        # Create INTRO.md
        intro_content = "---\nname: test\n---\n\nTest intro content"
        intro_file = tmp_path / "INTRO.md"
        intro_file.write_text(intro_content, encoding="utf-8")

        metadata = MemberMetadata(
            name="test",
            description="Test member",
            role="test-role",
        )

        member = Member(
            id="test",
            path=tmp_path,
            metadata=metadata,
        )

        intro = member.get_intro()

        assert "Test intro content" in intro

    def test_member_get_intro_not_found(self, tmp_path: Path):
        """Test loading member introduction when file doesn't exist."""
        metadata = MemberMetadata(
            name="test",
            description="Test member",
            role="test-role",
        )

        member = Member(
            id="test",
            path=tmp_path,
            metadata=metadata,
        )

        with pytest.raises(FileNotFoundError):
            member.get_intro()

    def test_member_get_full_intro_with_role(self, tmp_path: Path):
        """Test loading full introduction with role spec."""
        # Set up role directory
        role_dir = tmp_path / "roles" / "release-manager"
        role_dir.mkdir(parents=True)
        spec_file = role_dir / "SPEC.md"
        spec_file.write_text("---\nname: release-manager\n---\n\nRole spec content")

        # Set up member directory
        member_dir = tmp_path / "members" / "k82cn"
        member_dir.mkdir(parents=True)
        intro_file = member_dir / "INTRO.md"
        intro_file.write_text("---\nname: k82cn\n---\n\nMember intro content")

        # Create role
        role_metadata = RoleMetadata(
            name="release-manager",
            description="The owner of project",
        )
        role = Role(
            id="release-manager",
            path=role_dir,
            metadata=role_metadata,
        )

        # Create member with role
        member_metadata = MemberMetadata(
            name="k82cn",
            description="A senior release-manager",
            role="release-manager",
        )
        member = Member(
            id="k82cn",
            path=member_dir,
            metadata=member_metadata,
            role=role,
        )

        full_intro = member.get_full_intro()

        assert "xflops-bot-k82cn" in full_intro
        assert "Member intro content" in full_intro
        assert "Role spec content" in full_intro
        assert "Role: release-manager" in full_intro

    def test_member_with_model(self, tmp_path: Path):
        """Test creating a member with assigned model."""
        metadata = MemberMetadata(
            name="k82cn",
            description="A senior release-manager",
            role="release-manager",
        )

        member = Member(
            id="k82cn",
            path=tmp_path,
            metadata=metadata,
            model="gpt-4o",
        )

        assert member.model == "gpt-4o"

        # Test serialization
        data = member.to_dict()
        assert data["model"] == "gpt-4o"

    def test_member_from_dict_with_model(self, tmp_path: Path):
        """Test deserializing member with model from dictionary."""
        data = {
            "id": "k82cn",
            "path": str(tmp_path),
            "metadata": {
                "name": "k82cn",
                "description": "A senior release-manager",
                "role": "release-manager",
            },
            "role_id": None,
            "model": "gpt-4o-mini",
        }

        member = Member.from_dict(data)

        assert member.id == "k82cn"
        assert member.model == "gpt-4o-mini"


class TestIssueTeamAssignment:
    """Tests for IssueTeamAssignment model."""

    def test_create_assignment(self):
        """Test creating a team assignment."""
        assignment = IssueTeamAssignment(
            tpm="alice",
            architect="bob",
            dev_coder="charlie",
            dev_reviewer="diana",
            qa="eve",
        )

        assert assignment.tpm == "alice"
        assert assignment.architect == "bob"
        assert assignment.dev_coder == "charlie"
        assert assignment.dev_reviewer == "diana"
        assert assignment.qa == "eve"

    def test_to_dict(self):
        """Test serializing team assignment to dictionary."""
        assignment = IssueTeamAssignment(
            tpm="alice",
            architect="bob",
            dev_coder="charlie",
            dev_reviewer="diana",
            qa="eve",
        )

        data = assignment.to_dict()

        assert data["tpm"] == "alice"
        assert data["architect"] == "bob"
        assert data["dev_coder"] == "charlie"
        assert data["dev_reviewer"] == "diana"
        assert data["qa"] == "eve"

    def test_from_dict(self):
        """Test deserializing team assignment from dictionary."""
        data = {
            "tpm": "alice",
            "architect": "bob",
            "dev_coder": "charlie",
            "dev_reviewer": "diana",
            "qa": "eve",
        }

        assignment = IssueTeamAssignment.from_dict(data)

        assert assignment.tpm == "alice"
        assert assignment.architect == "bob"
        assert assignment.dev_coder == "charlie"
        assert assignment.dev_reviewer == "diana"
        assert assignment.qa == "eve"

    def test_get_all_members(self):
        """Test getting all assigned member IDs."""
        assignment = IssueTeamAssignment(
            tpm="alice",
            architect="bob",
            dev_coder="charlie",
            dev_reviewer="diana",
            qa="eve",
        )

        members = assignment.get_all_members()

        assert len(members) == 5
        assert "alice" in members
        assert "bob" in members
        assert "charlie" in members
        assert "diana" in members
        assert "eve" in members

    def test_is_member_assigned_true(self):
        """Test checking if a member is assigned."""
        assignment = IssueTeamAssignment(
            tpm="alice",
            architect="bob",
            dev_coder="charlie",
            dev_reviewer="diana",
            qa="eve",
        )

        assert assignment.is_member_assigned("alice") is True
        assert assignment.is_member_assigned("bob") is True
        assert assignment.is_member_assigned("charlie") is True

    def test_is_member_assigned_false(self):
        """Test checking if a non-assigned member."""
        assignment = IssueTeamAssignment(
            tpm="alice",
            architect="bob",
            dev_coder="charlie",
            dev_reviewer="diana",
            qa="eve",
        )

        assert assignment.is_member_assigned("george") is False
        assert assignment.is_member_assigned("unknown") is False

    def test_get_member_role_in_issue(self):
        """Test getting a member's role in the issue."""
        assignment = IssueTeamAssignment(
            tpm="alice",
            architect="bob",
            dev_coder="charlie",
            dev_reviewer="diana",
            qa="eve",
        )

        assert assignment.get_member_role_in_issue("alice") == "tpm"
        assert assignment.get_member_role_in_issue("bob") == "architect"
        assert assignment.get_member_role_in_issue("charlie") == "dev_coder"
        assert assignment.get_member_role_in_issue("diana") == "dev_reviewer"
        assert assignment.get_member_role_in_issue("eve") == "qa"

    def test_get_member_role_in_issue_not_found(self):
        """Test getting role for non-assigned member returns None."""
        assignment = IssueTeamAssignment(
            tpm="alice",
            architect="bob",
            dev_coder="charlie",
            dev_reviewer="diana",
            qa="eve",
        )

        assert assignment.get_member_role_in_issue("george") is None
        assert assignment.get_member_role_in_issue("unknown") is None


class TestTeamAssignmentConfig:
    """Tests for TeamAssignmentConfig model."""

    def test_create_default_config(self):
        """Test creating config with default values."""
        config = TeamAssignmentConfig()

        assert config.roles["tpm"] == 1
        assert config.roles["architect"] == 1
        assert config.roles["developer"] == 2
        assert config.roles["qa"] == 1

    def test_create_custom_config(self):
        """Test creating config with custom values."""
        config = TeamAssignmentConfig(
            roles={
                "tpm": 2,
                "architect": 1,
                "developer": 4,
                "qa": 2,
            }
        )

        assert config.roles["tpm"] == 2
        assert config.roles["developer"] == 4
        assert config.roles["qa"] == 2

    def test_to_dict(self):
        """Test serializing config to dictionary."""
        config = TeamAssignmentConfig(
            roles={
                "tpm": 1,
                "architect": 1,
                "developer": 2,
                "qa": 1,
            }
        )

        data = config.to_dict()

        assert data["tpm"] == 1
        assert data["architect"] == 1
        assert data["developer"] == 2
        assert data["qa"] == 1

    def test_from_dict(self):
        """Test deserializing config from dictionary."""
        data = {
            "tpm": 2,
            "architect": 1,
            "developer": 3,
            "qa": 1,
        }

        config = TeamAssignmentConfig.from_dict(data)

        assert config.roles["tpm"] == 2
        assert config.roles["developer"] == 3

    def test_get_role_count(self):
        """Test getting role count."""
        config = TeamAssignmentConfig(
            roles={
                "tpm": 1,
                "Developer": 3,  # Different case
                "qa": 2,
            }
        )

        assert config.get_role_count("tpm") == 1
        assert config.get_role_count("Developer") == 3
        assert config.get_role_count("developer") == 3  # Case insensitive
        assert config.get_role_count("qa") == 2
        assert config.get_role_count("unknown") == 0

    def test_get_all_roles(self):
        """Test getting all configured roles."""
        config = TeamAssignmentConfig(
            roles={
                "tpm": 1,
                "architect": 1,
                "developer": 2,
            }
        )

        roles = config.get_all_roles()

        assert "tpm" in roles
        assert "architect" in roles
        assert "developer" in roles
        assert len(roles) == 3

    def test_from_config_object(self):
        """Test creating config from a mock config object."""

        class MockConfig:
            team_assignment = {
                "pm": 2,
                "architect": 1,
                "developer": 4,
                "tester": 2,
            }

        mock_config = MockConfig()
        config = TeamAssignmentConfig.from_config(mock_config)

        assert config.roles["pm"] == 2
        assert config.roles["architect"] == 1
        assert config.roles["developer"] == 4
        assert config.roles["tester"] == 2

    def test_from_config_with_missing_attrs(self):
        """Test creating config from object with missing attributes uses defaults."""

        class MinimalConfig:
            pass  # No team_assignment attribute

        minimal_config = MinimalConfig()
        config = TeamAssignmentConfig.from_config(minimal_config)

        # Should use defaults
        assert config.roles["tpm"] == 1
        assert config.roles["architect"] == 1
        assert config.roles["developer"] == 2
        assert config.roles["qa"] == 1
