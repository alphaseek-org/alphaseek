"""Tests for skills manager functionality."""

from pathlib import Path

import pytest

from alphaseek.skills.manager import SkillManager, get_default_skills_path


class TestGetDefaultSkillsPath:
    """Test cases for get_default_skills_path function."""

    def test_returns_path_or_none(self):
        """Test that get_default_skills_path returns Path or None."""
        result = get_default_skills_path()

        # Should return a Path (if package is installed) or None
        assert result is None or isinstance(result, Path)

    def test_path_is_directory_if_exists(self):
        """Test that returned path is a directory if it exists."""
        result = get_default_skills_path()

        if result is not None:
            assert result.is_dir()


@pytest.fixture
def temp_skills_dir(tmp_path):
    """Create a temporary directory with test skills."""
    skill1_dir = tmp_path / "test-skill"
    skill1_dir.mkdir()
    (skill1_dir / "SKILL.md").write_text(
        """---
name: Test Skill
version: 1.0.0
description: A test skill
tags:
  - testing
---
# Test Skill
Instructions here.
"""
    )
    return tmp_path


class TestSkillManager:
    """Test cases for SkillManager class."""

    def test_init_default(self):
        """Test initialization with defaults."""
        SkillManager.clear_singleton_cache()
        manager = SkillManager()

        assert manager is not None
        assert manager.validator is not None

    def test_init_with_discovery_paths(self, temp_skills_dir):
        """Test initialization with custom discovery paths."""
        SkillManager.clear_singleton_cache()
        manager = SkillManager(discovery_paths=[temp_skills_dir])

        # Discovery paths should include the provided path
        assert temp_skills_dir in manager.discovery.discovery_paths

    def test_discover_skills(self, temp_skills_dir):
        """Test discovering skills."""
        SkillManager.clear_singleton_cache()
        manager = SkillManager(discovery_paths=[temp_skills_dir])

        skills = manager.discover_skills()

        assert len(skills) >= 1
        assert "test_skill" in skills

    def test_discover_skills_force_refresh(self, temp_skills_dir):
        """Test forcing skill discovery refresh."""
        SkillManager.clear_singleton_cache()
        manager = SkillManager(discovery_paths=[temp_skills_dir])

        # First discovery
        skills1 = manager.discover_skills()

        # Add a new skill
        new_skill_dir = temp_skills_dir / "new-skill"
        new_skill_dir.mkdir()
        (new_skill_dir / "SKILL.md").write_text(
            """---
name: New Skill
version: 1.0.0
description: A new skill
---
# New Skill
"""
        )

        # Force refresh
        skills2 = manager.discover_skills(force_refresh=True)

        assert len(skills2) > len(skills1)
        assert "new_skill" in skills2

    def test_list_skills(self, temp_skills_dir):
        """Test listing skills returns skill objects."""
        SkillManager.clear_singleton_cache()
        manager = SkillManager(discovery_paths=[temp_skills_dir])

        skills = manager.list_skills()

        assert isinstance(skills, list)
        assert len(skills) >= 1
        # Should have our test skill
        skill_ids = [s.id for s in skills]
        assert "test_skill" in skill_ids

    def test_list_skills_enabled_only(self, temp_skills_dir):
        """Test listing only enabled skills."""
        SkillManager.clear_singleton_cache()
        manager = SkillManager(discovery_paths=[temp_skills_dir])

        skills = manager.list_skills(enabled_only=True)

        # All returned skills should be enabled
        for skill in skills:
            assert skill.enabled is True

    def test_get_skill(self, temp_skills_dir):
        """Test getting a specific skill."""
        SkillManager.clear_singleton_cache()
        manager = SkillManager(discovery_paths=[temp_skills_dir])

        skill = manager.get_skill("test_skill")

        assert skill is not None
        assert skill.metadata.name == "Test Skill"

    def test_get_skill_not_found(self, temp_skills_dir):
        """Test getting a non-existent skill."""
        SkillManager.clear_singleton_cache()
        manager = SkillManager(discovery_paths=[temp_skills_dir])

        skill = manager.get_skill("nonexistent_skill")

        assert skill is None

    def test_get_enabled_skills_context(self, temp_skills_dir):
        """Test getting enabled skills context string."""
        SkillManager.clear_singleton_cache()
        manager = SkillManager(discovery_paths=[temp_skills_dir])

        context = manager.get_enabled_skills_context()

        assert isinstance(context, str)
        # Should contain skill information
        assert "test_skill" in context.lower() or "Test Skill" in context

    def test_refresh_discovery(self, temp_skills_dir):
        """Test refreshing skill discovery."""
        SkillManager.clear_singleton_cache()
        manager = SkillManager(discovery_paths=[temp_skills_dir])

        initial_skills = manager.list_skills()

        # Add a new skill
        new_skill_dir = temp_skills_dir / "refreshed-skill"
        new_skill_dir.mkdir()
        (new_skill_dir / "SKILL.md").write_text(
            """---
name: Refreshed Skill
version: 1.0.0
description: A refreshed skill
---
# Refreshed Skill
"""
        )

        # Refresh discovery
        manager.refresh_discovery()
        updated_skills = manager.list_skills()

        assert len(updated_skills) > len(initial_skills)

    def test_clear_singleton_cache(self):
        """Test clearing singleton cache."""
        SkillManager.clear_singleton_cache()
        manager1 = SkillManager()

        SkillManager.clear_singleton_cache()
        manager2 = SkillManager()

        # After clearing cache, should get different instance
        assert manager1 is not manager2

    def test_get_cached_instances_count(self):
        """Test getting cached instances count returns 0 (singleton removed)."""
        SkillManager.clear_singleton_cache()

        count = SkillManager.get_cached_instances_count()
        # Singleton pattern was removed, always returns 0
        assert count == 0
