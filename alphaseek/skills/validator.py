"""Skill validator for format and security checks."""

import logging
from pathlib import Path
from typing import Any

import jsonschema

from alphaseek.skills.models import Skill

logger = logging.getLogger(__name__)


class SkillValidationError(Exception):
    """Raised when skill validation fails."""

    pass


# JSON Schema for skill metadata
SKILL_METADATA_SCHEMA = {
    "$schema": "http://json-schema.org/draft-07/schema#",
    "type": "object",
    "required": ["name", "version", "description"],
    "properties": {
        "name": {
            "type": "string",
            "minLength": 1,
            "maxLength": 100,
        },
        "version": {
            "type": "string",
            "pattern": r"^\d+\.\d+\.\d+(-[a-zA-Z0-9.]+)?$",  # Semantic versioning
        },
        "description": {
            "type": "string",
            "minLength": 1,
            "maxLength": 500,
        },
        "author": {
            "type": ["string", "null"],
            "maxLength": 100,
        },
        "license": {
            "type": ["string", "null"],
            "maxLength": 50,
        },
        "repository": {
            "type": ["string", "null"],
            "format": "uri",
        },
        "tags": {
            "type": "array",
            "items": {"type": "string"},
            "maxItems": 20,
        },
        "dependencies": {
            "type": "array",
            "items": {"type": "string"},
            "maxItems": 50,
        },
        "compatibility": {
            "type": "object",
            "additionalProperties": {"type": "string"},
        },
    },
}


