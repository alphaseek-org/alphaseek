"""Tests for token functions and TokenConfig."""

import os
import tempfile

import pytest

from alphaseek.config import Config
from alphaseek.functions.tokens import (
    TokenConfig,
    cleanup_askpass_script,
    create_git_askpass_script,
    extract_tokens_from_bridge_configs,
    list_tokens,
    resolve_token,
)
from alphaseek.models import AgentSessionContext


@pytest.fixture
def context():
    """Create test context with configuration."""
    config = Config()
    return AgentSessionContext(config=config)


@pytest.fixture
def context_with_tokens():
    """Create test context with token registry."""
    config = Config()
    config._token_registry = {
        "github": TokenConfig(
            name="github",
            description="GitHub API token",
            value="ghp_secret123",
            auth_type="bearer",
        ),
        "gitea": TokenConfig(
            name="gitea",
            description="Gitea API token",
            value="gitea_secret456",
            auth_type="token",
        ),
    }
    return AgentSessionContext(config=config)


class TestTokenConfig:
    """Test cases for TokenConfig dataclass."""

    def test_to_safe_dict(self):
        """Test that to_safe_dict excludes secret value."""
        token = TokenConfig(
            name="test",
            description="Test token",
            value="secret_value",
            auth_type="bearer",
        )
        safe = token.to_safe_dict()

        assert safe["name"] == "test"
        assert safe["description"] == "Test token"
        assert "value" not in safe
        assert "secret" not in str(safe)

    def test_apply_to_request_bearer(self):
        """Test Bearer token injection."""
        token = TokenConfig(
            name="test",
            description="Test",
            value="my_token",
            auth_type="bearer",
        )
        headers, url = token.apply_to_request({}, "https://api.example.com")

        assert headers["Authorization"] == "Bearer my_token"
        assert url == "https://api.example.com"

    def test_apply_to_request_token(self):
        """Test token auth injection."""
        token = TokenConfig(
            name="test",
            description="Test",
            value="my_token",
            auth_type="token",
        )
        headers, url = token.apply_to_request(None, "https://api.example.com")

        assert headers["Authorization"] == "token my_token"

    def test_apply_to_request_header(self):
        """Test custom header injection."""
        token = TokenConfig(
            name="test",
            description="Test",
            value="my_key",
            auth_type="header",
            header_name="X-API-Key",
        )
        headers, url = token.apply_to_request({}, "https://api.example.com")

        assert headers["X-API-Key"] == "my_key"

    def test_apply_to_request_header_without_name(self):
        """Test header injection without header_name is no-op."""
        token = TokenConfig(
            name="test",
            description="Test",
            value="my_key",
            auth_type="header",
            header_name=None,
        )
        headers, url = token.apply_to_request({}, "https://api.example.com")

        assert "X-API-Key" not in headers
        assert len(headers) == 0

    def test_apply_to_request_query(self):
        """Test query parameter injection."""
        token = TokenConfig(
            name="test",
            description="Test",
            value="my_key",
            auth_type="query",
            query_param="api_key",
        )
        headers, url = token.apply_to_request({}, "https://api.example.com")

        assert url == "https://api.example.com?api_key=my_key"
        assert len(headers) == 0

    def test_apply_to_request_query_with_existing_params(self):
        """Test query parameter injection with existing params."""
        token = TokenConfig(
            name="test",
            description="Test",
            value="my_key",
            auth_type="query",
            query_param="api_key",
        )
        headers, url = token.apply_to_request({}, "https://api.example.com?foo=bar")

        assert url == "https://api.example.com?foo=bar&api_key=my_key"

    def test_apply_to_request_query_without_param_name(self):
        """Test query injection without query_param is no-op."""
        token = TokenConfig(
            name="test",
            description="Test",
            value="my_key",
            auth_type="query",
            query_param=None,
        )
        headers, url = token.apply_to_request({}, "https://api.example.com")

        assert url == "https://api.example.com"

    def test_apply_to_env(self):
        """Test environment variable injection."""
        token = TokenConfig(
            name="test",
            description="Test",
            value="secret123",
            auth_type="bearer",
            cli_env_vars={"GITHUB_TOKEN": "{value}", "GH_TOKEN": "{value}"},
        )
        env = token.apply_to_env({"PATH": "/usr/bin"})

        assert env["PATH"] == "/usr/bin"
        assert env["GITHUB_TOKEN"] == "secret123"
        assert env["GH_TOKEN"] == "secret123"

    def test_apply_to_env_empty(self):
        """Test apply_to_env with no cli_env_vars."""
        token = TokenConfig(
            name="test",
            description="Test",
            value="secret",
            auth_type="bearer",
        )
        env = token.apply_to_env(None)

        assert env == {}

    def test_apply_to_env_none_input(self):
        """Test apply_to_env with None input."""
        token = TokenConfig(
            name="test",
            description="Test",
            value="secret",
            auth_type="bearer",
            cli_env_vars={"TEST": "{value}"},
        )
        env = token.apply_to_env(None)

        assert env["TEST"] == "secret"


