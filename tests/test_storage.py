"""Tests for storage backend interface."""

from datetime import datetime
from pathlib import Path

import pytest

from alphaseek.models import Message, ProviderConfig, Session, SessionMetadata
from alphaseek.storage import StorageBackend


class ConcreteStorage(StorageBackend):
    """Concrete implementation of StorageBackend for testing."""

    def __init__(self):
        self.sessions = {}

    def save_session(self, session: Session) -> None:
        self.sessions[session.id] = session

    def load_session(self, session_id: str) -> Session | None:
        return self.sessions.get(session_id)

    def delete_session(self, session_id: str) -> bool:
        if session_id in self.sessions:
            del self.sessions[session_id]
            return True
        return False

    def list_sessions(self) -> list[SessionMetadata]:
        return [SessionMetadata.from_session(s) for s in self.sessions.values()]

    def session_exists(self, session_id: str) -> bool:
        return session_id in self.sessions

    def export_session(self, session_id: str, output_path: Path) -> bool:
        return session_id in self.sessions


@pytest.fixture
def sample_session():
    """Create a sample session for testing."""
    provider_config = ProviderConfig(
        provider="openai",
        model="gpt-4",
        api_key="test-key",
    )
    return Session(
        id="test-session-123",
        title="Test Session",
        created_at=datetime.now(),
        updated_at=datetime.now(),
        messages=[
            Message(
                role="user",
                content="Hello",
                timestamp=datetime.now(),
            ),
        ],
        provider_config=provider_config,
    )


@pytest.fixture
def sample_session2():
    """Create another sample session for testing."""
    provider_config = ProviderConfig(
        provider="openai",
        model="gpt-4",
        api_key="test-key",
    )
    return Session(
        id="test-session-456",
        title="Session 2",
        created_at=datetime.now(),
        updated_at=datetime.now(),
        messages=[],
        provider_config=provider_config,
    )


class TestStorageBackend:
    """Test cases for StorageBackend abstract class."""

    def test_save_and_load_session(self, sample_session):
        """Test saving and loading a session."""
        storage = ConcreteStorage()

        storage.save_session(sample_session)
        loaded = storage.load_session(sample_session.id)

        assert loaded is not None
        assert loaded.id == sample_session.id
        assert loaded.title == "Test Session"

    def test_load_nonexistent_session(self):
        """Test loading a non-existent session."""
        storage = ConcreteStorage()
        loaded = storage.load_session("nonexistent")

        assert loaded is None

    def test_delete_session(self, sample_session):
        """Test deleting a session."""
        storage = ConcreteStorage()

        storage.save_session(sample_session)
        assert storage.session_exists(sample_session.id)

        result = storage.delete_session(sample_session.id)

        assert result is True
        assert not storage.session_exists(sample_session.id)

    def test_delete_nonexistent_session(self):
        """Test deleting a non-existent session."""
        storage = ConcreteStorage()
        result = storage.delete_session("nonexistent")

        assert result is False

    def test_list_sessions(self, sample_session, sample_session2):
        """Test listing sessions."""
        storage = ConcreteStorage()

        storage.save_session(sample_session)
        storage.save_session(sample_session2)

        sessions = storage.list_sessions()

        assert len(sessions) == 2
        titles = [s.title for s in sessions]
        assert "Test Session" in titles
        assert "Session 2" in titles

    def test_session_exists(self, sample_session):
        """Test checking if session exists."""
        storage = ConcreteStorage()

        assert not storage.session_exists(sample_session.id)

        storage.save_session(sample_session)

        assert storage.session_exists(sample_session.id)

    def test_export_session(self, sample_session):
        """Test exporting a session."""
        storage = ConcreteStorage()
        storage.save_session(sample_session)

        result = storage.export_session(sample_session.id, Path("/tmp/test.json"))

        assert result is True

    def test_export_nonexistent_session(self):
        """Test exporting a non-existent session."""
        storage = ConcreteStorage()
        result = storage.export_session("nonexistent", Path("/tmp/test.json"))

        assert result is False

    def test_get_session_refs_default(self, sample_session):
        """Test default get_session_refs returns None."""
        storage = ConcreteStorage()
        storage.save_session(sample_session)

        refs = storage.get_session_refs(sample_session.id)

        assert refs is None