class SkillValidator:
    """Validates skills for format and security."""

    def __init__(self, max_size_mb: int = 100):
        """Initialize validator.

        Args:
            max_size_mb: Maximum skill size in megabytes
        """
        self.max_size_bytes = max_size_mb * 1024 * 1024

    def validate(self, skill: Skill, strict: bool = True) -> tuple[bool, list[str]]:
        """Validate a skill.

        Args:
            skill: Skill to validate
            strict: If True, treat warnings as errors

        Returns:
            Tuple of (is_valid, list of error/warning messages)
        """
        errors = []
        warnings = []

        # 1. Validate directory structure
        try:
            self._validate_directory_structure(skill.path)
        except SkillValidationError as e:
            errors.append(str(e))

        # 2. Validate SKILL.md exists
        skill_file = skill.path / "SKILL.md"
        if not skill_file.exists():
            errors.append("SKILL.md not found")
            return False, errors

        # 3. Validate metadata against schema
        try:
            self._validate_metadata_schema(skill.metadata)
        except SkillValidationError as e:
            errors.append(str(e))

        # 4. Validate file sizes
        try:
            self._validate_file_sizes(skill.path)
        except SkillValidationError as e:
            errors.append(str(e))

        # 5. Security checks
        try:
            security_warnings = self._security_checks(skill.path)
            warnings.extend(security_warnings)
        except SkillValidationError as e:
            errors.append(str(e))

        # 6. Validate content
        try:
            content_warnings = self._validate_content(skill_file)
            warnings.extend(content_warnings)
        except SkillValidationError as e:
            errors.append(str(e))

        # Combine errors and warnings
        all_messages = errors + warnings
        is_valid = len(errors) == 0 and (not strict or len(warnings) == 0)

        return is_valid, all_messages

    def _validate_directory_structure(self, skill_dir: Path) -> None:
        """Validate skill directory structure.

        Args:
            skill_dir: Skill directory path

        Raises:
            SkillValidationError: If structure is invalid
        """
        if not skill_dir.exists():
            raise SkillValidationError(f"Skill directory not found: {skill_dir}")

        if not skill_dir.is_dir():
            raise SkillValidationError(f"Not a directory: {skill_dir}")

        # Check for required SKILL.md
        skill_file = skill_dir / "SKILL.md"
        if not skill_file.exists():
            raise SkillValidationError("SKILL.md not found")

        # Validate allowed subdirectories
        allowed_subdirs = {"examples", "templates", "resources", ".git"}
        for item in skill_dir.iterdir():
            if item.is_dir() and item.name not in allowed_subdirs:
                logger.warning(f"Unexpected subdirectory: {item.name}")

    def _validate_metadata_schema(self, metadata: Any) -> None:
        """Validate metadata against JSON schema.

        Args:
            metadata: Skill metadata object

        Raises:
            SkillValidationError: If metadata is invalid
        """
        try:
            # Convert to dict for schema validation
            metadata_dict = metadata.to_dict() if hasattr(metadata, "to_dict") else metadata
            jsonschema.validate(instance=metadata_dict, schema=SKILL_METADATA_SCHEMA)
        except jsonschema.ValidationError as e:
            raise SkillValidationError(f"Metadata validation failed: {e.message}") from e

    def _validate_file_sizes(self, skill_dir: Path) -> None:
        """Validate total skill size.

        Args:
            skill_dir: Skill directory path

        Raises:
            SkillValidationError: If size exceeds limit
        """
        total_size = 0
        for file_path in skill_dir.rglob("*"):
            if file_path.is_file():
                total_size += file_path.stat().st_size

        if total_size > self.max_size_bytes:
            size_mb = total_size / (1024 * 1024)
            max_mb = self.max_size_bytes / (1024 * 1024)
            raise SkillValidationError(
                f"Skill size ({size_mb:.1f}MB) exceeds maximum ({max_mb:.0f}MB)"
            )

    def _security_checks(self, skill_dir: Path) -> list[str]:
        """Perform security checks on skill.

        Args:
            skill_dir: Skill directory path

        Returns:
            List of security warnings
        """
        warnings = []

        # Check for suspicious file types
        suspicious_extensions = {
            ".exe",
            ".dll",
            ".so",
            ".dylib",
            ".sh",
            ".bat",
            ".cmd",
            ".ps1",
            ".app",
            ".jar",
            ".class",
            ".bin",
        }

        for file_path in skill_dir.rglob("*"):
            if file_path.is_file():
                ext = file_path.suffix.lower()

                # Check for executable files
                if ext in suspicious_extensions:
                    warnings.append(f"Suspicious file type: {file_path.name}")

                # Check for hidden files (except .git)
                if file_path.name.startswith(".") and not file_path.name.startswith(".git"):
                    warnings.append(f"Hidden file found: {file_path.name}")

                # Check file permissions (Unix-like systems)
                try:
                    if file_path.stat().st_mode & 0o111:  # Executable bit
                        warnings.append(f"Executable file found: {file_path.name}")
                except Exception:
                    pass

        return warnings

    def _validate_content(self, skill_file: Path) -> list[str]:
        """Validate SKILL.md content.

        Args:
            skill_file: Path to SKILL.md

        Returns:
            List of content warnings
        """
        warnings = []

        try:
            content = skill_file.read_text(encoding="utf-8")

            # Check for reasonable content length
            if len(content) < 100:
                warnings.append("SKILL.md content is very short (< 100 characters)")

            # Check for common sections
            required_sections = ["#", "##"]  # At least some markdown headers
            has_headers = any(section in content for section in required_sections)
            if not has_headers:
                warnings.append("SKILL.md has no markdown headers")

            # Check for frontmatter
            if not content.startswith("---"):
                warnings.append("SKILL.md may be missing frontmatter")

        except Exception as e:
            warnings.append(f"Could not read SKILL.md content: {e}")

        return warnings

    @staticmethod
    def validate_skill_id(skill_id: str) -> bool:
        """Validate skill ID format.

        Args:
            skill_id: Skill ID to validate

        Returns:
            True if valid, False otherwise
        """
        # Valid format: category/name or just name
        # Both parts must be lowercase with hyphens
        if "/" in skill_id:
            parts = skill_id.split("/")
            if len(parts) != 2:
                return False
            category, name = parts
            return (
                category.replace("-", "").isalnum()
                and name.replace("-", "").isalnum()
                and category.islower()
                and name.islower()
            )
        else:
            return skill_id.replace("-", "").isalnum() and skill_id.islower()

    @staticmethod
    def sanitize_path(path: str) -> Path:
        """Sanitize and validate a file path.

        Args:
            path: Path string to sanitize

        Returns:
            Sanitized Path object

        Raises:
            SkillValidationError: If path is invalid or unsafe
        """
        try:
            p = Path(path).resolve()

            # Check for path traversal attempts
            if ".." in path:
                raise SkillValidationError("Path traversal not allowed")

            return p

        except Exception as e:
            raise SkillValidationError(f"Invalid path: {e}") from e
