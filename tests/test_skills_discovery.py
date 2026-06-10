"""Tests for skills discovery functionality."""

from pathlib import Path

import pytest

from alphaseek.skills.discovery import SkillDiscovery


@pytest.fixture
def temp_skills_dir(tmp_path):
    """Create a temporary directory with test skills."""
    # Create skill 1
    skill1_dir = tmp_path / "test-skill-1"
    skill1_dir.mkdir()
    (skill1_dir / "SKILL.md").write_text(
        """---
name: Test Skill One
version: 1.0.0
description: First test skill
tags:
  - testing
  - example
---
# Test Skill One
Instructions here.
"""
    )

    # Create skill 2
    skill2_dir = tmp_path / "test-skill-2"
    skill2_dir.mkdir()
    (skill2_dir / "SKILL.md").write_text(
        """---
name: Test Skill Two
version: 2.0.0
description: Second test skill with different tags
tags:
  - production
  - api
---
# Test Skill Two
More instructions.
"""
    )

    return tmp_path


class TestSkillDiscovery:
    """Test cases for SkillDiscovery class."""

    def test_init_with_paths(self, temp_skills_dir):
        """Test initialization with discovery paths."""
        discovery = SkillDiscovery(discovery_paths=[temp_skills_dir])

        assert len(discovery.discovery_paths) == 1
        assert discovery.discovery_paths[0] == temp_skills_dir

    def test_init_without_paths(self):
        """Test initialization without paths."""
        discovery = SkillDiscovery()

        assert discovery.discovery_paths == []

    def test_discover_skills(self, temp_skills_dir):
        """Test discovering skills from paths."""
        discovery = SkillDiscovery(discovery_paths=[temp_skills_dir])

        skills = discovery.discover_skills()

        assert len(skills) == 2
        assert "test_skill_one" in skills
        assert "test_skill_two" in skills

    def test_discover_skills_empty_path(self, tmp_path):
        """Test discovering from empty directory."""
        discovery = SkillDiscovery(discovery_paths=[tmp_path])

        skills = discovery.discover_skills()

        assert len(skills) == 0

    def test_discover_skills_nonexistent_path(self):
        """Test discovering from non-existent path."""
        discovery = SkillDiscovery(discovery_paths=[Path("/nonexistent/path")])

        skills = discovery.discover_skills()

        assert len(skills) == 0

    def test_find_skill_by_name(self, temp_skills_dir):
        """Test finding skill by name."""
        discovery = SkillDiscovery(discovery_paths=[temp_skills_dir])

        skill = discovery.find_skill_by_name("Test Skill One")

        assert skill is not None
        assert skill.metadata.name == "Test Skill One"

    def test_find_skill_by_name_case_insensitive(self, temp_skills_dir):
        """Test finding skill by name is case-insensitive."""
        discovery = SkillDiscovery(discovery_paths=[temp_skills_dir])

        skill = discovery.find_skill_by_name("test skill one")

        assert skill is not None
        assert skill.metadata.name == "Test Skill One"

    def test_find_skill_by_name_not_found(self, temp_skills_dir):
        """Test finding skill by name that doesn't exist."""
        discovery = SkillDiscovery(discovery_paths=[temp_skills_dir])

        skill = discovery.find_skill_by_name("Nonexistent Skill")

        assert skill is None

    def test_find_skills_by_tag(self, temp_skills_dir):
        """Test finding skills by tag."""
        discovery = SkillDiscovery(discovery_paths=[temp_skills_dir])

        skills = discovery.find_skills_by_tag("testing")

        assert len(skills) == 1
        assert skills[0].metadata.name == "Test Skill One"

    def test_find_skills_by_tag_case_insensitive(self, temp_skills_dir):
        """Test finding skills by tag is case-insensitive."""
        discovery = SkillDiscovery(discovery_paths=[temp_skills_dir])

        skills = discovery.find_skills_by_tag("TESTING")

        assert len(skills) == 1

    def test_find_skills_by_tag_not_found(self, temp_skills_dir):
        """Test finding skills by tag that doesn't exist."""
        discovery = SkillDiscovery(discovery_paths=[temp_skills_dir])

        skills = discovery.find_skills_by_tag("nonexistent-tag")

        assert len(skills) == 0

    def test_search_skills_by_name(self, temp_skills_dir):
        """Test searching skills by name."""
        discovery = SkillDiscovery(discovery_paths=[temp_skills_dir])

        results = discovery.search_skills("One")

        assert len(results) == 1
        assert results[0].metadata.name == "Test Skill One"

    def test_search_skills_by_description(self, temp_skills_dir):
        """Test searching skills by description."""
        discovery = SkillDiscovery(discovery_paths=[temp_skills_dir])

        results = discovery.search_skills("Second test")

        assert len(results) == 1
        assert results[0].metadata.name == "Test Skill Two"

    def test_search_skills_by_tag(self, temp_skills_dir):
        """Test searching skills by tag."""
        discovery = SkillDiscovery(discovery_paths=[temp_skills_dir])

        results = discovery.search_skills("production")

        assert len(results) == 1
        assert results[0].metadata.name == "Test Skill Two"

    def test_search_skills_no_results(self, temp_skills_dir):
        """Test searching skills with no results."""
        discovery = SkillDiscovery(discovery_paths=[temp_skills_dir])

        results = discovery.search_skills("xyz123nonexistent")

        assert len(results) == 0

    def test_add_discovery_path(self, temp_skills_dir):
        """Test adding a discovery path."""
        discovery = SkillDiscovery()

        result = discovery.add_discovery_path(temp_skills_dir)

        assert result is True
        assert temp_skills_dir in discovery.discovery_paths

    def test_add_discovery_path_duplicate(self, temp_skills_dir):
        """Test adding a duplicate discovery path."""
        discovery = SkillDiscovery(discovery_paths=[temp_skills_dir])

        result = discovery.add_discovery_path(temp_skills_dir)

        assert result is False
        assert len(discovery.discovery_paths) == 1

    def test_remove_discovery_path(self, temp_skills_dir):
        """Test removing a discovery path."""
        discovery = SkillDiscovery(discovery_paths=[temp_skills_dir])

        result = discovery.remove_discovery_path(temp_skills_dir)

        assert result is True
        assert temp_skills_dir not in discovery.discovery_paths

    def test_remove_discovery_path_not_found(self, temp_skills_dir):
        """Test removing a path that doesn't exist."""
        discovery = SkillDiscovery()

        result = discovery.remove_discovery_path(temp_skills_dir)

        assert result is False
