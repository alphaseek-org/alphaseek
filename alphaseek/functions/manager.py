"""FunctionManager - Central manager for built-in functions."""

from __future__ import annotations

import json
import logging
from collections.abc import Callable
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from alphaseek.models import AgentSessionContext

logger = logging.getLogger(__name__)
MAX_FUNCTION_RESULT_DEBUG_CHARS = 2_000


def format_function_result_for_debug(
    result: Any,
    max_chars: int = MAX_FUNCTION_RESULT_DEBUG_CHARS,
) -> str:
    """Return a bounded string preview for function result debug logs."""
    try:
        text = json.dumps(result, ensure_ascii=False, default=str)
    except (TypeError, ValueError):
        text = repr(result)

    if len(text) <= max_chars:
        return text

    preview = text[:max_chars]
    omitted = len(text) - max_chars
    return f"{preview}... [truncated {omitted} chars]"


class FunctionManager:
    """Manages built-in functions for AI agents.

    Provides low-level primitives that can be used by:
    1. AI directly (via OpenAI function calling)
    2. Skills (as building blocks for workflows)

    Design Goals:
    - Simple registration and execution interface
    - Type-safe function definitions
    - Easy to extend with new functions
    - Works with OpenAI function calling API

    Example:
        >>> from alphaseek.models import AgentSessionContext
        >>> context = AgentSessionContext(config=config)
        >>> manager = FunctionManager(context)
        >>> manager.register(
        ...     name="read_fs",
        ...     description="Read a file",
        ...     parameters={"type": "object", "properties": {...}},
        ...     implementation=read_fs_func,
        ... )
        >>> result = manager.execute("read_fs", {"path": "README.md"})
        >>> print(result["content"])
    """

    def __init__(self, context: AgentSessionContext):
        """Initialize FunctionManager.

        Args:
            context: AgentSessionContext with config, session_id, and managers
        """
        self._context = context
        self.functions: dict[str, Any] = {}

        # Debug: Log context state
        logger.debug(
            f"[FUNCTION-MANAGER] Context - session_id={context.session_id}, "
            f"messages_ref={'set' if context.messages_ref else 'None'}"
        )

        # Register built-in functions (always enabled)
        self._register_builtin_functions()

    def _register_builtin_functions(self) -> None:
        """Register built-in functions.

        Includes filesystem, HTTP, environment, script, and skill functions for AI agents to use.
        """
        from alphaseek.functions.env import get_env
        from alphaseek.functions.filesystem import (
            append_file,
            create_dirs,
            delete_dirs,
            delete_file,
            read_dir,
            read_file,
            rename_fs,
            write_file,
        )
        from alphaseek.functions.http import http_delete, http_get, http_patch, http_post, http_put
        from alphaseek.functions.script import run_script
        from alphaseek.functions.skills import load_skill as load_skill_impl

        # Register filesystem functions (example primitives)
        self.register(
            name="read_file",
            description="Read contents of a file from the filesystem.",
            parameters={
                "type": "object",
                "properties": {
                    "path": {
                        "type": "string",
                        "description": "[REQUIRED] Path to the file to read (relative to workspace root)",
                    },
                    "encoding": {
                        "type": "string",
                        "description": "[OPTIONAL] File encoding (default: utf-8)",
                        "default": "utf-8",
                    },
                },
                "required": ["path"],
            },
            implementation=read_file,
        )

        self.register(
            name="read_dir",
            description="List contents of a directory from the filesystem.",
            parameters={
                "type": "object",
                "properties": {
                    "path": {
                        "type": "string",
                        "description": "[OPTIONAL] Path to the directory to list (relative to workspace root, default: '.')",
                        "default": ".",
                    },
                },
                "required": [],
            },
            implementation=read_dir,
        )

        config = self._context.get_config()
        if config and not config.filesystem_read_only:
            self.register(
                name="write_file",
                description=(
                    "Write or create a file on the filesystem (overwrites if exists). "
                    "IMPORTANT: For content >3KB, use streaming writes to avoid truncation: "
                    "write_file for first ~3KB, then append_file for each subsequent chunk."
                ),
                parameters={
                    "type": "object",
                    "properties": {
                        "path": {
                            "type": "string",
                            "description": "[REQUIRED] Path to the file to write (relative to workspace root)",
                        },
                        "content": {
                            "type": "string",
                            "description": "[REQUIRED] Content to write. Keep under 3KB; use append_file for larger content.",
                        },
                        "encoding": {
                            "type": "string",
                            "description": "[OPTIONAL] File encoding (default: utf-8)",
                            "default": "utf-8",
                        },
                        "create_dirs": {
                            "type": "boolean",
                            "description": "[OPTIONAL] Create parent directories if they don't exist (default: true)",
                            "default": True,
                        },
                    },
                    "required": ["path", "content"],
                },
                implementation=write_file,
            )

            self.register(
                name="append_file",
                description=(
                    "Append content to an existing file. "
                    "Use for streaming/chunked writes: first write_file to create, then append_file for each chunk. "
                    "Keep each chunk under 3KB to avoid truncation."
                ),
                parameters={
                    "type": "object",
                    "properties": {
                        "path": {
                            "type": "string",
                            "description": "[REQUIRED] Path to the file to append to (must already exist)",
                        },
                        "content": {
                            "type": "string",
                            "description": "[REQUIRED] Content to append. Keep under 3KB per call.",
                        },
                        "encoding": {
                            "type": "string",
                            "description": "[OPTIONAL] File encoding (default: utf-8)",
                            "default": "utf-8",
                        },
                    },
                    "required": ["path", "content"],
                },
                implementation=append_file,
            )

            self.register(
                name="delete_file",
                description=(
                    "Delete a file from the filesystem. Ignores if the file doesn't exist."
                ),
                parameters={
                    "type": "object",
                    "properties": {
                        "path": {
                            "type": "string",
                            "description": "[REQUIRED] Path to the file to delete (relative to workspace root)",
                        },
                    },
                    "required": ["path"],
                },
                implementation=delete_file,
            )

            self.register(
                name="rename_fs",
                description=(
                    "Rename or move a file or directory. "
                    "Similar to 'mv' command. Works for both files and directories."
                ),
                parameters={
                    "type": "object",
                    "properties": {
                        "src": {
                            "type": "string",
                            "description": "[REQUIRED] Source path (relative to workspace root)",
                        },
                        "dst": {
                            "type": "string",
                            "description": "[REQUIRED] Destination path (relative to workspace root)",
                        },
                    },
                    "required": ["src", "dst"],
                },
                implementation=rename_fs,
            )

            self.register(
                name="delete_dirs",
                description=(
                    "Delete a directory and all its contents recursively. "
                    "Similar to 'rm -rf' or Rust's fs::remove_dir_all(). "
                    "Ignores if the directory doesn't exist."
                ),
                parameters={
                    "type": "object",
                    "properties": {
                        "path": {
                            "type": "string",
                            "description": "[REQUIRED] Path to the directory to delete (relative to workspace root)",
                        },
                    },
                    "required": ["path"],
                },
                implementation=delete_dirs,
            )

            self.register(
                name="create_dirs",
                description=(
                    "Create all directories in the path, ignoring if they already exist. "
                    "Similar to 'mkdir -p' or Rust's fs::create_dir_all()."
                ),
                parameters={
                    "type": "object",
                    "properties": {
                        "path": {
                            "type": "string",
                            "description": "[REQUIRED] Path to the directory to create (relative to workspace root)",
                        },
                    },
                    "required": ["path"],
                },
                implementation=create_dirs,
            )
        else:
            logger.info("[FUNCTION-MANAGER] Filesystem is read-only, write_file not registered")

        # Register HTTP functions
        self.register(
            name="http_get",
            description="Make HTTP GET request to retrieve data from a URL. For authenticated APIs, use token_name parameter.",
            parameters={
                "type": "object",
                "properties": {
                    "url": {
                        "type": "string",
                        "description": "[REQUIRED] The URL to make the GET request to",
                    },
                    "headers": {
                        "type": "object",
                        "description": "[OPTIONAL] HTTP headers to include in the request",
                        "additionalProperties": {"type": "string"},
                    },
                    "timeout": {
                        "type": "integer",
                        "description": "[OPTIONAL] Request timeout in seconds (default: from config)",
                    },
                    "token_name": {
                        "type": "string",
                        "description": "[RECOMMENDED] Token name for authentication. Without this, requests to protected APIs will fail with 401 Unauthorized.",
                    },
                },
            },
            implementation=http_get,
        )

        self.register(
            name="http_post",
            description="Make HTTP POST request to send data to a URL. For authenticated APIs, use token_name parameter.",
            parameters={
                "type": "object",
                "properties": {
                    "url": {
                        "type": "string",
                        "description": "[REQUIRED] The URL to make the POST request to",
                    },
                    "headers": {
                        "type": "object",
                        "description": "[OPTIONAL] HTTP headers to include in the request",
                        "additionalProperties": {"type": "string"},
                    },
                    "body": {
                        "type": "string",
                        "description": "[OPTIONAL] Raw request body (string)",
                    },
                    "json_body": {
                        "type": "object",
                        "description": "[OPTIONAL] JSON request body (will be serialized)",
                    },
                    "timeout": {
                        "type": "integer",
                        "description": "[OPTIONAL] Request timeout in seconds (default: from config)",
                    },
                    "token_name": {
                        "type": "string",
                        "description": "[RECOMMENDED] Token name for authentication. Without this, requests to protected APIs will fail with 401 Unauthorized.",
                    },
                },
            },
            implementation=http_post,
        )

        self.register(
            name="http_put",
            description="Make HTTP PUT request to update data at a URL. For authenticated APIs, use token_name parameter.",
            parameters={
                "type": "object",
                "properties": {
                    "url": {
                        "type": "string",
                        "description": "[REQUIRED] The URL to make the PUT request to",
                    },
                    "headers": {
                        "type": "object",
                        "description": "[OPTIONAL] HTTP headers to include in the request",
                        "additionalProperties": {"type": "string"},
                    },
                    "body": {
                        "type": "string",
                        "description": "[OPTIONAL] Raw request body (string)",
                    },
                    "json_body": {
                        "type": "object",
                        "description": "[OPTIONAL] JSON request body (will be serialized)",
                    },
                    "timeout": {
                        "type": "integer",
                        "description": "[OPTIONAL] Request timeout in seconds (default: from config)",
                    },
                    "token_name": {
                        "type": "string",
                        "description": "[RECOMMENDED] Token name for authentication. Without this, requests to protected APIs will fail with 401 Unauthorized.",
                    },
                },
            },
            implementation=http_put,
        )

        self.register(
            name="http_patch",
            description="Make HTTP PATCH request to partially update data at a URL. For authenticated APIs, use token_name parameter.",
            parameters={
                "type": "object",
                "properties": {
                    "url": {
                        "type": "string",
                        "description": "[REQUIRED] The URL to make the PATCH request to",
                    },
                    "body": {
                        "type": "string",
                        "description": "[OPTIONAL] Request body as a raw string",
                    },
                    "json_body": {
                        "type": "object",
                        "description": "[OPTIONAL] Request body as JSON object (preferred for APIs)",
                    },
                    "headers": {
                        "type": "object",
                        "description": "[OPTIONAL] HTTP headers to include in the request",
                        "additionalProperties": {"type": "string"},
                    },
                    "timeout": {
                        "type": "integer",
                        "description": "[OPTIONAL] Request timeout in seconds (default: from config)",
                    },
                    "token_name": {
                        "type": "string",
                        "description": "[RECOMMENDED] Token name for authentication. Without this, requests to protected APIs will fail with 401 Unauthorized.",
                    },
                },
            },
            implementation=http_patch,
        )

        self.register(
            name="http_delete",
            description="Make HTTP DELETE request to remove data at a URL. For authenticated APIs, use token_name parameter.",
            parameters={
                "type": "object",
                "properties": {
                    "url": {
                        "type": "string",
                        "description": "[REQUIRED] The URL to make the DELETE request to",
                    },
                    "headers": {
                        "type": "object",
                        "description": "[OPTIONAL] HTTP headers to include in the request",
                        "additionalProperties": {"type": "string"},
                    },
                    "timeout": {
                        "type": "integer",
                        "description": "[OPTIONAL] Request timeout in seconds (default: from config)",
                    },
                    "token_name": {
                        "type": "string",
                        "description": "[RECOMMENDED] Token name for authentication. Without this, requests to protected APIs will fail with 401 Unauthorized.",
                    },
                },
            },
            implementation=http_delete,
        )

        self.register(
            name="get_env",
            description="Get an environment variable value. Use this to retrieve API keys, configuration values, or other environment variables.",
            parameters={
                "type": "object",
                "properties": {
                    "name": {
                        "type": "string",
                        "description": "[REQUIRED] Name of the environment variable to retrieve (e.g., 'OPENWEATHER_API_KEY', 'PATH')",
                    },
                    "default": {
                        "type": "string",
                        "description": "[OPTIONAL] Default value to return if the environment variable is not set",
                    },
                },
                "required": ["name"],
            },
            implementation=get_env,
        )

        self.register(
            name="run_script",
            description=(
                "Run Python script code through the Flame flmexec application. "
                "This executes remotely through Flame rather than invoking local subprocesses. "
                "flmexec returns stdout only; child process exit codes and stderr are not available. "
                "For dependencies, use uv script inline metadata (PEP 723): "
                "add '# /// script\\n# dependencies = [\"package\"]\\n# ///' at the top of your code."
            ),
            parameters={
                "type": "object",
                "properties": {
                    "code": {
                        "type": "string",
                        "description": "[REQUIRED] Python script source code to execute.",
                    },
                    "input": {
                        "type": "string",
                        "description": "[OPTIONAL] Text sent to the script on stdin.",
                    },
                },
                "required": ["code"],
            },
            implementation=run_script,
        )

        # Register token listing function (always available when bridge configs present)
        from alphaseek.functions.tokens import list_tokens

        self.register(
            name="list_tokens",
            description="List available authentication tokens for HTTP requests and git operations. "
            "Returns token names and descriptions only — secret values are never exposed. "
            "Use the token name with http_get/http_post/http_put/http_delete.",
            parameters={
                "type": "object",
                "properties": {},
                "required": [],
            },
            implementation=list_tokens,
        )

        # Register skill loading function (always enabled)
        # Note: skill_manager will be injected at execution time
        self.register(
            name="load_skill",
            description="Load a file from a discovered skill. Returns a Result-like dict with {'ok': bool, 'content': str | None, 'error': str | None}. Use to access SKILL.md or other skill resources (templates, examples, configs) from any discovery path.",
            parameters={
                "type": "object",
                "properties": {
                    "name": {
                        "type": "string",
                        "description": "[REQUIRED] Skill name or ID (e.g., 'python-refactoring', 'core/testing')",
                    },
                    "path": {
                        "type": "string",
                        "description": "[OPTIONAL] Relative path to file within skill directory (e.g., 'templates/class.py'). If omitted, loads SKILL.md",
                    },
                },
                "required": ["name"],
            },
            implementation=load_skill_impl,
        )

        # Register team functions (always enabled)
        from alphaseek.functions.team import assign_tasks as assign_tasks_impl
        from alphaseek.functions.team import intro_member as intro_member_impl

        self.register(
            name="intro_member",
            description="Load full introduction for a team member (includes their role specification). Returns a Result-like dict with {'ok': bool, 'content': str | None, 'error': str | None}.",
            parameters={
                "type": "object",
                "properties": {
                    "name": {
                        "type": "string",
                        "description": "[REQUIRED] Member name or ID (e.g., 'k82cn', 'alice')",
                    },
                },
                "required": ["name"],
            },
            implementation=intro_member_impl,
        )

        self.register(
            name="assign_tasks",
            description="""Assign tasks to team members for execution. Tasks run in PARALLEL on remote workers.
Returns {'ok': bool, 'results': list | None, 'error': str | None}.

**Task Format (REQUIRED for each task):**
```
TASK: [clear, specific goal]
REPO: [owner/repo-name]
ISSUE: #[issue_number]
PR: #[pr_number] (if applicable)
CONTEXT: [relevant background from issue]
EXPECTED OUTPUT: [deliverable format - usually a PR]
CONSTRAINTS: [time, scope, dependencies]
```

**⚠️ Distributed Execution (CRITICAL):**
Tasks run on **remote machines with NO shared filesystem**.
- Assignee MUST clone the repo first - always include REPO field
- Assignee MUST check for AGENTS.md after cloning
- NEVER assume files exist - each task starts fresh
- PRs are the only persistent artifact across machines

**Example (single task):**
```json
{"assignments": [{"name": "alice", "task": "TASK: Implement OAuth2..."}]}
```

**Example (parallel tasks):**
```json
{"assignments": [
  {"name": "alice", "task": "TASK: Review architecture..."},
  {"name": "bob", "task": "TASK: Write unit tests..."}
]}
```

**Results:** Each result contains {ok, name, result, error}
""",
            parameters={
                "type": "object",
                "properties": {
                    "assignments": {
                        "type": "array",
                        "description": "[REQUIRED] List of task assignments (supports 1 or more)",
                        "items": {
                            "type": "object",
                            "properties": {
                                "name": {
                                    "type": "string",
                                    "description": "Member name or ID (e.g., 'alice', 'bob')",
                                },
                                "task": {
                                    "type": "string",
                                    "description": "Task description following the format above",
                                },
                            },
                            "required": ["name", "task"],
                        },
                    },
                },
                "required": ["assignments"],
            },
            implementation=assign_tasks_impl,
        )

        # Register web functions (search and crawl)
        from alphaseek.functions.web import web_crawl, web_search

        self.register(
            name="web_search",
            description=(
                "Search the web and return page contents. Searches DuckDuckGo for relevant URLs, "
                "then crawls the top results and returns the actual page content for analysis. "
                "Each result includes title, URL, snippet, and full page content (up to 50KB)."
            ),
            parameters={
                "type": "object",
                "properties": {
                    "query": {
                        "type": "string",
                        "description": "[REQUIRED] Search query string.",
                    },
                    "max_results": {
                        "type": "integer",
                        "description": "[OPTIONAL] Maximum number of pages to crawl (default: 5, max: 10).",
                        "default": 5,
                    },
                },
                "required": ["query"],
            },
            implementation=web_search,
        )

        self.register(
            name="web_crawl",
            description=(
                "Crawl multiple URLs in parallel and return their content. "
                "Fetches up to 20 URLs concurrently using httpx. "
                "Returns status code and page content (truncated to 50KB per page) for each URL."
            ),
            parameters={
                "type": "object",
                "properties": {
                    "urls": {
                        "type": "array",
                        "items": {"type": "string"},
                        "description": "[REQUIRED] List of URLs to crawl (max 20). Must be http:// or https://.",
                    },
                },
                "required": ["urls"],
            },
            implementation=web_crawl,
        )

        # Log summary of registered functions
        logger.info(f"[FUNCTION-MANAGER] Registered {len(self.functions)} built-in function(s)")

    def register(
        self,
        name: str,
        description: str,
        parameters: dict[str, Any],
        implementation: Callable,
    ) -> None:
        """Register a function.

        Args:
            name: Function name (must be unique)
            description: Human-readable description for LLM
            parameters: JSON Schema for parameters (OpenAI format)
            implementation: Callable that executes the function.
                           Must have signature: func(context: AgentSessionContext, **kwargs) -> dict

        Raises:
            ValueError: If function name already registered
        """
        if name in self.functions:
            raise ValueError(f"Function '{name}' is already registered")

        self.functions[name] = {
            "name": name,
            "description": description,
            "parameters": parameters,
            "implementation": implementation,
        }
        logger.info(f"[FUNCTION-MANAGER] Registered function: {name}")

    def get_schemas(self, format: str = "functions") -> list[dict[str, Any]]:
        """Get function schemas for LLM API.

        Args:
            format: Schema format - "functions" (legacy) or "tools" (modern, default)

        Returns:
            List of function schemas in requested format

        Example (functions format):
            >>> schemas = manager.get_schemas(format="functions")
            >>> print(schemas[0])
            {
                "name": "read_fs",
                "description": "Read contents of a file...",
                "parameters": {"type": "object", ...}
            }

        Example (tools format):
            >>> schemas = manager.get_schemas(format="tools")
            >>> print(schemas[0])
            {
                "type": "function",
                "function": {
                    "name": "read_fs",
                    "description": "...",
                    "parameters": {...}
                }
            }
        """
        if format == "tools":
            # Modern tools format (OpenAI, Kimi, etc.)
            return [
                {
                    "type": "function",
                    "function": {
                        "name": func["name"],
                        "description": func["description"],
                        "parameters": func["parameters"],
                    },
                }
                for func in self.functions.values()
            ]
        else:
            # Legacy functions format
            return [
                {
                    "name": func["name"],
                    "description": func["description"],
                    "parameters": func["parameters"],
                }
                for func in self.functions.values()
            ]

    def execute(self, name: str, arguments: dict[str, Any]) -> dict[str, Any]:
        """Execute a function by name.

        Args:
            name: Function name (hyphens are normalized to underscores)
            arguments: Function arguments (as dict)

        Returns:
            Result dictionary with at minimum {"success": bool}.
            If success=False, includes "error" field with error message.

        Example:
            >>> result = manager.execute("read_file", {"path": "README.md"})
            >>> if result["success"]:
            ...     print(result["content"])
            ... else:
            ...     print(f"Error: {result['error']}")
        """
        # Normalize function name: some LLMs use hyphens (read-file) instead of underscores (read_file)
        normalized_name = name.replace("-", "_")
        if normalized_name not in self.functions:
            logger.error(f"[FUNCTION-MANAGER] Function not found: {name}")
            return {
                "success": False,
                "error": f"Function not found: {name}",
            }

        try:
            logger.info(f"[FUNCTION-MANAGER] Executing: {normalized_name}({arguments})")
            func = self.functions[normalized_name]["implementation"]

            # Call function with context and arguments
            result = func(self._context, **arguments)

            if logger.isEnabledFor(logging.DEBUG):
                logger.debug(
                    "[FUNCTION-MANAGER] Result: %s",
                    format_function_result_for_debug(result),
                )
            return result

        except TypeError as e:
            # Provide clearer error message for missing required arguments
            error_str = str(e)
            if "missing" in error_str and "required" in error_str:
                # Extract function schema to show required parameters
                func_info = self.functions[normalized_name]
                required = func_info["parameters"].get("required", [])
                provided = list(arguments.keys())
                missing = [r for r in required if r not in provided]
                error_msg = (
                    f"Function '{normalized_name}' missing required argument(s): {missing}. "
                    f"Provided: {provided}. Required: {required}."
                )
            else:
                error_msg = f"Error executing function '{normalized_name}': {error_str}"
            logger.error(f"[FUNCTION-MANAGER] {error_msg}")
            return {
                "success": False,
                "error": error_msg,
            }

        except Exception as e:
            error_msg = f"Error executing function '{normalized_name}': {str(e)}"
            logger.error(f"[FUNCTION-MANAGER] {error_msg}", exc_info=True)
            return {
                "success": False,
                "error": error_msg,
            }

    def list_functions(self) -> list[str]:
        """List all registered function names.

        Returns:
            List of function names

        Example:
            >>> manager.list_functions()
            ['read_file', 'write_file']
        """
        return list(self.functions.keys())

    def has_function(self, name: str) -> bool:
        """Check if function exists.

        Args:
            name: Function name (hyphens are normalized to underscores)

        Returns:
            True if function is registered

        Example:
            >>> if manager.has_function("read_fs"):
            ...     result = manager.execute("read_fs", {...})
        """
        normalized_name = name.replace("-", "_")
        return normalized_name in self.functions

    def get_function_info(self, name: str) -> dict[str, Any] | None:
        """Get information about a function.

        Args:
            name: Function name (hyphens are normalized to underscores)

        Returns:
            Function info dict with name, description, parameters, or None if not found

        Example:
            >>> info = manager.get_function_info("read_fs")
            >>> print(info["description"])
            "Read contents of a file from the filesystem"
        """
        normalized_name = name.replace("-", "_")
        if normalized_name not in self.functions:
            return None

        func = self.functions[normalized_name]
        return {
            "name": func["name"],
            "description": func["description"],
            "parameters": func["parameters"],
        }
