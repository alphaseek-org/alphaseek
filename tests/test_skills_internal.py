"""Tests for internal skills functions."""

from pathlib import Path

import pytest

from alphaseek.skills.internal import (
    _list_skill_directories,
    _read_skill_file,
    _validate_skill_path,
)


class TestReadSkillFile:
    """Test cases for _read_skill_file function."""

    def test_read_existing_file(self, tmp_path):
        """Test reading an existing skill file."""
        skill_file = tmp_path / "SKILL.md"
        skill_file.write_text("# Test Skill\nContent here.")

        content = _read_skill_file(skill_file)

        assert content == "# Test Skill\nContent here."

    def test_read_nonexistent_file(self, tmp_path):
        """Test reading a non-existent file raises FileNotFoundError."""
        skill_file = tmp_path / "NONEXISTENT.md"

        with pytest.raises(FileNotFoundError):
            _read_skill_file(skill_file)


class TestListSkillDirectories:
    """Test cases for _list_skill_directories function."""

    def test_list_skills_in_directory(self, tmp_path):
        """Test listing skill directories."""
        # Create two skill directories
        skill1 = tmp_path / "skill1"
        skill1.mkdir()
        (skill1 / "SKILL.md").write_text("# Skill 1")

        skill2 = tmp_path / "skill2"
        skill2.mkdir()
        (skill2 / "SKILL.md").write_text("# Skill 2")

        result = _list_skill_directories(tmp_path)

        assert len(result) == 2

    def test_list_nested_skills(self, tmp_path):
        """Test listing nested skill directories."""
        # Create nested skill
        nested = tmp_path / "category" / "skill"
        nested.mkdir(parents=True)
        (nested / "SKILL.md").write_text("# Nested Skill")

        result = _list_skill_directories(tmp_path)

        assert len(result) == 1

    def test_list_empty_directory(self, tmp_path):
        """Test listing skills in empty directory."""
        result = _list_skill_directories(tmp_path)

        assert len(result) == 0

    def test_list_nonexistent_directory(self):
        """Test listing skills in non-existent directory."""
        result = _list_skill_directories(Path("/nonexistent/path"))

        assert len(result) == 0


class TestValidateSkillPath:
    """Test cases for _validate_skill_path function."""

    def test_valid_path_within_skill_dir(self, tmp_path):
        """Test validating a path within skill directory."""
        skill_dir = tmp_path / "skill"
        skill_dir.mkdir()
        file_path = skill_dir / "data" / "file.txt"

        result = _validate_skill_path(file_path, skill_dir)

        assert result is True

    def test_valid_path_skill_root(self, tmp_path):
        """Test validating the skill root itself."""
        skill_dir = tmp_path / "skill"
        skill_dir.mkdir()

        result = _validate_skill_path(skill_dir, skill_dir)

        assert result is True

    def test_invalid_path_outside_skill_dir(self, tmp_path):
        """Test validating a path outside skill directory."""
        skill_dir = tmp_path / "skill"
        skill_dir.mkdir()
        outside_path = tmp_path / "other" / "file.txt"

        result = _validate_skill_path(outside_path, skill_dir)

        assert result is False

    def test_invalid_path_traversal_attack(self, tmp_path):
        """Test validating a path with traversal attack."""
        skill_dir = tmp_path / "skill"
        skill_dir.mkdir()
        traversal_path = skill_dir / ".." / "other" / "file.txt"

        result = _validate_skill_path(traversal_path, skill_dir)

        assert result is False

    def test_invalid_path_absolute_outside(self, tmp_path):
        """Test validating an absolute path outside skill directory."""
        skill_dir = tmp_path / "skill"
        skill_dir.mkdir()
        absolute_path = Path("/etc/passwd")

        result = _validate_skill_path(absolute_path, skill_dir)

        assert result is False
