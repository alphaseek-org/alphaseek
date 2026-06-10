"""Tests for shell functions."""

import os
import platform
import subprocess
from unittest.mock import MagicMock, patch

import pytest

from alphaseek.config import Config
from alphaseek.functions.shell import get_env, run_cmd
from alphaseek.models import AgentSessionContext


@pytest.fixture
def context():
    """Create test context with configuration."""
    config = Config()
    config.filesystem_base_path = "."
    return AgentSessionContext(config=config)


@pytest.fixture
def context_with_tmpdir(tmp_path):
    """Create test context with temp directory."""
    config = Config()
    config.filesystem_base_path = str(tmp_path)
    return AgentSessionContext(config=config)


class TestGetEnv:
    """Test cases for get_env function."""

    def test_get_env_found(self):
        """Test retrieving existing environment variable."""
        # Set a test variable
        os.environ["TEST_VAR_EXISTS"] = "test_value_123"

        context = AgentSessionContext(config=Config())
        result = get_env(context, "TEST_VAR_EXISTS")

        assert result["success"] is True
        assert result["found"] is True
        assert result["value"] == "test_value_123"
        assert result["name"] == "TEST_VAR_EXISTS"

        # Clean up
        del os.environ["TEST_VAR_EXISTS"]

    def test_get_env_not_found(self):
        """Test retrieving non-existent environment variable."""
        context = AgentSessionContext(config=Config())
        result = get_env(context, "NONEXISTENT_VAR_12345")

        assert result["success"] is True
        assert result["found"] is False
        assert result["value"] is None
        assert result["name"] == "NONEXISTENT_VAR_12345"

    def test_get_env_with_default(self):
        """Test default value when variable not found."""
        context = AgentSessionContext(config=Config())
        result = get_env(context, "MISSING_VAR_67890", default="default_value")

        assert result["success"] is True
        assert result["found"] is False
        assert result["value"] == "default_value"
        assert result["name"] == "MISSING_VAR_67890"

    def test_get_env_empty_string(self):
        """Test variable set to empty string."""
        # Set variable to empty string
        os.environ["EMPTY_VAR_TEST"] = ""

        context = AgentSessionContext(config=Config())
        result = get_env(context, "EMPTY_VAR_TEST")

        assert result["success"] is True
        assert result["found"] is True
        assert result["value"] == ""
        assert result["name"] == "EMPTY_VAR_TEST"

        # Clean up
        del os.environ["EMPTY_VAR_TEST"]

    def test_get_env_with_special_chars(self):
        """Test variable with special characters in value."""
        # Set variable with special characters
        special_value = "key=abc123&token=xyz789"
        os.environ["SPECIAL_VAR_TEST"] = special_value

        context = AgentSessionContext(config=Config())
        result = get_env(context, "SPECIAL_VAR_TEST")

        assert result["success"] is True
        assert result["found"] is True
        assert result["value"] == special_value

        # Clean up
        del os.environ["SPECIAL_VAR_TEST"]

    def test_get_env_default_not_used_when_found(self):
        """Test that default is not used when variable exists."""
        os.environ["VAR_WITH_DEFAULT"] = "actual_value"

        context = AgentSessionContext(config=Config())
        result = get_env(context, "VAR_WITH_DEFAULT", default="default_value")

        assert result["success"] is True
        assert result["found"] is True
        assert result["value"] == "actual_value"  # Not the default

        # Clean up
        del os.environ["VAR_WITH_DEFAULT"]


