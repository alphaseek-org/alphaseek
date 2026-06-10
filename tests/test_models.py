"""Tests for Alphaseek data models."""

from datetime import datetime

import pytest

from alphaseek.models import Message, Session, SessionMetadata


def test_message_creation():
    """Test creating a message."""
    msg = Message(
        role="user",
        content="Hello, world!",
        timestamp=datetime.now(),
    )
    assert msg.role == "user"
    assert msg.content == "Hello, world!"
    assert msg.metadata == {}


def test_message_serialization():
    """Test message to_dict and from_dict."""
    now = datetime.now()
    msg = Message(
        role="assistant",
        content="Hi there!",
        timestamp=now,
        metadata={"model": "gpt-4"},
    )

    # Serialize
    data = msg.to_dict()
    assert data["role"] == "assistant"
    assert data["content"] == "Hi there!"
    assert data["metadata"]["model"] == "gpt-4"

    # Deserialize
    msg2 = Message.from_dict(data)
    assert msg2.role == msg.role
    assert msg2.content == msg.content
    assert msg2.metadata == msg.metadata


def test_session_creation():
    """Test creating a new session."""
    session = Session.create_new(title="Test Session")

    assert session.id is not None
    assert session.title == "Test Session"
    assert len(session.messages) == 0
    assert session.created_at is not None
    assert session.updated_at is not None


def test_session_add_message():
    """Test adding messages to a session."""
    session = Session.create_new()

    session.add_message("user", "Test message")

    assert len(session.messages) == 1
    assert session.messages[0].role == "user"
    assert session.messages[0].content == "Test message"
    assert session.get_message_count() == 1


def test_session_auto_generate_title():
    """Test auto-generating session title from first message."""
    session = Session.create_new()
    session.add_message("user", "What is Python?")

    session.auto_generate_title()

    assert session.title == "What is Python?"


def test_session_auto_generate_title_truncation():
    """Test title truncation for long messages."""
    session = Session.create_new()
    long_message = "a" * 100
    session.add_message("user", long_message)

    session.auto_generate_title()

    assert len(session.title) == 53  # 50 chars + "..."
    assert session.title.endswith("...")


def test_session_serialization():
    """Test session serialization."""
    session = Session.create_new(title="Test")
    session.add_message("user", "Hello")
    session.add_message("assistant", "Hi!")

    # Serialize
    data = session.to_dict()
    assert data["title"] == "Test"
    assert data["id"] == session.id

    # Deserialize
    session2 = Session.from_dict(data, session.messages)
    assert session2.id == session.id
    assert session2.title == session.title
    assert len(session2.messages) == 2


def test_session_metadata_from_session():
    """Test creating metadata from session."""
    session = Session.create_new(title="Test Session")
    session.add_message("user", "Message 1")
    session.add_message("assistant", "Response 1")

    metadata = SessionMetadata.from_session(session, size_bytes=1024)

    assert metadata.id == session.id
    assert metadata.title == session.title
    assert metadata.message_count == 2
    assert metadata.size_bytes == 1024


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
