"""Team management system for Alphaseek - Team-based agent orchestration."""

from alphaseek.team.discovery import TeamDiscovery, TeamLoadError
from alphaseek.team.manager import (
    TeamManager,
    TeamManagerError,
    clear_default_team_path_cache,
    get_default_team_path,
)
from alphaseek.team.models import (
    IssueTeamAssignment,
    Member,
    MemberMetadata,
    Role,
    RoleMetadata,
    TeamAssignmentConfig,
)

__all__ = [
    # Core
    "TeamManager",
    "TeamManagerError",
    "get_default_team_path",
    "clear_default_team_path_cache",
    # Models
    "Role",
    "RoleMetadata",
    "Member",
    "MemberMetadata",
    "IssueTeamAssignment",
    "TeamAssignmentConfig",
    # Discovery
    "TeamDiscovery",
    "TeamLoadError",
]
