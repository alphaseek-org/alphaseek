"""Tests for remote agent execution.

This module contains unit tests for the internal runner classes
that enable remote agent execution using Flame's Runner API.

Note: These tests import internal classes (prefixed with _) for unit testing.
The public API only exposes AgentExecutor.
"""

import os
from datetime import datetime
from unittest.mock import MagicMock, patch

import pytest

from alphaseek.models import Message


class TestRemoteAgent:
    """Tests for _RemoteAgent class."""

    def test_create_agent(self):
        """Test creating _RemoteAgent."""
        from alphaseek.agent.executor import _RemoteAgent
        from alphaseek.config import Config
        from alphaseek.models import AgentSessionContext

        config = Config()
        config.provider = "openai"
        config.api_key = "test-key"
        config.models = ["gpt-4"]

        context = AgentSessionContext(config=config)
        agent = _RemoteAgent(context)

        assert agent._context == context
        assert agent._loaded_messages is None  # Not loaded until first access

    def test_get_state_empty(self):
        """Test get_state returns message count."""
        from alphaseek.agent.executor import _RemoteAgent
        from alphaseek.config import Config
        from alphaseek.models import AgentSessionContext

        config = Config()
        config.provider = "openai"
        config.api_key = "test-key"
        config.models = ["gpt-4"]

        context = AgentSessionContext(config=config)
        agent = _RemoteAgent(context)

        state = agent.get_state()

        assert state["message_count"] == 0
        assert state["has_messages_ref"] is False


class TestRemoteAgentService:
    """Tests for _RemoteAgentService wrapper."""

    def test_create_service(self):
        """Test creating _RemoteAgentService."""
        from alphaseek.agent.executor import _RemoteAgentService
        from alphaseek.models import AgentSessionContext

        mock_service = MagicMock()
        mock_runner = MagicMock()
        context = AgentSessionContext(session_id="test-session")

        service = _RemoteAgentService(mock_service, mock_runner, context)

        assert service._service == mock_service
        assert service._runner == mock_runner
        assert service._context == context

    def test_chat_calls_service(self):
        """Test that chat() calls the underlying service."""
        from alphaseek.agent.executor import _RemoteAgentService
        from alphaseek.models import AgentSessionContext

        mock_future = MagicMock()
        mock_future.get.return_value = "Hello, I'm an AI assistant!"

        mock_service = MagicMock()
        mock_service.return_value = mock_future

        mock_runner = MagicMock()
        context = AgentSessionContext(session_id="test-session")

        service = _RemoteAgentService(mock_service, mock_runner, context)

        messages = [
            Message(role="user", content="Hello", timestamp=datetime.now()),
        ]

        result = service.chat(messages)

        assert result == "Hello, I'm an AI assistant!"
        mock_service.assert_called_once()
        call_args, _ = mock_service.call_args
        assert call_args[0] == context
        assert call_args[1] == [messages[0].to_dict()]
        assert call_args[2] is None
        mock_future.get.assert_called_once()

    def test_chat_async_returns_future(self):
        """Test that chat_async() returns an ObjectFuture."""
        from alphaseek.agent.executor import _RemoteAgentService
        from alphaseek.models import AgentSessionContext

        mock_future = MagicMock()
        mock_service = MagicMock()
        mock_service.return_value = mock_future

        mock_runner = MagicMock()
        context = AgentSessionContext(session_id="test-session")

        service = _RemoteAgentService(mock_service, mock_runner, context)

        messages = [
            Message(role="user", content="Hello", timestamp=datetime.now()),
        ]

        result = service.chat_async(messages)

        assert result == mock_future
        mock_service.assert_called_once()
        call_args, _ = mock_service.call_args
        assert call_args[0] == context
        assert call_args[1] == [messages[0].to_dict()]
        assert call_args[2] is None


