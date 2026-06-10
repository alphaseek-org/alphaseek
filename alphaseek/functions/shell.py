"""Shell functions for environment and system operations."""

from __future__ import annotations

import logging
import os
import subprocess
from pathlib import Path
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from alphaseek.models import AgentSessionContext
logger = logging.getLogger(__name__)


def get_env(
    context: AgentSessionContext,
    name: str,
    default: str | None = None,
) -> dict[str, Any]:
    """Get an environment variable value.

    Args:
        config: Configuration object
        name: Name of the environment variable
        default: Optional default value if variable is not set

    Returns:
        Result dictionary:
        - success: bool
        - name: str (variable name)
        - value: str | None (variable value, if success)
        - found: bool (whether variable exists, if success)
        - error: str (error message, if not success)

    Example:
        >>> # Get API key from environment
        >>> result = get_env(config, "OPENWEATHER_API_KEY")
        >>> if result["success"] and result["found"]:
        ...     api_key = result["value"]
        ...     print(f"API key: {api_key}")
        ... else:
        ...     print("API key not found")
        >>>
        >>> # Get with default value
        >>> result = get_env(config, "LOG_LEVEL", default="INFO")
        >>> log_level = result["value"]  # Will be "INFO" if not set
    """
    try:
        logger.debug(f"[get_env] Getting environment variable: {name}")

        # Get environment variable
        value = os.getenv(name)

        if value is not None:
            logger.info(f"[get_env] Found environment variable: {name}")
            return {
                "success": True,
                "name": name,
                "value": value,
                "found": True,
            }
        elif default is not None:
            logger.info(f"[get_env] Environment variable not found, using default: {name}")
            return {
                "success": True,
                "name": name,
                "value": default,
                "found": False,
            }
        else:
            logger.info(f"[get_env] Environment variable not found: {name}")
            return {
                "success": True,
                "name": name,
                "value": None,
                "found": False,
            }

    except Exception as e:
        error = f"Failed to get environment variable: {e}"
        logger.error(f"[get_env] {error}", exc_info=True)
        return {
            "success": False,
            "error": error,
        }


def run_cmd(
    context: AgentSessionContext,
    command: list[str],
    cwd: str | None = None,
    timeout: int = 600,
    env: dict[str, str] | None = None,
    token_name: str | None = None,
) -> dict[str, Any]:
    """Run a shell command with optional token-based authentication.

    For git commands, use token_name to enable GIT_ASKPASS authentication.

    Args:
        config: Alphaseek configuration
        command: Command to run as a list of strings.
        cwd: Working directory relative to filesystem_base_path.
        timeout: Command timeout in seconds (default: 300)
        env: Additional environment variables to merge.
        token_name: If provided, inject token auth (env vars + GIT_ASKPASS for git).

    Returns:
        Dict with execution results:
        - success: bool
        - stdout: str (command output)
        - stderr: str (error output)
        - returncode: int (exit code)
        - error: str (error message if not success)

    Example:
        >>> result = run_cmd(config, ["ls", "-la"])
        >>> result = run_cmd(config, ["git", "push"], token_name="github")
    """
    if not command:
        return {
            "success": False,
            "error": "No command specified. Provide command as a list like ['ls', '-la']",
        }

    cmd_str = " ".join(command)
    logger.debug(f"[run_cmd] Running: {cmd_str}")

    # Get base path from config and resolve to absolute path
    config = context.get_config()
    base_path = Path(config.filesystem_base_path).resolve() if config else Path.cwd()

    # Determine working directory
    work_dir = base_path / cwd if cwd else base_path

    # Check if working directory exists
    if not work_dir.exists():
        error = f"Working directory not found: {cwd or base_path}"
        logger.error(f"[run_cmd] {error}")
        return {
            "success": False,
            "error": error,
        }

    # Security: validate work_dir is under base_path
    try:
        work_dir.resolve().relative_to(base_path)
    except ValueError:
        error = f"Working directory must be under {base_path}"
        logger.error(f"[run_cmd] {error}")
        return {
            "success": False,
            "error": error,
        }

    askpass_script = None
    env = dict(env or {})

    try:
        # Apply token authentication if specified
        if token_name:
            from alphaseek.functions.tokens import (
                create_git_askpass_script,
                resolve_token,
            )

            token = resolve_token(context, token_name)
            if not token:
                available = list(getattr(config, "_token_registry", {}).keys()) if config else []
                return {
                    "success": False,
                    "error": f"Token '{token_name}' not found. Available: {available}. "
                    f"Use list_tokens() to see available tokens.",
                }

            env = token.apply_to_env(env)
            if token.cli_git_auth:
                askpass_script = create_git_askpass_script(
                    token.cli_git_username,
                    token.value,
                )
                env["GIT_ASKPASS"] = askpass_script
                env["GIT_TERMINAL_PROMPT"] = "0"
                logger.debug(f"[run_cmd] Applied GIT_ASKPASS for token '{token_name}'")

        # Prepare environment (merge with system env)
        run_env = os.environ.copy()
        run_env.update(env)

        # Execute command
        result = subprocess.run(
            command,
            capture_output=True,
            text=True,
            timeout=timeout,
            cwd=str(work_dir),
            env=run_env,
        )

        stdout = result.stdout.strip() if result.stdout else ""
        stderr = result.stderr.strip() if result.stderr else ""

        if result.returncode == 0:
            logger.info(f"[run_cmd] Command succeeded: {command[0]}")
            return {
                "success": True,
                "stdout": stdout,
                "stderr": stderr,
                "returncode": 0,
            }
        else:
            error_msg = stderr or stdout or f"Command failed: {cmd_str}"
            logger.warning(f"[run_cmd] Command failed: {error_msg}")
            return {
                "success": False,
                "stdout": stdout,
                "stderr": stderr,
                "returncode": result.returncode,
                "error": error_msg,
            }

    except FileNotFoundError:
        error = f"Command not found: {command[0]}. Please ensure it's installed and in PATH."
        logger.error(f"[run_cmd] {error}")
        return {
            "success": False,
            "error": error,
        }
    except subprocess.TimeoutExpired:
        error = f"Command timed out after {timeout} seconds"
        logger.error(f"[run_cmd] {error}")
        return {
            "success": False,
            "error": error,
        }
    except Exception as e:
        error = f"Failed to run command: {str(e)}"
        logger.error(f"[run_cmd] {error}", exc_info=True)
        return {
            "success": False,
            "error": error,
        }
    finally:
        # Cleanup: delete temporary askpass script
        if askpass_script:
            from alphaseek.functions.tokens import cleanup_askpass_script

            cleanup_askpass_script(askpass_script)
