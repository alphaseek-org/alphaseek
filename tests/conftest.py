"""Shared pytest fixtures for AlphaSeek tests."""

from __future__ import annotations

import tempfile
from pathlib import Path
from typing import TYPE_CHECKING

import pytest

from alphaseek.config import Config
from alphaseek.models import AgentSessionContext, Message, ProviderConfig, Session

if TYPE_CHECKING:
    from collections.abc import Iterator


@pytest.fixture
def tmp_dir() -> Iterator[Path]:
    """Create a temporary directory for testing."""
    with tempfile.TemporaryDirectory() as tmp:
        yield Path(tmp)


@pytest.fixture
def base_config() -> Config:
    """Create a basic Config instance for testing."""
    config = Config()
    config.provider = "custom"
    config.api_key = "test-api-key"
    return config


@pytest.fixture
def filesystem_config(tmp_dir: Path) -> Config:
    """Create a Config with filesystem settings for testing."""
    config = Config()
    config.filesystem_base_path = tmp_dir
    config.filesystem_allowed_paths = [tmp_dir]
    config.filesystem_read_only = False
    return config


@pytest.fixture
def http_config() -> Config:
    """Create a Config with HTTP settings for testing."""
    config = Config()
    config.http_timeout = 10
    config.http_allowed_domains = []
    return config


@pytest.fixture
def agent_context(base_config: Config) -> AgentSessionContext:
    """Create a basic AgentSessionContext for testing."""
    return AgentSessionContext(config=base_config)


@pytest.fixture
def filesystem_context(filesystem_config: Config) -> AgentSessionContext:
    """Create an AgentSessionContext with filesystem settings."""
    return AgentSessionContext(config=filesystem_config)


@pytest.fixture
def http_context(http_config: Config) -> AgentSessionContext:
    """Create an AgentSessionContext with HTTP settings."""
    return AgentSessionContext(config=http_config)


@pytest.fixture
def provider_config() -> ProviderConfig:
    """Create a basic ProviderConfig for testing."""
    return ProviderConfig(
        provider="custom",
        api_key="test-api-key",
        model="test-model",
        base_url="https://api.test.com/v1",
    )


@pytest.fixture
def sample_messages() -> list[Message]:
    """Create sample messages for testing."""
    return [
        Message(role="system", content="You are a helpful assistant."),
        Message(role="user", content="Hello!"),
        Message(role="assistant", content="Hi there! How can I help you?"),
    ]


@pytest.fixture
def sample_session(provider_config: ProviderConfig, sample_messages: list[Message]) -> Session:
    """Create a sample session for testing."""
    session = Session.create_new(title="Test Session", provider_config=provider_config)
    for msg in sample_messages:
        session.messages.append(msg)
    return session
