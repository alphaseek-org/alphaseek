"""Token registry for authenticated HTTP requests and CLI commands.

This module provides a centralized token management system that enables secure,
automatic authentication for HTTP requests and CLI commands (like git) in
distributed Alphaseek agents.

Key features:
- Token values never exposed to LLM (only names and descriptions)
- Support for HTTP auth (Bearer, token, header, query)
- Support for git HTTPS auth via GIT_ASKPASS mechanism
- Automatic extraction from bridge configurations
"""

from __future__ import annotations

import logging
import os
import stat
import tempfile
from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from alphaseek.models import AgentSessionContext
logger = logging.getLogger(__name__)


@dataclass
class TokenConfig:
    """Configuration for an authentication token.

    Supports HTTP authentication (headers, query params), CLI environment
    variables, and git HTTPS authentication via GIT_ASKPASS.

    Attributes:
        name: Unique identifier (e.g., "gitea", "github")
        description: Human-readable description for LLM discovery
        value: The actual secret (never exposed to LLM)
        auth_type: How to inject the token for HTTP ("bearer", "token", "header", "query")
        header_name: For auth_type="header", the header name (e.g., "X-API-Key")
        query_param: For auth_type="query", the param name (e.g., "api_key")
        cli_env_vars: Environment variables to set for CLI commands.
                     Keys are env var names, values use "{value}" as placeholder.
                     Example: {"GITHUB_TOKEN": "{value}"}
        cli_git_auth: Enable GIT_ASKPASS authentication for git commands.
        cli_git_username: Username for git HTTPS auth (default: "x-access-token").
                         Common values: "x-access-token" (GitHub), "oauth2" (GitLab/Gitea).
    """

    name: str
    description: str
    value: str
    auth_type: str  # "bearer" | "token" | "header" | "query"
    header_name: str | None = None
    query_param: str | None = None
    cli_env_vars: dict[str, str] = field(default_factory=dict)
    cli_git_auth: bool = False
    cli_git_username: str = "x-access-token"

    def to_safe_dict(self) -> dict[str, str]:
        """Return dict safe for LLM exposure (no secret value)."""
        return {
            "name": self.name,
            "description": self.description,
        }

    def apply_to_request(
        self,
        headers: dict[str, str] | None,
        url: str,
    ) -> tuple[dict[str, str], str]:
        """Inject authentication into HTTP request headers/URL.

        Args:
            headers: Existing request headers (will be copied, not mutated)
            url: Request URL

        Returns:
            Tuple of (updated_headers, updated_url)
        """
        headers = dict(headers or {})

        if self.auth_type == "bearer":
            headers["Authorization"] = f"Bearer {self.value}"
        elif self.auth_type == "token":
            headers["Authorization"] = f"token {self.value}"
        elif self.auth_type == "header":
            if self.header_name:
                headers[self.header_name] = self.value
        elif self.auth_type == "query" and self.query_param:
            separator = "&" if "?" in url else "?"
            url = f"{url}{separator}{self.query_param}={self.value}"

        return headers, url

    def apply_to_env(
        self,
        env: dict[str, str] | None,
    ) -> dict[str, str]:
        """Inject authentication into CLI environment variables.

        Args:
            env: Existing environment variables (will be copied, not mutated)

        Returns:
            Updated environment dictionary with token vars injected
        """
        env = dict(env or {})

        if self.cli_env_vars:
            for var_name, var_template in self.cli_env_vars.items():
                env[var_name] = var_template.replace("{value}", self.value)

        return env


def create_git_askpass_script(username: str, token: str) -> str:
    """Create temporary GIT_ASKPASS script for git HTTPS authentication.

    Git calls this script with a prompt like "Username for 'https://github.com':"
    or "Password for 'https://...':\" and expects the credential on stdout.

    Args:
        username: Git username (e.g., "x-access-token" for GitHub)
        token: Authentication token/password

    Returns:
        Path to the temporary executable script
    """
    script_content = f'''#!/bin/sh
case "$1" in
  *Username*) echo "{username}" ;;
  *Password*) echo "{token}" ;;
  *) echo "{token}" ;;
esac
'''

    fd, path = tempfile.mkstemp(prefix="git_askpass_", suffix=".sh")
    with os.fdopen(fd, "w") as f:
        f.write(script_content)

    os.chmod(path, stat.S_IRWXU)

    logger.debug(f"[tokens] Created GIT_ASKPASS script: {path}")
    return path


