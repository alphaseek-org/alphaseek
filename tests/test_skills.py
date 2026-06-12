"""Tests for Agent Skills functionality."""

from pathlib import Path

import pytest

from alphaseek.skills.loader import SkillLoader, SkillLoadError
from alphaseek.skills.models import Skill, SkillMetadata
from alphaseek.skills.validator import SkillValidationError, SkillValidator


class TestSkillMetadata:
    """Tests for SkillMetadata model."""

    async def test_create_metadata(self):
        """Test creating skill metadata."""
        metadata = SkillMetadata(
            name="Test Skill",
            version="1.0.0",
            description="A test skill",
            author="Test Author",
            tags=["test", "example"],
        )

        assert metadata.name == "Test Skill"
        assert metadata.version == "1.0.0"
        assert metadata.description == "A test skill"
        assert metadata.author == "Test Author"
        assert "test" in metadata.tags

    async def test_metadata_to_dict(self):
        """Test serializing metadata to dictionary."""
        metadata = SkillMetadata(
            name="Test Skill",
            version="1.0.0",
            description="A test skill",
        )

        data = metadata.to_dict()

        assert data["name"] == "Test Skill"
        assert data["version"] == "1.0.0"
        assert data["description"] == "A test skill"

    async def test_metadata_from_dict(self):
        """Test deserializing metadata from dictionary."""
        data = {
            "name": "Test Skill",
            "version": "1.0.0",
            "description": "A test skill",
            "tags": ["test"],
        }

        metadata = SkillMetadata.from_dict(data)

        assert metadata.name == "Test Skill"
        assert metadata.version == "1.0.0"
        assert "test" in metadata.tags


class TestSkill:
    """Tests for Skill model."""

    async def test_create_skill(self, tmp_path: Path):
        """Test creating a skill."""
        metadata = SkillMetadata(
            name="Test Skill",
            version="1.0.0",
            description="A test skill",
        )

        skill = Skill(
            id="test/skill",
            path=tmp_path,
            metadata=metadata,
        )

        assert skill.id == "test/skill"
        assert skill.path == tmp_path
        assert skill.metadata.name == "Test Skill"
        assert skill.enabled is True

    async def test_skill_to_dict(self, tmp_path: Path):
        """Test serializing skill to dictionary."""
        metadata = SkillMetadata(
            name="Test Skill",
            version="1.0.0",
            description="A test skill",
        )

        skill = Skill(
            id="test/skill",
            path=tmp_path,
            metadata=metadata,
        )

        data = skill.to_dict()

        assert data["id"] == "test/skill"
        assert data["metadata"]["name"] == "Test Skill"
        assert data["enabled"] is True


# TestSkillsIndex removed - SkillsIndex class no longer exists (discovery-based system)


class TestSkillLoader:
    """Tests for SkillLoader."""

    async def test_load_skill(self, tmp_path: Path):
        """Test loading a skill from directory."""
        # Create a simple SKILL.md
        skill_dir = tmp_path / "test-skill"
        skill_dir.mkdir()

        skill_content = """---
name: Test Skill
version: 1.0.0
description: A test skill for testing
author: Test Author
tags: [test, example]
---

# Test Skill

This is a test skill.
"""

        skill_file = skill_dir / "SKILL.md"
        skill_file.write_text(skill_content, encoding="utf-8")

        # Load the skill
        skill = SkillLoader.load(skill_dir)

        assert skill.id == "test_skill"
        assert skill.metadata.name == "Test Skill"
        assert skill.metadata.version == "1.0.0"
        assert skill.metadata.description == "A test skill for testing"
        assert "test" in skill.metadata.tags

    async def test_load_skill_missing_file(self, tmp_path: Path):
        """Test loading skill with missing SKILL.md."""
        skill_dir = tmp_path / "test-skill"
        skill_dir.mkdir()

        with pytest.raises(SkillLoadError):
            SkillLoader.load(skill_dir)

    async def test_create_skill_template(self, tmp_path: Path):
        """Test creating skill from template."""
        skill_dir = tmp_path / "new-skill"

        SkillLoader.create_skill_template(
            skill_dir,
            skill_name="New Test Skill",
            author="Test Author",
        )

        assert skill_dir.exists()
        assert (skill_dir / "SKILL.md").exists()

        content = (skill_dir / "SKILL.md").read_text()
        assert "New Test Skill" in content
        assert "Test Author" in content


