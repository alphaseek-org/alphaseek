"""Tests for bridge manager."""

from unittest.mock import Mock

import pytest

from alphaseek.bridges.manager import BridgeManager
from alphaseek.bridges.models import BridgeStatus


class TestBridgeManager:
    """Test BridgeManager functionality."""

    def test_creation(self, tmp_path):
        """Test creating a BridgeManager."""
        manager = BridgeManager(tmp_path / "bridges")

        assert manager.data_dir.exists()
        assert len(manager.list_bridges()) == 0

    def test_register_bridge(self, tmp_path):
        """Test registering a bridge."""
        manager = BridgeManager(tmp_path / "bridges")

        mock_bridge = Mock()
        mock_bridge.bridge_type = "github"

        manager.register_bridge("test-bridge", mock_bridge)

        assert "test-bridge" in manager.list_bridges()

    def test_register_duplicate_bridge_fails(self, tmp_path):
        """Test that registering a duplicate bridge raises an error."""
        manager = BridgeManager(tmp_path / "bridges")

        mock_bridge = Mock()
        manager.register_bridge("test-bridge", mock_bridge)

        with pytest.raises(ValueError, match="already registered"):
            manager.register_bridge("test-bridge", mock_bridge)

    def test_unregister_bridge(self, tmp_path):
        """Test unregistering a bridge."""
        manager = BridgeManager(tmp_path / "bridges")

        mock_bridge = Mock()
        mock_bridge.status = BridgeStatus.STOPPED
        manager.register_bridge("test-bridge", mock_bridge)

        manager.unregister_bridge("test-bridge")

        assert "test-bridge" not in manager.list_bridges()

    def test_unregister_nonexistent_bridge_fails(self, tmp_path):
        """Test that unregistering a nonexistent bridge raises an error."""
        manager = BridgeManager(tmp_path / "bridges")

        with pytest.raises(KeyError, match="not found"):
            manager.unregister_bridge("nonexistent")

    def test_get_bridge(self, tmp_path):
        """Test getting a bridge by name."""
        manager = BridgeManager(tmp_path / "bridges")

        mock_bridge = Mock()
        manager.register_bridge("test-bridge", mock_bridge)

        result = manager.get_bridge("test-bridge")

        assert result == mock_bridge

    def test_start_bridge(self, tmp_path):
        """Test starting a specific bridge."""
        manager = BridgeManager(tmp_path / "bridges")

        mock_bridge = Mock()
        manager.register_bridge("test-bridge", mock_bridge)

        manager.start_bridge("test-bridge")

        mock_bridge.start.assert_called_once()

    def test_stop_bridge(self, tmp_path):
        """Test stopping a specific bridge."""
        manager = BridgeManager(tmp_path / "bridges")

        mock_bridge = Mock()
        manager.register_bridge("test-bridge", mock_bridge)

        manager.stop_bridge("test-bridge")

        mock_bridge.stop.assert_called_once()

    def test_pause_bridge(self, tmp_path):
        """Test pausing a bridge."""
        manager = BridgeManager(tmp_path / "bridges")

        mock_bridge = Mock()
        manager.register_bridge("test-bridge", mock_bridge)

        manager.pause_bridge("test-bridge")

        mock_bridge.pause.assert_called_once()

    def test_resume_bridge(self, tmp_path):
        """Test resuming a bridge."""
        manager = BridgeManager(tmp_path / "bridges")

        mock_bridge = Mock()
        manager.register_bridge("test-bridge", mock_bridge)

        manager.resume_bridge("test-bridge")

        mock_bridge.resume.assert_called_once()

    def test_start_all(self, tmp_path):
        """Test starting all bridges."""
        manager = BridgeManager(tmp_path / "bridges")

        bridge1 = Mock()
        bridge2 = Mock()

        manager.register_bridge("bridge1", bridge1)
        manager.register_bridge("bridge2", bridge2)

        manager.start_all()

        bridge1.start.assert_called_once()
        bridge2.start.assert_called_once()

    def test_stop_all(self, tmp_path):
        """Test stopping all bridges."""
        manager = BridgeManager(tmp_path / "bridges")

        bridge1 = Mock()
        bridge1.status = BridgeStatus.RUNNING

        bridge2 = Mock()
        bridge2.status = BridgeStatus.PAUSED

        bridge3 = Mock()
        bridge3.status = BridgeStatus.STOPPED

        manager.register_bridge("bridge1", bridge1)
        manager.register_bridge("bridge2", bridge2)
        manager.register_bridge("bridge3", bridge3)

        manager.stop_all()

        # Should stop running and paused bridges
        bridge1.stop.assert_called_once()
        bridge2.stop.assert_called_once()

        # Should not try to stop already stopped bridge
        bridge3.stop.assert_not_called()

    def test_get_status(self, tmp_path):
        """Test getting bridge status."""
        manager = BridgeManager(tmp_path / "bridges")

        mock_bridge = Mock()
        mock_bridge.get_status.return_value = BridgeStatus.RUNNING

        manager.register_bridge("test-bridge", mock_bridge)

        status = manager.get_status("test-bridge")

        assert status == BridgeStatus.RUNNING

    def test_get_statistics(self, tmp_path):
        """Test getting bridge statistics."""
        manager = BridgeManager(tmp_path / "bridges")

        mock_bridge = Mock()
        mock_stats = Mock()
        mock_bridge.get_statistics.return_value = mock_stats

        manager.register_bridge("test-bridge", mock_bridge)

        stats = manager.get_statistics("test-bridge")

        assert "test-bridge" in stats
        assert stats["test-bridge"] == mock_stats

    def test_get_all_statistics(self, tmp_path):
        """Test getting statistics for all bridges."""
        manager = BridgeManager(tmp_path / "bridges")

        bridge1 = Mock()
        stats1 = Mock()
        bridge1.get_statistics.return_value = stats1

        bridge2 = Mock()
        stats2 = Mock()
        bridge2.get_statistics.return_value = stats2

        manager.register_bridge("bridge1", bridge1)
        manager.register_bridge("bridge2", bridge2)

        stats = manager.get_statistics()

        assert len(stats) == 2
        assert stats["bridge1"] == stats1
        assert stats["bridge2"] == stats2


@pytest.fixture
def tmp_path(tmp_path_factory):
    """Create a temporary directory for tests."""
    return tmp_path_factory.mktemp("bridge_manager_test")