class TestGitAskpass:
    """Test cases for git askpass script functions."""

    def test_create_git_askpass_script(self):
        """Test creating askpass script."""
        path = create_git_askpass_script("x-access-token", "my_secret")

        assert os.path.exists(path)
        assert os.access(path, os.X_OK)  # Is executable

        with open(path) as f:
            content = f.read()
        assert "x-access-token" in content
        assert "my_secret" in content

        # Clean up
        os.unlink(path)

    def test_cleanup_askpass_script(self):
        """Test cleaning up askpass script."""
        # Create a temp file
        fd, path = tempfile.mkstemp()
        os.close(fd)
        assert os.path.exists(path)

        cleanup_askpass_script(path)

        assert not os.path.exists(path)

    def test_cleanup_askpass_script_nonexistent(self):
        """Test cleanup with non-existent file doesn't error."""
        cleanup_askpass_script("/nonexistent/path/to/script.sh")
        # Should not raise

    def test_cleanup_askpass_script_empty_path(self):
        """Test cleanup with empty path."""
        cleanup_askpass_script("")
        # Should not raise


class TestExtractTokensFromBridgeConfigs:
    """Test cases for extract_tokens_from_bridge_configs."""

    def test_extract_gitea_token(self):
        """Test extracting Gitea token from bridge config."""
        configs = [
            {
                "bridge_type": "gitea",
                "gitea_token": "gitea_secret_token",
                "gitea_repo": "owner/repo",
                "gitea_username": "oauth2",
            }
        ]
        tokens = extract_tokens_from_bridge_configs(configs)

        assert "gitea" in tokens
        assert tokens["gitea"].name == "gitea"
        assert tokens["gitea"].value == "gitea_secret_token"
        assert tokens["gitea"].auth_type == "token"
        assert tokens["gitea"].cli_git_auth is True
        assert tokens["gitea"].cli_git_username == "oauth2"

    def test_extract_github_token(self):
        """Test extracting GitHub token from bridge config."""
        configs = [
            {
                "bridge_type": "github",
                "github_token": "ghp_secret_token",
                "github_repo": "owner/repo",
            }
        ]
        tokens = extract_tokens_from_bridge_configs(configs)

        assert "github" in tokens
        assert tokens["github"].name == "github"
        assert tokens["github"].value == "ghp_secret_token"
        assert tokens["github"].auth_type == "bearer"
        assert tokens["github"].cli_git_auth is True

    def test_extract_multiple_tokens(self):
        """Test extracting multiple tokens."""
        configs = [
            {
                "bridge_type": "gitea",
                "gitea_token": "gitea_token",
                "gitea_repo": "org/repo1",
            },
            {
                "bridge_type": "github",
                "github_token": "ghp_token",
                "github_repo": "org/repo2",
            },
        ]
        tokens = extract_tokens_from_bridge_configs(configs)

        assert len(tokens) == 2
        assert "gitea" in tokens
        assert "github" in tokens

    def test_extract_no_token(self):
        """Test extracting from config without token."""
        configs = [
            {
                "bridge_type": "gitea",
                "gitea_repo": "owner/repo",
                # No gitea_token
            }
        ]
        tokens = extract_tokens_from_bridge_configs(configs)

        assert len(tokens) == 0

    def test_extract_unknown_bridge_type(self):
        """Test extracting from unknown bridge type."""
        configs = [
            {
                "bridge_type": "unknown",
                "some_token": "secret",
            }
        ]
        tokens = extract_tokens_from_bridge_configs(configs)

        assert len(tokens) == 0

    def test_extract_empty_configs(self):
        """Test with empty config list."""
        tokens = extract_tokens_from_bridge_configs([])
        assert len(tokens) == 0


class TestResolveToken:
    """Test cases for resolve_token."""

    def test_resolve_existing_token(self, context_with_tokens):
        """Test resolving an existing token."""
        token = resolve_token(context_with_tokens, "github")

        assert token is not None
        assert token.name == "github"
        assert token.value == "ghp_secret123"

    def test_resolve_nonexistent_token(self, context_with_tokens):
        """Test resolving a non-existent token."""
        token = resolve_token(context_with_tokens, "nonexistent")

        assert token is None

    def test_resolve_none_token_name(self, context_with_tokens):
        """Test resolving with None token name."""
        token = resolve_token(context_with_tokens, None)

        assert token is None

    def test_resolve_no_registry(self, context):
        """Test resolving when no registry exists."""
        token = resolve_token(context, "github")

        assert token is None


class TestListTokens:
    """Test cases for list_tokens function."""

    async def test_list_tokens_with_registry(self, context_with_tokens):
        """Test listing tokens when registry has tokens."""
        result = await list_tokens(context_with_tokens)

        assert result["success"] is True
        assert len(result["tokens"]) == 2

        names = [t["name"] for t in result["tokens"]]
        assert "github" in names
        assert "gitea" in names

        # Verify no secrets exposed
        for token in result["tokens"]:
            assert "value" not in token
            assert "ghp_secret" not in str(token)

    async def test_list_tokens_empty_registry(self, context):
        """Test listing tokens with empty registry."""
        result = await list_tokens(context)

        assert result["success"] is True
        assert len(result["tokens"]) == 0
