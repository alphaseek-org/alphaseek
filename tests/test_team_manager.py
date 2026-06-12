"""Tests for Agent Team manager."""

from pathlib import Path

import pytest

from alphaseek.team.manager import TeamManager, TeamManagerError


class TestTeamManager:
    """Tests for TeamManager class."""

    @pytest.fixture
    def fixtures_path(self) -> Path:
        """Get the path to test fixtures."""
        return Path(__file__).parent / "fixtures" / "team"

    @pytest.fixture
    def manager(self, fixtures_path: Path) -> TeamManager:
        """Create a TeamManager instance with fixtures."""
        return TeamManager(discovery_paths=[fixtures_path])

    async def test_discover_roles(self, manager: TeamManager):
        """Test discovering roles.

        Note: The default team path is automatically included, so roles
        from both fixtures and default team are discovered.
        """
        roles = manager.discover_roles()

        # Roles from fixtures (some may override default)
        assert "programme-manager" in roles or "tpm" in roles
        assert "developer" in roles or "dev" in roles
        assert "architect" in roles or "arch" in roles
        assert "qa" in roles

        # Should have discovered roles from both fixtures and default
        assert len(roles) >= 4

    async def test_discover_members(self, manager: TeamManager):
        """Test discovering members."""
        members = manager.discover_members()

        # Fixture members plus default team member (jason)
        assert len(members) >= 5
        assert "klaus" in members
        assert "alice" in members
        assert "bob" in members
        assert "charlie" in members
        assert "diana" in members

    async def test_list_roles(self, manager: TeamManager):
        """Test listing roles as lightweight dicts.

        Note: The default team path is automatically included, so roles
        from both fixtures and default team are discovered.
        """
        roles = manager.list_roles()

        # Should have roles from both fixtures and default
        assert len(roles) >= 4
        role_names = [r["name"] for r in roles]

        # Check for at least some expected roles (may be overridden)
        has_pm_role = "programme-manager" in role_names or "tpm" in role_names
        has_dev_role = "developer" in role_names or "dev" in role_names
        has_arch_role = "architect" in role_names or "arch" in role_names
        assert has_pm_role
        assert has_dev_role
        assert has_arch_role
        assert "qa" in role_names

    async def test_list_members(self, manager: TeamManager):
        """Test listing members as lightweight dicts."""
        members = manager.list_members()

        # Fixture members plus default team member (jason)
        assert len(members) >= 5
        member_names = [m["name"] for m in members]
        assert "klaus" in member_names
        assert "alice" in member_names
        assert "bob" in member_names
        assert "charlie" in member_names
        assert "diana" in member_names

    async def test_get_role(self, manager: TeamManager):
        """Test getting a specific role."""
        role = manager.get_role("programme-manager")

        assert role is not None
        assert role.id == "programme-manager"
        assert role.metadata.name == "programme-manager"

    async def test_get_role_not_found(self, manager: TeamManager):
        """Test getting a nonexistent role."""
        role = manager.get_role("nonexistent")

        assert role is None

    async def test_get_member(self, manager: TeamManager):
        """Test getting a specific member."""
        member = manager.get_member("klaus")

        assert member is not None
        assert member.id == "klaus"
        assert member.metadata.name == "klaus"

    async def test_get_member_not_found(self, manager: TeamManager):
        """Test getting a nonexistent member."""
        member = manager.get_member("nonexistent")

        assert member is None

    async def test_intro_member(self, manager: TeamManager):
        """Test loading member introduction."""
        intro = manager.intro_member("klaus")

        assert "xflops-bot-klaus" in intro
        assert "programme-manager" in intro.lower()

    async def test_intro_member_not_found(self, manager: TeamManager):
        """Test loading introduction for nonexistent member."""
        with pytest.raises(TeamManagerError) as exc_info:
            manager.intro_member("nonexistent")

        assert "not found" in str(exc_info.value)

    async def test_get_team_context(self, manager: TeamManager):
        """Test generating team context for system prompt."""
        context = manager.get_team_context()

        assert "Agent Team" in context
        assert "Available Roles" in context
        assert "Team Members" in context
        assert "programme-manager" in context
        assert "klaus" in context
        assert "member-profile capability" in context
        assert "team-delegation capability" in context
        assert "intro_member" not in context
        assert "assign_tasks" not in context

    async def test_get_team_context_empty(self, tmp_path: Path):
        """Test team context with empty user-provided path.

        Note: Even with empty user path, the default team is included,
        so context will contain default team members and roles.
        """
        from alphaseek.team.manager import get_default_team_path

        manager = TeamManager(discovery_paths=[tmp_path])

        # If default team path exists, context should not be empty
        default_path = get_default_team_path()
        context = manager.get_team_context()

        if default_path and default_path.exists():
            # Default team is included, so context should have content
            assert "Agent Team" in context
        else:
            # No default team, so context should be empty
            assert context == ""

    async def test_refresh_discovery(self, manager: TeamManager):
        """Test refreshing discovery cache."""
        # First discovery
        roles1 = manager.discover_roles()

        # Force refresh
        manager.refresh_discovery()

        # Should still work
        roles2 = manager.discover_roles()

        assert len(roles1) == len(roles2)

    async def test_default_team_path_included(self, fixtures_path: Path):
        """Test that default team path is automatically included."""
        from alphaseek.team.manager import get_default_team_path

        manager = TeamManager(discovery_paths=[fixtures_path])

        default_path = get_default_team_path()
        if default_path:
            # The default team path should be prepended (first in the list)
            assert default_path in manager._discovery_paths
            assert manager._discovery_paths[0] == default_path

    async def test_assign_tasks_allows_missing_messages_ref(
        self, manager: TeamManager, monkeypatch
    ):
        """Test that assign_tasks can run locally without a Flame messages_ref."""
        from types import SimpleNamespace

        import alphaseek.agent as agent_mod

        manager._config = SimpleNamespace()
        captured: list[dict[str, object]] = []

        class FakeExecutor:
            def __init__(self, config, session_id=None, messages_ref=None):
                self._record = {
                    "session_id": session_id,
                    "messages_ref": messages_ref,
                    "closed": False,
                }
                captured.append(self._record)

            async def send_message(self, content, member=None):
                self._record["member"] = member
                self._record["message_content"] = content
                yield (0, f"done:{member}", False)
                yield (0, "", True)

            def close(self):
                self._record["closed"] = True

        monkeypatch.setattr(agent_mod, "AgentExecutor", FakeExecutor)

        results = await manager.assign_tasks(
            ssn="test-session",
            assignments=[{"name": "alice", "task": "Test task"}],
            messages_ref=None,
        )

        assert results[0]["ok"] is True
        assert captured[0]["session_id"] == "test-session"
        assert captured[0]["messages_ref"] is None
        assert captured[0]["member"] == "alice"
        assert captured[0]["message_content"] == "Test task"
        assert captured[0]["closed"] is True

    async def test_assign_tasks_validates_empty_assignments(self, manager: TeamManager):
        """Test that assign_tasks rejects empty assignments."""
        from unittest.mock import MagicMock

        mock_ref = MagicMock()
        mock_ref.key = "test-key"

        with pytest.raises(TeamManagerError) as exc_info:
            await manager.assign_tasks(
                ssn="test-session",
                assignments=[],
                messages_ref=mock_ref,
            )

        assert "No assignments provided" in str(exc_info.value)

    async def test_assign_tasks_validates_member_exists(self, manager: TeamManager):
        """Test that assign_tasks validates all members exist upfront."""
        from unittest.mock import MagicMock

        mock_ref = MagicMock()
        mock_ref.key = "test-key"

        with pytest.raises(TeamManagerError) as exc_info:
            await manager.assign_tasks(
                ssn="test-session",
                assignments=[
                    {"name": "alice", "task": "Valid member"},
                    {"name": "nonexistent_member", "task": "Invalid member"},
                ],
                messages_ref=mock_ref,
            )

        assert "nonexistent_member" in str(exc_info.value)
        assert "not found" in str(exc_info.value)

    async def test_assign_tasks_reuses_parent_session_context(
        self, manager: TeamManager, monkeypatch
    ):
        """Test recursive team tasks keep the parent session and messages ref."""
        from types import SimpleNamespace

        import alphaseek.agent as agent_mod

        manager._config = SimpleNamespace()
        messages_ref = SimpleNamespace(key="messages-key")
        captured: list[dict[str, object]] = []

        class FakeExecutor:
            def __init__(self, config, session_id=None, messages_ref=None):
                self._record = {
                    "config": config,
                    "session_id": session_id,
                    "messages_ref": messages_ref,
                    "closed": False,
                }
                captured.append(self._record)

            async def send_message(self, content, member=None):
                self._record["member"] = member
                self._record["message_content"] = content
                yield (0, f"done:{member}", False)
                yield (0, "", True)

            def close(self):
                self._record["closed"] = True

        monkeypatch.setattr(agent_mod, "AgentExecutor", FakeExecutor)

        results = await manager.assign_tasks(
            ssn="session-abc",
            assignments=[{"name": "alice", "task": "Review this"}],
            messages_ref=messages_ref,
        )

        assert results == [
            {
                "ok": True,
                "name": "alice",
                "result": "done:alice",
                "error": None,
            }
        ]
        assert captured[0]["session_id"] == "session-abc"
        assert captured[0]["messages_ref"] is messages_ref
        assert captured[0]["member"] == "alice"
        assert captured[0]["message_content"] == "Review this"
        assert captured[0]["closed"] is True
