"""Tests for bridge state management."""

import pytest

from alphaseek.bridges.github.models import GitHubBridgeStats, IssueState
from alphaseek.bridges.github.state import BridgeState, StateStore


class TestBridgeState:
    """Test BridgeState model."""

    def test_creation(self):
        """Test creating a BridgeState."""
        state = BridgeState(bridge_name="test-bridge", bridge_type="github")

        assert state.bridge_name == "test-bridge"
        assert state.bridge_type == "github"
        assert len(state.issues) == 0
        assert isinstance(state.statistics, GitHubBridgeStats)

    def test_to_dict(self):
        """Test converting BridgeState to dictionary."""
        state = BridgeState(bridge_name="test", bridge_type="github")
        state.issues[123] = IssueState(issue_id=1, issue_number=123)

        data = state.to_dict()

        assert data["bridge_name"] == "test"
        assert data["bridge_type"] == "github"
        assert "123" in data["issues"]

    def test_from_dict(self):
        """Test creating BridgeState from dictionary."""
        data = {
            "bridge_name": "test",
            "bridge_type": "github",
            "last_check": "2026-02-04T10:00:00",
            "issues": {
                "123": {
                    "issue_id": 1,
                    "issue_number": 123,
                    "session_id": "test",
                    "first_seen": "2026-02-04T09:00:00",
                    "last_updated": "2026-02-04T10:00:00",
                    "last_comment_time": None,
                    "last_comment_author": None,
                    "status": "monitoring",
                    "stale_notification_sent": False,
                    "pr_id": None,
                    "pr_number": None,
                    "report_url": None,
                }
            },
            "statistics": {
                "total_issues_processed": 5,
                "active_issues": 2,
                "prs_created": 0,
                "responses_posted": 10,
                "errors": 0,
                "last_check": None,
                "uptime_seconds": 0.0,
            },
        }

        state = BridgeState.from_dict(data)

        assert state.bridge_name == "test"
        assert 123 in state.issues
        assert state.statistics.total_issues_processed == 5


class TestStateStore:
    """Test StateStore functionality."""

    def test_creation(self, tmp_path):
        """Test creating a StateStore."""
        store = StateStore(tmp_path / "bridges")

        assert store.state_dir.exists()

    def test_save_and_load_state(self, tmp_path):
        """Test saving and loading state."""
        store = StateStore(tmp_path / "bridges")

        # Create state
        state = BridgeState(bridge_name="test-bridge", bridge_type="github")
        state.issues[123] = IssueState(issue_id=1, issue_number=123, session_id="test-session")
        state.statistics.total_issues_processed = 5

        # Save state
        store.save_state(state)

        # Load state
        loaded_state = store.load_state("test-bridge", "github")

        assert loaded_state.bridge_name == "test-bridge"
        assert 123 in loaded_state.issues
        assert loaded_state.issues[123].session_id == "test-session"
        assert loaded_state.statistics.total_issues_processed == 5

    def test_load_nonexistent_state(self, tmp_path):
        """Test loading state when file doesn't exist."""
        store = StateStore(tmp_path / "bridges")

        state = store.load_state("nonexistent", "github")

        assert state.bridge_name == "nonexistent"
        assert state.bridge_type == "github"
        assert len(state.issues) == 0

    def test_delete_state(self, tmp_path):
        """Test deleting state."""
        store = StateStore(tmp_path / "bridges")

        # Create and save state
        state = BridgeState(bridge_name="test", bridge_type="github")
        store.save_state(state)

        # Verify it exists
        state_file = store.get_state_file("test")
        assert state_file.exists()

        # Delete it
        store.delete_state("test")

        # Verify it's gone
        assert not state_file.exists()

    def test_list_bridges(self, tmp_path):
        """Test listing bridges with saved state."""
        store = StateStore(tmp_path / "bridges")

        # Create multiple bridge states
        for name in ["bridge1", "bridge2", "bridge3"]:
            state = BridgeState(bridge_name=name, bridge_type="github")
            store.save_state(state)

        bridges = store.list_bridges()

        assert len(bridges) == 3
        assert "bridge1" in bridges
        assert "bridge2" in bridges
        assert "bridge3" in bridges

    def test_atomic_write(self, tmp_path):
        """Test that state saving uses atomic write."""
        store = StateStore(tmp_path / "bridges")

        state = BridgeState(bridge_name="test", bridge_type="github")
        store.save_state(state)

        state_file = store.get_state_file("test")
        temp_file = state_file.with_suffix(".tmp")

        # Temp file should not exist after save
        assert state_file.exists()
        assert not temp_file.exists()


@pytest.fixture
def tmp_path(tmp_path_factory):
    """Create a temporary directory for tests."""
    return tmp_path_factory.mktemp("bridge_state_test")