class TestRunCmd:
    """Tests for run_cmd function."""

    def test_run_cmd_empty_command_fails(self, context):
        """Empty command returns error."""
        result = run_cmd(context, [])
        assert result["success"] is False
        assert "No command" in result["error"]

    def test_run_cmd_simple_command(self, context):
        """Simple command executes successfully."""
        with patch("subprocess.run") as mock_run:
            mock_run.return_value = MagicMock(returncode=0, stdout="output", stderr="")
            result = run_cmd(context, ["echo", "hello"])

            assert result["success"] is True
            assert result["returncode"] == 0
            mock_run.assert_called_once()
            call_args = mock_run.call_args
            assert call_args[0][0] == ["echo", "hello"]

    def test_run_cmd_with_cwd(self, context_with_tmpdir, tmp_path):
        """Command runs in specified working directory."""
        subdir = tmp_path / "project"
        subdir.mkdir()

        with patch("subprocess.run") as mock_run:
            mock_run.return_value = MagicMock(returncode=0, stdout="", stderr="")
            result = run_cmd(context_with_tmpdir, ["ls"], cwd="project")

            assert result["success"] is True
            call_args = mock_run.call_args
            assert call_args[1]["cwd"] == str(subdir)

    def test_run_cmd_cwd_not_found(self, context):
        """Non-existent cwd returns error."""
        result = run_cmd(context, ["ls"], cwd="nonexistent-dir")
        assert result["success"] is False
        assert "not found" in result["error"]

    def test_run_cmd_directory_traversal_blocked(self, context_with_tmpdir, tmp_path):
        """Directory traversal outside base_path is blocked."""
        outside_dir = tmp_path.parent / "outside"
        outside_dir.mkdir(exist_ok=True)
        result = run_cmd(context_with_tmpdir, ["ls"], cwd="../outside")
        assert result["success"] is False
        assert "must be under" in result["error"] or "not found" in result["error"]

    def test_run_cmd_with_timeout(self, context):
        """Custom timeout is passed to subprocess."""
        with patch("subprocess.run") as mock_run:
            mock_run.return_value = MagicMock(returncode=0, stdout="", stderr="")
            result = run_cmd(context, ["sleep", "1"], timeout=600)

            assert result["success"] is True
            call_args = mock_run.call_args
            assert call_args[1]["timeout"] == 600

    def test_run_cmd_timeout_expired(self, context):
        """Timeout expired returns error."""
        with patch("subprocess.run") as mock_run:
            mock_run.side_effect = subprocess.TimeoutExpired(["cmd"], 10)
            result = run_cmd(context, ["sleep", "100"], timeout=10)

            assert result["success"] is False
            assert "timed out" in result["error"]

    def test_run_cmd_command_not_found(self, context):
        """Non-existent command returns error."""
        with patch("subprocess.run") as mock_run:
            mock_run.side_effect = FileNotFoundError()
            result = run_cmd(context, ["nonexistent-command"])

            assert result["success"] is False
            assert "not found" in result["error"]

    def test_run_cmd_with_env(self, context):
        """Custom environment variables are passed."""
        with patch("subprocess.run") as mock_run:
            mock_run.return_value = MagicMock(returncode=0, stdout="", stderr="")
            result = run_cmd(context, ["env"], env={"MY_VAR": "my_value"})

            assert result["success"] is True
            call_args = mock_run.call_args
            env = call_args[1]["env"]
            assert env["MY_VAR"] == "my_value"

    def test_run_cmd_failure_returns_error(self, context):
        """Command failure returns error with details."""
        with patch("subprocess.run") as mock_run:
            mock_run.return_value = MagicMock(returncode=1, stdout="", stderr="error message")
            result = run_cmd(context, ["false"])

            assert result["success"] is False
            assert result["returncode"] == 1
            assert "error message" in result["error"]

    def test_run_cmd_captures_stdout(self, context):
        """Command stdout is captured."""
        with patch("subprocess.run") as mock_run:
            mock_run.return_value = MagicMock(returncode=0, stdout="hello world\n", stderr="")
            result = run_cmd(context, ["echo", "hello world"])

            assert result["success"] is True
            assert result["stdout"] == "hello world"

    def test_run_cmd_captures_stderr(self, context):
        """Command stderr is captured."""
        with patch("subprocess.run") as mock_run:
            mock_run.return_value = MagicMock(
                returncode=0, stdout="", stderr="warning: something\n"
            )
            result = run_cmd(context, ["some-command"])

            assert result["success"] is True
            assert result["stderr"] == "warning: something"


class TestRunCmdIntegration:
    """Integration tests for run_cmd (requires actual commands)."""

    def test_run_cmd_echo(self, context):
        """Test echo command integration."""
        result = run_cmd(context, ["echo", "hello"])
        assert result["success"] is True
        assert "hello" in result["stdout"]

    @pytest.mark.skipif(
        platform.system() == "Windows", reason="pwd returns Unix paths on Windows Git Bash"
    )
    def test_run_cmd_pwd(self, context_with_tmpdir, tmp_path):
        """Test pwd command in temp directory."""
        result = run_cmd(context_with_tmpdir, ["pwd"])
        assert result["success"] is True
        assert str(tmp_path) in result["stdout"]


class TestRunCmdRegistration:
    """Tests for run_cmd registration in FunctionManager."""

    def test_run_cmd_registered(self):
        """Test that run_cmd is registered in FunctionManager."""
        from alphaseek.functions.manager import FunctionManager

        config = Config()
        config.filesystem_base_path = "."
        context = AgentSessionContext(config=config)
        manager = FunctionManager(context)
        assert manager.has_function("run_cmd")

        info = manager.get_function_info("run_cmd")
        assert info is not None
        assert "command" in info["parameters"]["properties"]
        assert "command" in info["parameters"]["required"]
