"""Skills system for Alphaseek - Simplified discovery-based skills."""

from alphaseek.skills.discovery import SkillDiscovery
from alphaseek.skills.loader import SkillLoader, SkillLoadError
from alphaseek.skills.manager import SkillManager, SkillManagerError, get_default_skills_path
from alphaseek.skills.models import Skill, SkillMetadata
from alphaseek.skills.validator import SkillValidationError, SkillValidator

# Internal functions are not exported (internal use only)
# from alphaseek.skills.internal import _read_skill_file, _list_skill_directories

__all__ = [
    # Core
    "SkillManager",
    "SkillManagerError",
    "get_default_skills_path",
    # Models
    "Skill",
    "SkillMetadata",
    # Discovery & Loading
    "SkillDiscovery",
    "SkillLoader",
    "SkillLoadError",
    # Validation
    "SkillValidator",
    "SkillValidationError",
]