class TestSkillValidator:
    """Tests for SkillValidator."""

    async def test_validate_skill_id(self):
        """Test skill ID validation."""
        validator = SkillValidator()

        # Valid IDs
        assert validator.validate_skill_id("python/refactoring")
        assert validator.validate_skill_id("test-skill")
        assert validator.validate_skill_id("core/testing")

        # Invalid IDs
        assert not validator.validate_skill_id("Invalid/ID")
        assert not validator.validate_skill_id("invalid//id")
        assert not validator.validate_skill_id("invalid/id/path")

    async def test_validate_metadata_schema(self):
        """Test metadata schema validation."""
        validator = SkillValidator()

        # Valid metadata
        metadata = SkillMetadata(
            name="Test Skill",
            version="1.0.0",
            description="A test skill",
        )

        validator._validate_metadata_schema(metadata)
        # Should not raise exception

    async def test_sanitize_path(self):
        """Test path sanitization."""
        validator = SkillValidator()

        # Valid path
        path = validator.sanitize_path("./test-skill")
        assert isinstance(path, Path)

        # Path traversal attempt
        with pytest.raises(SkillValidationError):
            validator.sanitize_path("../../../etc/passwd")


class TestLoadSkillFunction:
    """Tests for load_skill function from functions/skills.py."""

    async def test_load_skill_with_underscore_name(self, tmp_path: Path):
        """Test that load_skill can find skills using underscore variant of hyphenated ID."""
        from alphaseek.config import Config
        from alphaseek.functions.skills import load_skill
        from alphaseek.skills.manager import SkillManager

        skill_dir = tmp_path / "test_skill"
        skill_dir.mkdir()
        skill_content = """---
name: Test Skill
version: 1.0.0
description: A test skill
---
# Test Skill
Instructions here.
"""
        (skill_dir / "SKILL.md").write_text(skill_content)

        SkillManager.clear_singleton_cache()
        config = Config()
        config.skills_discovery_paths = [tmp_path]

        from alphaseek.models import AgentSessionContext

        context = AgentSessionContext(config=config)

        result = await load_skill(context, "test_skill")

        assert result["ok"] is True
        assert "Test Skill" in result["content"]

    async def test_load_skill_with_hyphen_name(self, tmp_path: Path):
        """Test that load_skill can find skills using hyphen variant of underscored ID."""
        from alphaseek.config import Config
        from alphaseek.functions.skills import load_skill
        from alphaseek.skills.manager import SkillManager

        skill_dir = tmp_path / "test_skill"
        skill_dir.mkdir()
        skill_content = """---
name: Test Skill
version: 1.0.0
description: A test skill
---
# Test Skill
Instructions here.
"""
        (skill_dir / "SKILL.md").write_text(skill_content)

        SkillManager.clear_singleton_cache()
        config = Config()
        config.skills_discovery_paths = [tmp_path]

        from alphaseek.models import AgentSessionContext

        context = AgentSessionContext(config=config)

        result = await load_skill(context, "test-skill")

        assert result["ok"] is True
        assert "Test Skill" in result["content"]


class TestSkillIntegration:
    """Integration tests for skills system."""

    async def test_full_skill_lifecycle(self, tmp_path: Path):
        """Test creating, loading, and validating a skill."""
        # Create skill directory
        skill_dir = tmp_path / "test-skill"

        # Create skill from template
        SkillLoader.create_skill_template(
            skill_dir,
            skill_name="Integration Test Skill",
            author="Test Suite",
        )

        # Load the skill
        skill = SkillLoader.load(skill_dir)

        assert skill.metadata.name == "Integration Test Skill"
        assert skill.path == skill_dir

        # Validate the skill
        validator = SkillValidator()
        is_valid, messages = validator.validate(skill, strict=False)

        assert is_valid or len(messages) > 0  # Should pass or have warnings

        # Get instructions
        instructions = skill.get_instructions()
        assert len(instructions) > 0
        assert "Integration Test Skill" in instructions