def cleanup_askpass_script(path: str) -> None:
    """Delete temporary GIT_ASKPASS script.

    Args:
        path: Path to the askpass script to delete
    """
    if path and os.path.exists(path):
        try:
            os.unlink(path)
            logger.debug(f"[tokens] Deleted GIT_ASKPASS script: {path}")
        except OSError as e:
            logger.warning(f"[tokens] Failed to delete askpass script: {e}")


def extract_tokens_from_bridge_configs(
    bridge_configs: list[dict[str, Any]],
) -> dict[str, TokenConfig]:
    """Extract tokens from bridge configurations.

    Args:
        bridge_configs: List of bridge config dictionaries

    Returns:
        Dictionary mapping token name to TokenConfig
    """
    tokens: dict[str, TokenConfig] = {}

    for cfg in bridge_configs:
        bridge_type = cfg.get("bridge_type")

        if bridge_type == "gitea":
            token_value = cfg.get("gitea_token")
            if token_value:
                repo = cfg.get("gitea_repo", "unknown repo")
                username = cfg.get("gitea_username", "oauth2")
                tokens["gitea"] = TokenConfig(
                    name="gitea",
                    description=f"Gitea API and git for {repo}",
                    value=token_value,
                    auth_type="token",
                    cli_env_vars={
                        "GITEA_TOKEN": "{value}",
                    },
                    cli_git_auth=True,
                    cli_git_username=username,
                )
                logger.debug(f"[tokens] Extracted gitea token for {repo}")

        elif bridge_type == "github":
            token_value = cfg.get("github_token")
            if token_value:
                repo = cfg.get("github_repo", "unknown repo")
                tokens["github"] = TokenConfig(
                    name="github",
                    description=f"GitHub API and git for {repo}",
                    value=token_value,
                    auth_type="bearer",
                    cli_env_vars={
                        "GITHUB_TOKEN": "{value}",
                    },
                    cli_git_auth=True,
                    cli_git_username="x-access-token",
                )
                logger.debug(f"[tokens] Extracted github token for {repo}")

        # Add more bridge types as needed

    logger.info(f"[tokens] Extracted {len(tokens)} token(s) from bridge configs")
    return tokens


def resolve_token(context: AgentSessionContext, token_name: str | None) -> TokenConfig | None:
    """Resolve token name to TokenConfig.

    Args:
        config: Alphaseek configuration (contains token registry)
        token_name: Name of the token to resolve

    Returns:
        TokenConfig if found, None otherwise
    """
    if not token_name:
        return None

    config = context.get_config()
    token_registry: dict[str, TokenConfig] = (
        getattr(config, "_token_registry", {}) if config else {}
    )
    return token_registry.get(token_name)


async def list_tokens(context: AgentSessionContext) -> dict[str, Any]:
    """List available authentication tokens.

    Returns token names and descriptions only — secret values are never exposed.
    Use the token name with HTTP API tools such as http_post/http_put/http_delete.

    Args:
        context: AgentSessionContext with config (contains token registry)

    Returns:
        {
            "success": True,
            "tokens": [{"name": str, "description": str}, ...]
        }

    Example:
        >>> result = list_tokens(context)
        >>> for token in result["tokens"]:
        ...     print(f"{token['name']}: {token['description']}")
        gitea: Gitea API and git for owner/repo
        github: GitHub API and git for owner/repo
    """
    config = context.get_config()
    token_registry: dict[str, TokenConfig] = (
        getattr(config, "_token_registry", {}) if config else {}
    )

    tokens_list = [token.to_safe_dict() for token in token_registry.values()]

    logger.info(f"[tokens] Listed {len(tokens_list)} available token(s)")

    return {
        "success": True,
        "tokens": tokens_list,
    }
