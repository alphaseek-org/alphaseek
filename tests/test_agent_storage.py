"""Tests for agent storage backend.

This module contains unit tests for the AgentStorageBackend class
that uses Flame's distributed object cache for session persistence.
"""

from datetime import datetime
from unittest.mock import MagicMock, call, patch

import pytest

from alphaseek.models import Message, ProviderConfig, Session


class TestSessionRefs:
    """Tests for SessionRefs dataclass."""

    def test_create_refs(self):
        """Test creating SessionRefs."""
        from alphaseek.agent.storage import SessionRefs

        refs = SessionRefs(session_id="test-123")

        assert refs.session_id == "test-123"
        assert refs.metadata_ref is None
        assert refs.messages_ref is None

    def test_refs_with_object_refs(self):
        """Test SessionRefs with actual ObjectRef values."""
        from alphaseek.agent.storage import SessionRefs

        # Mock ObjectRef
        mock_metadata_ref = MagicMock()
        mock_messages_ref = MagicMock()

        refs = SessionRefs(
            session_id="test-123",
            metadata_ref=mock_metadata_ref,
            messages_ref=mock_messages_ref,
        )

        assert refs.session_id == "test-123"
        assert refs.metadata_ref == mock_metadata_ref
        assert refs.messages_ref == mock_messages_ref


