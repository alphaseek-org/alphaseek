"""Tests for environment and script functions."""

import json
import os
from concurrent.futures import TimeoutError
from unittest.mock import MagicMock, patch

from flamepy import FlameError, FlameErrorCode

from alphaseek.config import Config
from alphaseek.functions.env import get_env
from alphaseek.functions.sandbox import Sandbox
from alphaseek.functions.script import run_script
from alphaseek.models import AgentSessionContext


def _context(session_id: str | None = None) -> AgentSessionContext:
    config = Config()
    config.filesystem_base_path = "."
    return AgentSessionContext(config=config, session_id=session_id)


class TestGetEnv:
    """Test cases for get_env function."""

    async def test_get_env_found(self):
        """Test retrieving existing environment variable."""
        os.environ["TEST_VAR_EXISTS"] = "test_value_123"

        result = await get_env(_context(), "TEST_VAR_EXISTS")

        assert result["success"] is True
        assert result["found"] is True
        assert result["value"] == "test_value_123"
        assert result["name"] == "TEST_VAR_EXISTS"

        del os.environ["TEST_VAR_EXISTS"]

    async def test_get_env_not_found(self):
        """Test retrieving non-existent environment variable."""
        result = await get_env(_context(), "NONEXISTENT_VAR_12345")

        assert result["success"] is True
        assert result["found"] is False
        assert result["value"] is None
        assert result["name"] == "NONEXISTENT_VAR_12345"

    async def test_get_env_with_default(self):
        """Test default value when variable not found."""
        result = await get_env(_context(), "MISSING_VAR_67890", default="default_value")

        assert result["success"] is True
        assert result["found"] is False
        assert result["value"] == "default_value"
        assert result["name"] == "MISSING_VAR_67890"

    async def test_get_env_empty_string(self):
        """Test variable set to empty string."""
        os.environ["EMPTY_VAR_TEST"] = ""

        result = await get_env(_context(), "EMPTY_VAR_TEST")

        assert result["success"] is True
        assert result["found"] is True
        assert result["value"] == ""
        assert result["name"] == "EMPTY_VAR_TEST"

        del os.environ["EMPTY_VAR_TEST"]


class TestSandbox:
    """Tests for the reusable Flame script sandbox."""

    async def test_sandbox_rejects_unsupported_language(self):
        try:
            Sandbox(language="ruby")
        except ValueError as e:
            assert "Unsupported language" in str(e)
        else:
            raise AssertionError("Sandbox should reject unsupported languages")

    async def test_sandbox_run_uses_named_flmexec_session(self):
        session = MagicMock()
        session.id = "sandbox-session"
        future = MagicMock()
        future.result.return_value = json.dumps({"data": list(b"hello\n")}).encode()
        session.run.return_value = future

        with patch("flamepy.open_session", return_value=session) as open_session:
            sandbox = Sandbox(ssn_id="sandbox-session", language="python", runtime="3.12")
            result = await sandbox.run("print('hello')", input="stdin text", timeout=30)
            await sandbox.close()

        assert result["output"] == "hello\n"
        assert result["status"] == 0
        assert result["message"] is None
        open_session.assert_called_once()
        call_args = open_session.call_args
        assert call_args.args[0] == "sandbox-session"
        assert call_args.kwargs["spec"].id == "sandbox-session"
        assert call_args.kwargs["spec"].application == "flmexec"
        session.close.assert_called_once()
        future.result.assert_called_once_with(timeout=30)

        request = json.loads(session.run.call_args.args[0].decode())
        assert request == {
            "language": "python",
            "runtime": "3.12",
            "code": "print('hello')",
            "input": list(b"stdin text"),
        }

    async def test_sandbox_close_without_session_is_noop(self):
        sandbox = Sandbox(ssn_id="unused")
        await sandbox.close()
        assert sandbox.id == "unused"


class TestRunScript:
    """Tests for run_script function."""

    async def test_run_script_rejects_empty_code(self):
        result = await run_script(_context(), "")

        assert result["success"] is False
        assert "No script code" in result["error"]

    async def test_run_script_uses_flmexec_session(self):
        session = MagicMock()
        session.id = "session-123"
        future = MagicMock()
        future.result.return_value = json.dumps({"data": list(b"hello\n")}).encode()
        session.run.return_value = future

        with patch("flamepy.open_session", return_value=session) as open_session:
            result = await run_script(
                _context(session_id="session-123"),
                "print('hello')",
                input="stdin text",
            )

        assert result["success"] is True
        assert result["output"] == "hello\n"
        call_args = open_session.call_args
        assert call_args.args[0] == "session-123"
        assert call_args.kwargs["spec"].id == "session-123"
        assert call_args.kwargs["spec"].application == "flmexec"
        session.close.assert_not_called()
        future.result.assert_called_once_with(timeout=600)

        request = json.loads(session.run.call_args.args[0].decode())
        assert request == {
            "language": "python",
            "code": "print('hello')",
            "input": list(b"stdin text"),
        }

    async def test_run_script_uses_anonymous_session_without_context_session_id(self):
        session = MagicMock()
        session.id = "generated-session"
        future = MagicMock()
        future.result.return_value = json.dumps({"data": []}).encode()
        session.run.return_value = future

        with patch("flamepy.core.create_session", return_value=session) as create_session:
            result = await run_script(_context(), "print(1)")

        assert result["success"] is True
        create_session.assert_called_once_with("flmexec")

    async def test_run_script_timeout(self):
        session = MagicMock()
        session.id = "session-123"
        future = MagicMock()
        future.result.side_effect = TimeoutError()
        session.run.return_value = future

        with patch("flamepy.core.create_session", return_value=session):
            result = await run_script(_context(), "print(1)")

        assert result["success"] is False
        assert result["error"] is not None
        session.close.assert_not_called()

    async def test_run_script_flame_error(self):
        with patch(
            "flamepy.core.create_session",
            side_effect=FlameError(FlameErrorCode.NOT_FOUND, "missing app"),
        ):
            result = await run_script(_context(), "print(1)")

        assert result["success"] is False
        assert result["error"] is not None


class TestRunScriptRegistration:
    """Tests for run_script registration in FunctionManager."""

    async def test_run_script_registered_and_run_cmd_removed(self):
        from alphaseek.functions.manager import FunctionManager

        manager = FunctionManager(_context())
        assert manager.has_function("run_script")
        assert not manager.has_function("run_cmd")

        info = manager.get_function_info("run_script")
        assert info is not None
        assert "code" in info["parameters"]["properties"]
        assert "input" in info["parameters"]["properties"]
        assert "language" not in info["parameters"]["properties"]
        assert "ssn_id" not in info["parameters"]["properties"]
        assert "runtime" not in info["parameters"]["properties"]
        assert "timeout" not in info["parameters"]["properties"]
        assert "encoding" not in info["parameters"]["properties"]
        assert info["parameters"]["required"] == ["code"]
