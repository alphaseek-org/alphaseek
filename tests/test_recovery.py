"""Tests for session recovery strategies."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from typing import Any
from unittest.mock import MagicMock, patch

import pytest

from alphaseek.bridges.recovery import (
    BaseMessagesRefRecoveryStrategy,
    BaseSearchRecoveryStrategy,
    BaseSessionRecoveryStrategy,
    BaseStateRecoveryStrategy,
    SessionRecoveryChain,
)
from alphaseek.models import Message, ProviderConfig, Session


@dataclass
class MockIssue:
    number: int
    title: str


@dataclass
class MockIssueState:
    session_id: str | None = None
    messages_ref: Any = None
    team_assignment: Any = None


@dataclass
class MockState:
    issues: dict[int, MockIssueState] = field(default_factory=dict)


class ConcreteStateRecoveryStrategy(BaseStateRecoveryStrategy[MockIssue, MockState]):
    def get_issue_number(self, issue: MockIssue) -> int:
        return issue.number


class ConcreteMessagesRefRecoveryStrategy(BaseMessagesRefRecoveryStrategy[MockIssue, MockState]):
    def get_issue_number(self, issue: MockIssue) -> int:
        return issue.number

    def get_issue_title(self, issue: MockIssue) -> str:
        return issue.title


class ConcreteSearchRecoveryStrategy(BaseSearchRecoveryStrategy[MockIssue, MockState]):
    def get_issue_number(self, issue: MockIssue) -> int:
        return issue.number


class TestBaseStateRecoveryStrategy:
    def test_returns_none_when_issue_not_in_state(self):
        strategy = ConcreteStateRecoveryStrategy()
        issue = MockIssue(number=123, title="Test Issue")
        state = MockState(issues={})
        session_manager = MagicMock()

        result = strategy.recover(issue, state, session_manager)

        assert result is None

    def test_returns_none_when_no_session_id(self):
        strategy = ConcreteStateRecoveryStrategy()
        issue = MockIssue(number=123, title="Test Issue")
        state = MockState(issues={123: MockIssueState(session_id=None)})
        session_manager = MagicMock()

        result = strategy.recover(issue, state, session_manager)

        assert result is None

    def test_returns_none_when_load_session_fails(self):
        strategy = ConcreteStateRecoveryStrategy()
        issue = MockIssue(number=123, title="Test Issue")
        state = MockState(issues={123: MockIssueState(session_id="ses_abc123")})
        session_manager = MagicMock()
        session_manager.load_session.side_effect = Exception("Load failed")

        result = strategy.recover(issue, state, session_manager)

        assert result is None

    def test_returns_none_when_session_not_found(self):
        strategy = ConcreteStateRecoveryStrategy()
        issue = MockIssue(number=123, title="Test Issue")
        state = MockState(issues={123: MockIssueState(session_id="ses_abc123")})
        session_manager = MagicMock()
        session_manager.load_session.return_value = None

        result = strategy.recover(issue, state, session_manager)

        assert result is None

    def test_returns_session_when_found(self):
        strategy = ConcreteStateRecoveryStrategy()
        issue = MockIssue(number=123, title="Test Issue")
        state = MockState(issues={123: MockIssueState(session_id="ses_abc123")})
        mock_session = MagicMock(spec=Session)
        session_manager = MagicMock()
        session_manager.load_session.return_value = mock_session

        result = strategy.recover(issue, state, session_manager)

        assert result is mock_session
        session_manager.load_session.assert_called_once_with("ses_abc123")


class TestBaseSearchRecoveryStrategy:
    def test_returns_none_when_no_sessions_match(self):
        strategy = ConcreteSearchRecoveryStrategy(platform_name="Test")
        issue = MockIssue(number=123, title="Test Issue")
        state = MockState(issues={})
        session_manager = MagicMock()
        session_manager.list_sessions.return_value = []

        result = strategy.recover(issue, state, session_manager)

        assert result is None

    def test_returns_none_when_list_sessions_fails(self):
        strategy = ConcreteSearchRecoveryStrategy(platform_name="Test")
        issue = MockIssue(number=123, title="Test Issue")
        state = MockState(issues={})
        session_manager = MagicMock()
        session_manager.list_sessions.side_effect = Exception("List failed")

        result = strategy.recover(issue, state, session_manager)

        assert result is None

    def test_finds_session_by_title_prefix(self):
        strategy = ConcreteSearchRecoveryStrategy(platform_name="Test")
        issue = MockIssue(number=123, title="Test Issue")
        state = MockState(issues={})
        mock_session = MagicMock(spec=Session)
        mock_session_meta = MagicMock()
        mock_session_meta.id = "ses_found"
        mock_session_meta.title = "Test Issue #123: Test Issue"
        session_manager = MagicMock()
        session_manager.list_sessions.return_value = [mock_session_meta]
        session_manager.load_session.return_value = mock_session

        result = strategy.recover(issue, state, session_manager)

        assert result is mock_session

    def test_continues_searching_when_load_fails(self):
        strategy = ConcreteSearchRecoveryStrategy(platform_name="Test")
        issue = MockIssue(number=123, title="Test Issue")
        state = MockState(issues={})

        mock_session_meta1 = MagicMock()
        mock_session_meta1.id = "ses_fail"
        mock_session_meta1.title = "Test Issue #123: First"

        mock_session_meta2 = MagicMock()
        mock_session_meta2.id = "ses_success"
        mock_session_meta2.title = "Test Issue #123: Second"

        mock_session = MagicMock(spec=Session)
        session_manager = MagicMock()
        session_manager.list_sessions.return_value = [mock_session_meta1, mock_session_meta2]
        session_manager.load_session.side_effect = [Exception("Load failed"), mock_session]

        result = strategy.recover(issue, state, session_manager)

        assert result is mock_session


class TestBaseMessagesRefRecoveryStrategy:
    def test_returns_none_when_issue_not_in_state(self):
        strategy = ConcreteMessagesRefRecoveryStrategy(platform_name="Test")
        issue = MockIssue(number=123, title="Test Issue")
        state = MockState(issues={})
        session_manager = MagicMock()

        result = strategy.recover(issue, state, session_manager)

        assert result is None

    def test_returns_none_when_missing_session_id_or_messages_ref(self):
        strategy = ConcreteMessagesRefRecoveryStrategy(platform_name="Test")
        issue = MockIssue(number=123, title="Test Issue")
        state = MockState(issues={123: MockIssueState(session_id="ses_123", messages_ref=None)})
        session_manager = MagicMock()

        result = strategy.recover(issue, state, session_manager)

        assert result is None

    @patch.dict("sys.modules", {"flamepy.core": MagicMock()})
    def test_returns_none_when_get_object_fails(self):
        import sys

        sys.modules["flamepy.core"].get_object.side_effect = Exception("Flame error")

        strategy = ConcreteMessagesRefRecoveryStrategy(platform_name="Test")
        issue = MockIssue(number=123, title="Test Issue")
        mock_ref = MagicMock()
        state = MockState(
            issues={123: MockIssueState(session_id="ses_123", messages_ref=mock_ref)}
        )
        session_manager = MagicMock()

        result = strategy.recover(issue, state, session_manager)

        assert result is None

    @patch.dict("sys.modules", {"flamepy.core": MagicMock()})
    def test_recovers_session_from_messages_ref(self):
        import sys

        sys.modules["flamepy.core"].get_object.return_value = {
            "messages": [
                {"role": "user", "content": "Hello", "timestamp": "2026-01-01T00:00:00"},
                {"role": "assistant", "content": "Hi there!", "timestamp": "2026-01-01T00:00:01"},
            ]
        }

        strategy = ConcreteMessagesRefRecoveryStrategy(platform_name="Test")
        issue = MockIssue(number=123, title="Test Issue")
        mock_ref = MagicMock()
        mock_ref.to_object_ref.return_value = "obj_ref"
        state = MockState(
            issues={123: MockIssueState(session_id="ses_123", messages_ref=mock_ref)}
        )

        mock_config = MagicMock()
        mock_config.get_provider_config.return_value = ProviderConfig(
            provider="custom",
            api_key="test",
            model="test-model",
        )
        session_manager = MagicMock()
        session_manager.config = mock_config

        result = strategy.recover(issue, state, session_manager)

        assert result is not None
        assert result.id == "ses_123"
        assert len(result.messages) == 2
        session_manager.save_session.assert_called_once()


class TestSessionRecoveryChain:
    def test_tries_strategies_in_order(self):
        strategy1 = MagicMock(spec=BaseSessionRecoveryStrategy)
        strategy1.recover.return_value = None

        strategy2 = MagicMock(spec=BaseSessionRecoveryStrategy)
        mock_session = MagicMock(spec=Session)
        strategy2.recover.return_value = mock_session

        chain = SessionRecoveryChain(strategies=[strategy1, strategy2])
        issue = MockIssue(number=123, title="Test")
        state = MockState()
        session_manager = MagicMock()

        result = chain.recover_session(issue, state, session_manager)

        assert result is mock_session
        strategy1.recover.assert_called_once()
        strategy2.recover.assert_called_once()

    def test_stops_on_first_success(self):
        mock_session = MagicMock(spec=Session)

        strategy1 = MagicMock(spec=BaseSessionRecoveryStrategy)
        strategy1.recover.return_value = mock_session

        strategy2 = MagicMock(spec=BaseSessionRecoveryStrategy)

        chain = SessionRecoveryChain(strategies=[strategy1, strategy2])
        issue = MockIssue(number=123, title="Test")
        state = MockState()
        session_manager = MagicMock()

        result = chain.recover_session(issue, state, session_manager)

        assert result is mock_session
        strategy1.recover.assert_called_once()
        strategy2.recover.assert_not_called()

    def test_raises_when_all_strategies_fail(self):
        strategy1 = MagicMock(spec=BaseSessionRecoveryStrategy)
        strategy1.recover.return_value = None

        strategy2 = MagicMock(spec=BaseSessionRecoveryStrategy)
        strategy2.recover.return_value = None

        chain = SessionRecoveryChain(strategies=[strategy1, strategy2])
        issue = MockIssue(number=123, title="Test")
        state = MockState()
        session_manager = MagicMock()

        with pytest.raises(RuntimeError, match="No recovery strategy succeeded"):
            chain.recover_session(issue, state, session_manager)

    def test_continues_when_strategy_raises(self):
        mock_session = MagicMock(spec=Session)

        strategy1 = MagicMock(spec=BaseSessionRecoveryStrategy)
        strategy1.recover.side_effect = Exception("Strategy1 failed")

        strategy2 = MagicMock(spec=BaseSessionRecoveryStrategy)
        strategy2.recover.return_value = mock_session

        chain = SessionRecoveryChain(strategies=[strategy1, strategy2])
        issue = MockIssue(number=123, title="Test")
        state = MockState()
        session_manager = MagicMock()

        result = chain.recover_session(issue, state, session_manager)

        assert result is mock_session
