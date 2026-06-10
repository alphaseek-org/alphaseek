"""Tests for session recovery strategies."""

from datetime import datetime
from unittest.mock import Mock

import pytest

from alphaseek.bridges.github.models import IssueMessage
from alphaseek.bridges.github.recovery import (
    ContextRecoveryStrategy,
    SearchSessionRecoveryStrategy,
    SessionRecoveryChain,
    StateSessionRecoveryStrategy,
)
from alphaseek.bridges.github.state import BridgeState


class TestStateSessionRecoveryStrategy:
    """Test StateSessionRecoveryStrategy."""

    def test_recover_with_valid_session(self):
        """Test recovery when session exists in state and on disk."""
        strategy = StateSessionRecoveryStrategy()

        # Mock issue
        issue = Mock()
        issue.number = 123
        issue.title = "Test Issue"

        # Create state with session_id
        state = BridgeState(bridge_name="test", bridge_type="github")
        state.issues[123] = Mock(session_id="test-session-id")

        # Mock session manager
        session_manager = Mock()
        mock_session = Mock(id="test-session-id")
        session_manager.load_session.return_value = mock_session

        # Test recovery
        result = strategy.recover(issue, state, session_manager)

        assert result == mock_session
        session_manager.load_session.assert_called_once_with("test-session-id")

    def test_recover_missing_state(self):
        """Test recovery when issue not in state."""
        strategy = StateSessionRecoveryStrategy()

        issue = Mock()
        issue.number = 999

        state = BridgeState(bridge_name="test", bridge_type="github")
        session_manager = Mock()

        result = strategy.recover(issue, state, session_manager)

        assert result is None

    def test_recover_missing_session_file(self):
        """Test recovery when session file deleted."""
        strategy = StateSessionRecoveryStrategy()

        issue = Mock()
        issue.number = 123

        state = BridgeState(bridge_name="test", bridge_type="github")
        state.issues[123] = Mock(session_id="deleted-session")

        session_manager = Mock()
        session_manager.load_session.side_effect = Exception("Session not found")

        result = strategy.recover(issue, state, session_manager)

        assert result is None


class TestSearchSessionRecoveryStrategy:
    """Test SearchSessionRecoveryStrategy."""

    def test_recover_by_title_search(self):
        """Test recovery by searching session titles."""
        strategy = SearchSessionRecoveryStrategy()

        issue = Mock()
        issue.number = 123

        state = BridgeState(bridge_name="test", bridge_type="github")

        # Mock session manager with matching session
        session_manager = Mock()
        mock_meta = Mock()
        mock_meta.id = "found-session"
        mock_meta.title = "GitHub Issue #123: Test Issue"
        session_manager.list_sessions.return_value = [mock_meta]

        mock_session = Mock(id="found-session")
        session_manager.load_session.return_value = mock_session

        result = strategy.recover(issue, state, session_manager)

        assert result == mock_session

    def test_recover_no_matching_title(self):
        """Test recovery when no session matches title."""
        strategy = SearchSessionRecoveryStrategy()

        issue = Mock()
        issue.number = 999

        state = BridgeState(bridge_name="test", bridge_type="github")

        session_manager = Mock()
        mock_meta = Mock()
        mock_meta.title = "GitHub Issue #123: Different Issue"
        session_manager.list_sessions.return_value = [mock_meta]

        result = strategy.recover(issue, state, session_manager)

        assert result is None


class TestContextRecoveryStrategy:
    """Test ContextRecoveryStrategy."""

    def test_always_creates_session(self):
        """Test that context recovery always creates a session."""
        strategy = ContextRecoveryStrategy(github_username="test-bot")

        issue = Mock()
        issue.number = 456
        issue.title = "Test Issue"
        issue.body = "Issue description"
        issue.user = Mock(login="user1")

        state = BridgeState(bridge_name="test", bridge_type="github")

        session_manager = Mock()
        mock_session = Mock(id="new-session")
        session_manager.create_session.return_value = mock_session

        messages = [
            IssueMessage(author="user1", content="Issue description", created_at=datetime.utcnow())
        ]

        result = strategy.recover(issue, state, session_manager, all_messages=messages)

        assert result == mock_session
        session_manager.create_session.assert_called_once()
        mock_session.add_message.assert_called()

    def test_build_history(self):
        """Test conversation history building."""
        strategy = ContextRecoveryStrategy(github_username="bot")

        issue = Mock()
        issue.number = 123
        issue.title = "Test"

        messages = [
            IssueMessage(author="user1", content="First message", created_at=datetime.utcnow()),
            IssueMessage(author="bot", content="Bot response", created_at=datetime.utcnow()),
            IssueMessage(author="user2", content="Second message", created_at=datetime.utcnow()),
        ]

        history = strategy._build_history(issue, messages)

        assert "Issue #123" in history
        assert "[USER]" in history
        assert "[BOT]" in history
        assert "First message" in history
        assert "Bot response" in history


class TestSessionRecoveryChain:
    """Test SessionRecoveryChain."""

    def test_chain_tries_strategies_in_order(self):
        """Test that chain tries strategies in order until one succeeds."""
        # Create mock strategies
        strategy1 = Mock()
        strategy1.recover.return_value = None

        strategy2 = Mock()
        mock_session = Mock()
        strategy2.recover.return_value = mock_session

        strategy3 = Mock()

        chain = SessionRecoveryChain([strategy1, strategy2, strategy3])

        issue = Mock()
        state = Mock()
        session_manager = Mock()

        result = chain.recover_session(issue, state, session_manager)

        # Should call first two strategies
        assert strategy1.recover.called
        assert strategy2.recover.called
        # Should not call third strategy (second one succeeded)
        assert not strategy3.recover.called

        assert result == mock_session

    def test_chain_raises_if_all_fail(self):
        """Test that chain raises if all strategies return None."""
        strategy1 = Mock()
        strategy1.recover.return_value = None

        strategy2 = Mock()
        strategy2.recover.return_value = None

        chain = SessionRecoveryChain([strategy1, strategy2])

        issue = Mock()
        state = Mock()
        session_manager = Mock()

        with pytest.raises(RuntimeError, match="No recovery strategy succeeded"):
            chain.recover_session(issue, state, session_manager)
