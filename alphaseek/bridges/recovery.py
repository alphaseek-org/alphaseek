"""Base session recovery strategies using Chain of Responsibility pattern."""

from __future__ import annotations

import logging
from abc import ABC, abstractmethod
from datetime import datetime
from typing import TYPE_CHECKING, Any, Protocol

from alphaseek.models import Message, Session

if TYPE_CHECKING:
    from alphaseek.session import SessionManager

logger = logging.getLogger(__name__)


class IssueStateProtocol(Protocol):
    """Protocol for issue state objects."""

    session_id: str | None
    messages_ref: Any
    team_assignment: Any


class StateWithIssuesProtocol(Protocol):
    """Protocol for state objects that have an issues dict."""

    issues: dict[int, IssueStateProtocol]


class BaseSessionRecoveryStrategy[TIssue, TState](ABC):
    """Abstract base class for session recovery strategies."""

    @abstractmethod
    def recover(
        self,
        issue: TIssue,
        state: TState,
        session_manager: SessionManager,
        **kwargs: Any,
    ) -> Session | None:
        """Attempt to recover or create session."""


class BaseStateRecoveryStrategy[TIssue](
    BaseSessionRecoveryStrategy[TIssue, StateWithIssuesProtocol]
):
    """Strategy: Recover session from state if session_id exists."""

    @abstractmethod
    def get_issue_number(self, issue: TIssue) -> int:
        """Extract issue number from issue object."""

    def recover(
        self,
        issue: TIssue,
        state: StateWithIssuesProtocol,
        session_manager: SessionManager,
        **kwargs: Any,
    ) -> Session | None:
        issue_num = self.get_issue_number(issue)

        if issue_num not in state.issues:
            logger.debug(f"Issue #{issue_num} not in state, trying next strategy")
            return None

        issue_state = state.issues[issue_num]
        if not issue_state.session_id:
            logger.debug(f"Issue #{issue_num} has no session_id, trying next strategy")
            return None

        try:
            session = session_manager.load_session(issue_state.session_id)
        except Exception as e:
            logger.debug(f"Failed to load session {issue_state.session_id}: {e}")
            return None

        if session:
            logger.info(f"Recovered session {issue_state.session_id} for issue #{issue_num}")
            return session

        logger.debug(f"Session {issue_state.session_id} not found, trying next strategy")
        return None


class BaseMessagesRefRecoveryStrategy[TIssue](
    BaseSessionRecoveryStrategy[TIssue, StateWithIssuesProtocol]
):
    """Strategy: Recover session using messages_ref from IssueState."""

    def __init__(self, platform_name: str):
        self.platform_name = platform_name

    @abstractmethod
    def get_issue_number(self, issue: TIssue) -> int:
        """Extract issue number from issue object."""

    @abstractmethod
    def get_issue_title(self, issue: TIssue) -> str:
        """Extract issue title from issue object."""

    def recover(
        self,
        issue: TIssue,
        state: StateWithIssuesProtocol,
        session_manager: SessionManager,
        **kwargs: Any,
    ) -> Session | None:
        issue_num = self.get_issue_number(issue)

        if issue_num not in state.issues:
            return None

        issue_state = state.issues[issue_num]
        session_id = issue_state.session_id
        messages_ref = issue_state.messages_ref

        if not session_id or not messages_ref:
            logger.debug(f"Issue #{issue_num} missing session_id or messages_ref")
            return None

        try:
            from flamepy.core import get_object

            obj_ref = messages_ref.to_object_ref()
            messages_data = get_object(obj_ref)
            messages_list = messages_data.get("messages", [])
            logger.info(f"Loaded {len(messages_list)} messages from Flame cache")
        except Exception as e:
            logger.warning(f"Failed to load messages_ref for issue #{issue_num}: {e}")
            return None

        messages = [Message.from_dict(m) for m in messages_list]
        team_assignment = issue_state.team_assignment

        session = Session(
            id=session_id,
            title=f"{self.platform_name} Issue #{issue_num}: {self.get_issue_title(issue)}",
            created_at=datetime.now(),
            updated_at=datetime.now(),
            messages=messages,
            provider_config=session_manager.config.get_provider_config(),
            team_assignment=team_assignment,
        )

        session_manager.save_session(session)
        logger.info(f"Recovered session {session_id} from messages_ref for issue #{issue_num}")
        return session


class BaseSearchRecoveryStrategy[TIssue, TState](BaseSessionRecoveryStrategy[TIssue, TState]):
    """Strategy: Search for session by issue number in title."""

    def __init__(self, platform_name: str):
        self.platform_name = platform_name

    @abstractmethod
    def get_issue_number(self, issue: TIssue) -> int:
        """Extract issue number from issue object."""

    def recover(
        self,
        issue: TIssue,
        state: TState,
        session_manager: SessionManager,
        **kwargs: Any,
    ) -> Session | None:
        issue_num = self.get_issue_number(issue)
        expected_prefix = f"{self.platform_name} Issue #{issue_num}:"

        try:
            sessions = session_manager.list_sessions()
            for session_meta in sessions:
                if session_meta.title.startswith(expected_prefix):
                    try:
                        session = session_manager.load_session(session_meta.id)
                        logger.info(f"Found session {session_meta.id} by title search")
                        return session
                    except Exception as e:
                        logger.debug(f"Failed to load session {session_meta.id}: {e}")
                        continue
        except Exception as e:
            logger.debug(f"List sessions failed: {e}")

        return None


class SessionRecoveryChain[TIssue, TState]:
    """Chain of Responsibility for session recovery."""

    def __init__(self, strategies: list[BaseSessionRecoveryStrategy[TIssue, TState]]):
        self.strategies = strategies

    def recover_session(
        self,
        issue: TIssue,
        state: TState,
        session_manager: SessionManager,
        **kwargs: Any,
    ) -> Session:
        """Try each strategy until one succeeds."""
        for strategy in self.strategies:
            try:
                session = strategy.recover(issue, state, session_manager, **kwargs)
                if session:
                    logger.info(f"Session recovered using {strategy.__class__.__name__}")
                    return session
            except Exception as e:
                logger.error(f"Strategy {strategy.__class__.__name__} failed: {e}")
                continue

        raise RuntimeError("No recovery strategy succeeded")