class TestRemoteAgentRunner:
    """Tests for _RemoteAgentRunner class."""

    @pytest.fixture
    def mock_runner(self):
        """Set up mocked Flame Runner."""
        with patch("alphaseek.agent.executor.Runner") as mock:
            yield mock

    def test_auto_start_on_init(self, mock_runner):
        """Test that Runner auto-starts on initialization."""
        from alphaseek.agent.executor import _RemoteAgentRunner

        runner = _RemoteAgentRunner("test-agent")

        mock_runner.assert_called_once_with("test-agent", fail_if_exists=False)
        assert runner.app_name == "test-agent"

    def test_init_with_fail_if_exists(self, mock_runner):
        """Test initialization with fail_if_exists=True."""
        from alphaseek.agent.executor import _RemoteAgentRunner

        _RemoteAgentRunner("test-agent", fail_if_exists=True)

        mock_runner.assert_called_once_with("test-agent", fail_if_exists=True)

    def test_create_agent_with_remote_config(self, mock_runner):
        """Test creating agent with AgentSessionContext."""
        from alphaseek.agent.executor import _RemoteAgent, _RemoteAgentRunner
        from alphaseek.config import Config
        from alphaseek.models import AgentSessionContext

        runner = _RemoteAgentRunner("test-agent")

        config = Config()
        config.provider = "openai"
        config.api_key = "test-key"
        config.models = ["gpt-4"]

        context = AgentSessionContext(config=config, session_id="test-session")

        runner.create_agent(context)

        mock_runner.return_value.service.assert_called_once()
        call_args, call_kwargs = mock_runner.return_value.service.call_args
        assert len(call_args) == 1
        execution_object = call_args[0]
        assert callable(execution_object)
        assert not isinstance(execution_object, _RemoteAgent)
        assert call_kwargs == {"autoscale": True}
        assert execution_object._session_context.session_id == "test-session"

    def test_explicit_close(self, mock_runner):
        """Test explicit close() releases reference without calling Runner.close().

        The Flame application should be preserved for reuse, so we intentionally
        do NOT call the underlying Runner.close() which would unregister the app.
        """
        from alphaseek.agent.executor import _RemoteAgentRunner

        runner = _RemoteAgentRunner("test-agent")
        runner.close()

        # Should NOT call Runner.close() - app is preserved for reuse
        mock_runner.return_value.close.assert_not_called()
        assert runner.is_active is False

    def test_close_idempotent(self, mock_runner):
        """Test that close() can be called multiple times safely."""
        from alphaseek.agent.executor import _RemoteAgentRunner

        runner = _RemoteAgentRunner("test-agent")
        runner.close()
        runner.close()  # Should not raise

        # close() should never call the underlying runner (app preserved)
        assert mock_runner.return_value.close.call_count == 0

    def test_context_manager(self, mock_runner):
        """Test using _RemoteAgentRunner as context manager.

        Context manager exit should release reference but NOT close the
        underlying Runner (to preserve the Flame application for reuse).
        """
        from alphaseek.agent.executor import _RemoteAgentRunner

        with _RemoteAgentRunner("test-agent") as runner:
            assert runner.is_active is True

        # Should NOT call Runner.close() - app is preserved
        mock_runner.return_value.close.assert_not_called()

    def test_is_active_property(self, mock_runner):
        """Test is_active property."""
        from alphaseek.agent.executor import _RemoteAgentRunner

        runner = _RemoteAgentRunner("test-agent")
        assert runner.is_active is True

        runner.close()
        assert runner.is_active is False

    def test_create_agent_after_close_raises(self, mock_runner):
        """Test that create_agent raises error after close."""
        from alphaseek.agent.executor import _RemoteAgentRunner, _RunnerError
        from alphaseek.config import Config
        from alphaseek.models import AgentSessionContext

        runner = _RemoteAgentRunner("test-agent")
        runner.close()

        config = Config()
        config.provider = "openai"
        config.api_key = "test-key"
        config.models = ["gpt-4"]

        context = AgentSessionContext(config=config)

        with pytest.raises(_RunnerError) as exc_info:
            runner.create_agent(context)

        assert "has been closed" in str(exc_info.value)


class TestIntegration:
    """Integration tests requiring Flame cluster."""

    @pytest.mark.integration
    @pytest.mark.skipif(
        not os.environ.get("FLAME_ENDPOINT"), reason="Flame cluster endpoint not configured"
    )
    def test_remote_agent_chat(self):
        """Test full remote agent chat flow."""
        from alphaseek.agent.executor import _RemoteAgentRunner
        from alphaseek.config import Config
        from alphaseek.models import AgentSessionContext, Message

        api_key = os.environ.get("OPENAI_API_KEY")
        if not api_key:
            pytest.skip("OPENAI_API_KEY not set")

        config = Config()
        config.provider = "openai"
        config.api_key = api_key
        config.models = ["gpt-3.5-turbo"]
        config.filesystem_read_only = True

        context = AgentSessionContext(config=config)

        runner = _RemoteAgentRunner("integration-test")
        try:
            agent = runner.create_agent(context)

            messages = [Message(role="user", content="Say hello", timestamp=datetime.now())]
            response = agent.chat(messages)

            assert isinstance(response, str)
            assert len(response) > 0
        finally:
            runner.close()

    @pytest.mark.integration
    @pytest.mark.skipif(
        not os.environ.get("FLAME_ENDPOINT"), reason="Flame cluster endpoint not configured"
    )
    def test_remote_agent_with_builtin_functions(self):
        """Test remote agent can use built-in functions."""
        from alphaseek.agent.executor import _RemoteAgentRunner
        from alphaseek.config import Config
        from alphaseek.models import AgentSessionContext, Message

        api_key = os.environ.get("OPENAI_API_KEY")
        if not api_key:
            pytest.skip("OPENAI_API_KEY not set")

        config = Config()
        config.provider = "openai"
        config.api_key = api_key
        config.models = ["gpt-4"]

        context = AgentSessionContext(config=config)

        runner = _RemoteAgentRunner("functions-test")
        try:
            agent = runner.create_agent(context)

            # Test file operations (sandboxed to working directory)
            messages = [
                Message(
                    role="user",
                    content="Create a file called test.txt with 'Hello World'",
                    timestamp=datetime.now(),
                )
            ]
            response = agent.chat(messages)

            assert isinstance(response, str)
        finally:
            runner.close()

    @pytest.mark.integration
    @pytest.mark.skipif(
        not os.environ.get("FLAME_ENDPOINT"), reason="Flame cluster endpoint not configured"
    )
    def test_remote_agent_with_skills_auto_download(self):
        """Test remote agent auto-downloads skills from xflops/skills."""
        from alphaseek.agent.executor import _RemoteAgentRunner
        from alphaseek.config import Config
        from alphaseek.models import AgentSessionContext, Message

        api_key = os.environ.get("OPENAI_API_KEY")
        if not api_key:
            pytest.skip("OPENAI_API_KEY not set")

        config = Config()
        config.provider = "openai"
        config.api_key = api_key
        config.models = ["gpt-4"]

        context = AgentSessionContext(config=config)

        runner = _RemoteAgentRunner("skills-test")
        try:
            agent = runner.create_agent(context)

            # Agent should have access to all skills from xflops/skills
            messages = [
                Message(role="user", content="List available skills", timestamp=datetime.now())
            ]
            response = agent.chat(messages)

            assert isinstance(response, str)
        finally:
            runner.close()