class TestAgentStorageBackendWithMocks:
    """Tests for AgentStorageBackend with mocked flamepy."""

    @pytest.fixture
    def mock_flamepy(self):
        """Set up mocked flamepy modules."""
        mock_put = MagicMock(return_value=MagicMock(name="ObjectRef"))
        mock_get = MagicMock(return_value={})
        mock_update = MagicMock(return_value=MagicMock(name="ObjectRef"))
        mock_list_sessions = MagicMock(return_value=[])

        with (
            patch.dict(
                "sys.modules",
                {
                    "flamepy": MagicMock(),
                    "flamepy.core": MagicMock(
                        put_object=mock_put,
                        get_object=mock_get,
                        update_object=mock_update,
                        list_sessions=mock_list_sessions,
                        ObjectRef=MagicMock,
                    ),
                },
            ),
            patch("alphaseek.agent.storage.put_object", mock_put),
            patch("alphaseek.agent.storage.get_object", mock_get),
            patch("alphaseek.agent.storage.update_object", mock_update),
            patch("alphaseek.agent.storage.list_flame_sessions", mock_list_sessions),
        ):
            yield {
                "put_object": mock_put,
                "get_object": mock_get,
                "update_object": mock_update,
                "list_flame_sessions": mock_list_sessions,
            }

    @pytest.fixture
    def sample_session(self):
        """Create a sample session for testing."""
        provider_config = ProviderConfig(
            provider="openai",
            model="gpt-4",
            api_key="test-key",
        )

        session = Session(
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
                Message(
                    role="assistant",
                    content="Hi there!",
                    timestamp=datetime.now(),
                ),
            ],
            provider_config=provider_config,
        )

        return session

    def test_init_checks_connection(self, mock_flamepy):
        """Test that init verifies Flame connection."""
        from alphaseek.agent.storage import AgentStorageBackend

        AgentStorageBackend()

        # list_flame_sessions should be called to verify connection
        mock_flamepy["list_flame_sessions"].assert_called_once()

    def test_save_session_creates_refs(self, mock_flamepy, sample_session):
        """Test that save_session creates object references."""
        from alphaseek.agent.storage import AgentStorageBackend

        backend = AgentStorageBackend()

        # Reset mock call counts after init
        mock_flamepy["put_object"].reset_mock()

        # Save session
        backend.save_session(sample_session)

        # Should call put_object for metadata and messages (2 calls)
        assert mock_flamepy["put_object"].call_count == 2
        expected_key_prefix = f"alphaseek-agent/{sample_session.id}"
        mock_flamepy["put_object"].assert_has_calls(
            [
                call(expected_key_prefix, sample_session.to_dict()),
                call(
                    expected_key_prefix,
                    {"messages": [m.to_dict() for m in sample_session.messages]},
                ),
            ]
        )

    def test_save_session_updates_existing(self, mock_flamepy, sample_session):
        """Test that save_session updates existing refs."""
        from alphaseek.agent.storage import AgentStorageBackend, SessionRefs

        backend = AgentStorageBackend()

        # Pre-populate refs cache
        existing_refs = SessionRefs(
            session_id=sample_session.id,
            metadata_ref=MagicMock(),
            messages_ref=MagicMock(),
        )
        backend._refs_cache[sample_session.id] = existing_refs

        # Reset mock call counts
        mock_flamepy["put_object"].reset_mock()
        mock_flamepy["update_object"].reset_mock()

        # Save session
        backend.save_session(sample_session)

        # Should call update_object for both metadata and messages
        assert mock_flamepy["update_object"].call_count == 2  # metadata, messages
        assert mock_flamepy["put_object"].call_count == 0  # No new objects

    def test_load_session_from_cache(self, mock_flamepy, sample_session):
        """Test loading session from refs cache."""
        from alphaseek.agent.storage import AgentStorageBackend, SessionRefs

        backend = AgentStorageBackend()

        # Set up mocks
        mock_metadata_ref = MagicMock()
        mock_messages_ref = MagicMock()

        # Pre-populate refs cache
        refs = SessionRefs(
            session_id=sample_session.id,
            metadata_ref=mock_metadata_ref,
            messages_ref=mock_messages_ref,
        )
        backend._refs_cache[sample_session.id] = refs

        # Set up return values for get_object
        mock_flamepy["get_object"].side_effect = [
            sample_session.to_dict(),  # metadata
            {"messages": [m.to_dict() for m in sample_session.messages]},  # messages
        ]

        # Load session
        loaded = backend.load_session(sample_session.id)

        assert loaded is not None
        assert loaded.id == sample_session.id
        assert loaded.title == sample_session.title
        assert len(loaded.messages) == 2

    def test_load_session_not_found(self, mock_flamepy):
        """Test loading non-existent session returns None."""
        from alphaseek.agent.storage import AgentStorageBackend

        backend = AgentStorageBackend()

        # Load non-existent session
        loaded = backend.load_session("non-existent-id")

        assert loaded is None

    def test_delete_session(self, mock_flamepy, sample_session):
        """Test deleting a session."""
        from alphaseek.agent.storage import AgentStorageBackend, SessionRefs

        backend = AgentStorageBackend()

        # Pre-populate refs cache
        refs = SessionRefs(
            session_id=sample_session.id,
            metadata_ref=MagicMock(),
            messages_ref=MagicMock(),
        )
        backend._refs_cache[sample_session.id] = refs

        # Delete session
        result = backend.delete_session(sample_session.id)

        assert result is True
        assert sample_session.id not in backend._refs_cache

    def test_delete_session_not_found(self, mock_flamepy):
        """Test deleting non-existent session returns False."""
        from alphaseek.agent.storage import AgentStorageBackend

        backend = AgentStorageBackend()

        # Delete non-existent session
        result = backend.delete_session("non-existent-id")

        assert result is False

    def test_list_sessions(self, mock_flamepy, sample_session):
        """Test listing sessions from local cache."""
        from alphaseek.agent.storage import AgentStorageBackend, SessionRefs

        backend = AgentStorageBackend()

        # Pre-populate refs cache with sessions
        mock_metadata_ref = MagicMock()
        refs = SessionRefs(
            session_id=sample_session.id,
            metadata_ref=mock_metadata_ref,
            messages_ref=MagicMock(),
        )
        backend._refs_cache[sample_session.id] = refs

        # Set up return value for get_object (metadata)
        mock_flamepy["get_object"].return_value = sample_session.to_dict()

        # List sessions
        sessions = backend.list_sessions()

        assert len(sessions) == 1
        assert sessions[0].id == sample_session.id
        assert sessions[0].title == sample_session.title

    def test_session_exists(self, mock_flamepy, sample_session):
        """Test checking if session exists."""
        from alphaseek.agent.storage import AgentStorageBackend, SessionRefs

        backend = AgentStorageBackend()

        # Pre-populate refs cache
        refs = SessionRefs(session_id=sample_session.id)
        backend._refs_cache[sample_session.id] = refs

        # Check existence
        assert backend.session_exists(sample_session.id) is True
        assert backend.session_exists("non-existent") is False

    def test_export_session(self, mock_flamepy, sample_session, tmp_path):
        """Test exporting session to JSON file."""
        from alphaseek.agent.storage import AgentStorageBackend, SessionRefs

        backend = AgentStorageBackend()

        # Pre-populate refs cache
        mock_metadata_ref = MagicMock()
        mock_messages_ref = MagicMock()
        refs = SessionRefs(
            session_id=sample_session.id,
            metadata_ref=mock_metadata_ref,
            messages_ref=mock_messages_ref,
        )
        backend._refs_cache[sample_session.id] = refs

        # Set up return values for get_object
        mock_flamepy["get_object"].side_effect = [
            sample_session.to_dict(),  # metadata
            {"messages": [m.to_dict() for m in sample_session.messages]},  # messages
        ]

        # Export session
        output_path = tmp_path / "export.json"
        result = backend.export_session(sample_session.id, output_path)

        assert result is True
        assert output_path.exists()

        # Verify content
        import json

        with open(output_path) as f:
            exported = json.load(f)

        assert exported["id"] == sample_session.id
        assert exported["title"] == sample_session.title
        assert len(exported["messages"]) == 2
