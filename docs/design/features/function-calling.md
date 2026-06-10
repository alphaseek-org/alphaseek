# Function Calling in Alphaseek — Consolidated Guide

This document consolidates the function calling design for Alphaseek into a single, authoritative reference.

---

## Overview

- Alphaseek provides universal function calling through a pluggable FunctionManager.
- **15 built-in functions** across 6 categories: filesystem, HTTP, shell, GitHub, skills, and team.
- Providers (OpenAI, Kimi, Custom) consume function schemas and execute functions through a unified interface.
- The system is secure, configurable, and easily extensible.

**High-level workflow:**

1. On startup, FunctionManager registers built-in functions with JSON/OpenAI schemas.
2. Provider receives function schemas and may request function calls.
3. When a function call is requested, FunctionManager executes it and returns the result.
4. The provider relays the result back to the LLM for final user-visible output.

---

## Architecture

Illustrative system view (simplified):

```
User  →  AgentManager  →  Provider  →  OpenAI (or other)  
                             ↑                    ↓
                   FunctionManager  ←  Skills (optional)
```

Key relationships:
- FunctionManager exposes core primitives and a stable interface for registration and execution.
- Providers embed hooks to obtain function schemas and to execute functions via FunctionManager.
- Skills (when enabled) can also call functions via the same FunctionManager.

Core components include:
- FunctionManager: registry, schema provisioning, and execution.
- Built-in function modules (e.g., filesystem, HTTP, shell).
- Provider adapters (OpenAI, Kimi, DeepSeek, Custom) capable of consuming function schemas
  and handling tool/function call responses.

---

## FunctionManager design and interface

Provided in the initial design rounds and refined for universal support. The core interface (simplified) is:

```python
class FunctionManager:
    def __init__(self, config: Config): ...

    def register(
        self,
        name: str,
        description: str,
        parameters: dict[str, object],
        implementation: callable,
    ) -> None:
        """Register a new function with its schema and implementation."""

    def execute(self, name: str, arguments: dict[str, object]) -> dict[str, object]:
        """Execute a registered function and return a result dictionary."""

    def get_schemas(self, format: str = "functions") -> list[dict[str, object]]:
        """Return registered function schemas in OpenAI format or tooling format."""

    def list_functions(self) -> list[str]:
        """Return a list of all registered function names."""

    def has_function(self, name: str) -> bool:
        """Check if a function is registered."""

    def get_function_info(self, name: str) -> dict[str, object] | None:
        """Return metadata for a registered function or None."""
```

Notes:
- Function implementations follow a standard signature, for example:
  ```python
  def function_impl(config: Config, **kwargs) -> dict[str, object]:
      """Return a dict with at least 'success': True/False."""
  ```
- The manager supports multiple function categories (filesystem, HTTP, shell, etc.).
- The default OpenAI schemas are compatible with the OpenAI function calling API; the
  optional tooling format ("tools" / delta.tool_calls) is supported for modern providers.

---

## Built-in Functions

### Summary Table

| Category | Function | Description | Conditional |
|----------|----------|-------------|-------------|
| **Filesystem** | `read_file` | Read file contents | No |
| | `read_dir` | List directory contents | No |
| | `write_file` | Write/create file | Only if `filesystem_read_only=False` |
| **HTTP** | `http_get` | HTTP GET request | No |
| | `http_post` | HTTP POST request | No |
| | `http_put` | HTTP PUT request | No |
| | `http_delete` | HTTP DELETE request | No |
| **Shell** | `get_env` | Get environment variable | No |
| **GitHub** | `github_list_comments` | List issue/PR comments | No |
| | `github_get_comments` | Alias for list_comments | No |
| | `github_post_comment` | Post comment to issue/PR | No |
| | `github_clone` | Clone repository | No |
| | `github_create_pr` | Create pull request | No |
| **Skills** | `load_skill` | Load skill file | Only if `skills_enabled=True` |
| **Team** | `intro_member` | Load team member intro | Only if `team_enabled=True` |
| | `assign_task` | Assign task to member | Only if `team_enabled=True` |

**Total: 16 functions** (13 always available, 3 conditional)

### Filesystem Functions

```python
read_file(path: str, encoding: str = "utf-8") -> dict
# Returns: {"success": True, "path": str, "content": str, "size": int}

read_dir(path: str = ".") -> dict
# Returns: {"success": True, "path": str, "entries": list[dict], "count": int}
# Each entry: {"name": str, "type": "file"|"directory", "size": int (files only)}

write_file(path: str, content: str, encoding: str = "utf-8", create_dirs: bool = True) -> dict
# Returns: {"success": True, "path": str, "size": int}
```

### HTTP Functions

```python
http_get(url: str, headers: dict = None, timeout: int = None) -> dict
http_post(url: str, headers: dict = None, body: str = None, json_body: dict = None, timeout: int = None) -> dict
http_put(url: str, headers: dict = None, body: str = None, json_body: dict = None, timeout: int = None) -> dict
http_delete(url: str, headers: dict = None, timeout: int = None) -> dict
# Returns: {"success": True, "status_code": int, "headers": dict, "body": str|dict, "body_type": str}
```

### Shell Functions

```python
get_env(name: str, default: str = None) -> dict
# Returns: {"success": True, "name": str, "value": str|None}
```

### GitHub Functions

```python
github_list_comments(issue_number: int) -> dict
# Returns: {"success": True, "issue_number": int, "comments": list}

github_post_comment(issue_number: int, body: str) -> dict
# Returns: {"success": True, "issue_number": int, "comment_id": int}

github_clone(repo: str, target_dir: str = None) -> dict
# repo: "owner/repo" or full GitHub URL
# Returns: {"success": True, "repo": str, "path": str}
# ⚠️ DISTRIBUTED WARNING: Clones to LOCAL filesystem only.
#    Remote agents (Flame) cannot access files cloned by parent agent.
#    See "Distributed Execution Considerations" section below.

github_create_pr(title: str, body: str, head: str, base: str = "main", issue: int = None, draft: bool = False) -> dict
# Returns: {"success": True, "pr_number": int, "url": str}
```

> **Note:** GitHub functions use `github_repo` and `github_token` from `[[bridge.github]]` config.

### Skills Functions (conditional)

```python
load_skill(name: str, path: str = None) -> dict
# name: Skill ID (e.g., "weather", "python-refactoring")
# path: Optional relative path within skill (e.g., "templates/class.py"). Defaults to SKILL.md
# Returns: {"ok": True, "content": str} or {"ok": False, "error": str}
```

### Team Functions (conditional)

```python
intro_member(name: str) -> dict
# Returns: {"ok": True, "content": str} — full member introduction with role spec

assign_task(ssn: str, name: str, task: str) -> dict
# ssn: Session ID for tracking
# name: Member name/ID
# task: Task description
# Returns: {"ok": True, "result": str}
```

---

## Configuration

All configuration is via `~/.alphaseek/config.toml` or environment variables.

### Config Fields

```python
# Master toggle
builtin_functions_enabled: bool = True

# Filesystem
filesystem_base_path: Path = Path.cwd()
filesystem_allowed_paths: list[Path] = [Path.cwd()]
filesystem_read_only: bool = False

# HTTP
http_allowed_domains: list[str] = []  # Empty = allow all
http_timeout: int = 30

# Skills (affects load_skill)
skills_enabled: bool = True

# Team (affects intro_member, assign_task)
team_enabled: bool = True
```

### TOML Example

```toml
[functions]
enabled = true

[functions.filesystem]
base_path = "~/"
allowed_paths = ["~/", "./"]
read_only = false

[functions.http]
allowed_domains = ["*.example.com", "api.github.com"]
timeout = 30
```

### Environment Variables

```bash
ALPHASEEK_FUNCTIONS_ENABLED=true
ALPHASEEK_FILESYSTEM_BASE_PATH=/path/to/workspace
ALPHASEEK_FILESYSTEM_READ_ONLY=false
ALPHASEEK_HTTP_TIMEOUT=30
```

---

## Security considerations

- Path validation ensures no directory traversal and enforces allowed_paths.
- Read-only mode prevents unintended file writes.
- HTTP: only http/https URLs are allowed; optional domain whitelisting enforces trust boundaries.
- Sensitive data (API keys) must not be exposed in function outputs.

---

## Usage examples

Basic registration and execution:
```python
from alphaseek.config import Config
from alphaseek.functions.manager import FunctionManager

config = Config.load()
fm = FunctionManager(config)

# Register read_file and get schemas for OpenAI format
fm.register(
    name="read_file",
    description="Read contents of a file from the filesystem",
    parameters={
        "type": "object",
        "properties": {"path": {"type": "string", "description": "Path to the file to read"}},
        "required": ["path"],
    },
    implementation=read_file,  # assume imported
)

schemas = fm.get_schemas()
print(schemas[0])

# Execute a function directly
result = fm.execute("read_file", {"path": "README.md"})
print(result)
```

Using tooling format for providers (OpenAI, DeepSeek, etc.):
```python
tools = fm.get_schemas(format="tools")
print(tools[0])
```

Note: Providers will construct API calls using either the OpenAI "functions" schema or the modern
"tools" format, depending on provider capabilities and system prompt design.

---

## Testing guidance

- Unit tests for FunctionManager core API: registration, execution, schema generation, and error handling.
- Tests for filesystem functions: path validation, read-only mode, encoding handling.
- Provider integration tests should mock external calls and exercise function execution paths
  (e.g., simulate OpenAI function_call / tools usage and verify function results are returned).
- End-to-end tests should cover the full loop: model decides to call a function, function executes,
  result is returned to the model, and final output is produced.

Guideline: mock external APIs; test in isolation where possible.

---

## Provider integration

- AgentManager creates a FunctionManager and wires it into the provider upon initialization.
- OpenAI provider (and other providers supporting function calling) receives the FunctionManager instance
  and uses fm.get_schemas() to supply schemas and fm.execute() to run functions when the model triggers a call.
- Skills (if enabled) can also leverage FunctionManager as a shared primitive provider.

Example snippet:
```python
from alphaseek.agent import AgentManager
from alphaseek.config import Config
from alphaseek.providers.openai_provider import OpenAIProvider

config = Config.load()
agent = AgentManager(config)
# Internally, agent creates FunctionManager and passes it to the provider
```

This unified path ensures consistent behavior across all providers and enables future extension to new
function categories with minimal boilerplate.

---

## Distributed Execution Considerations

Alphaseek uses a distributed architecture (Flame) where agents may run on different machines.
This has important implications for filesystem and GitHub functions.

### The Problem

When you call `github_clone()`, the repository is cloned to the **local filesystem** of the
agent executing the function. In distributed mode:

```
┌─────────────────────┐         ┌─────────────────────┐
│   Parent Agent      │         │   Remote Agent      │
│   (Local Machine)   │         │   (Flame Executor)  │
├─────────────────────┤         ├─────────────────────┤
│ github_clone() →    │   ✗     │ read_file/write_file    │
│   /local/path/repo  │  ────→  │   (different fs!)   │
└─────────────────────┘         └─────────────────────┘
```

If a parent agent clones a repo and then spawns a remote agent (via `assign_task`) expecting
it to access those files, **the remote agent will fail** because it runs on a different machine
with a different filesystem.

### Affected Functions

| Function | Scope | Notes |
|----------|-------|-------|
| `github_clone` | LOCAL | Clones to caller's filesystem only |
| `read_file` | LOCAL | Reads from caller's filesystem only |
| `read_dir` | LOCAL | Lists from caller's filesystem only |
| `write_file` | LOCAL | Writes to caller's filesystem only |
| `http_*` | GLOBAL | Works from any agent (network accessible) |
| `get_env` | LOCAL | Reads caller's environment |

### Solutions

1. **Clone within remote agent context**: If a remote agent needs repo access, have it call
   `github_clone` itself rather than relying on the parent's clone.

2. **Pass content, not paths**: Read files locally, pass content as strings to remote agents,
   and have them return modified content.

3. **Stay local**: Do all repo work in a single agent context without spawning remote agents
   for file operations.

### Example: Correct Pattern

```
# WRONG: Clone locally, spawn remote agent with path
result = github_clone("owner/repo")
assign_task(ssn, "alice", f"Modify file at {result['path']}")  # ❌ FAILS

# CORRECT: Pass content to remote agent
result = github_clone("owner/repo")
content = read_file(f"{result['path']}/README.md")
modified = assign_task(ssn, "alice", f"Improve this content:\n{content}")  # ✅ WORKS
write_file(f"{result['path']}/README.md", modified)
```

---

## References and notes

- OpenAI Function Calling documentation: https://platform.openai.com/docs/guides/function-calling
- JSON Schema: https://json-schema.org/
- Existing implementation notes in
  docs/design/mcps.md, docs/design/FUNCTION_MANAGER_PHASE1_COMPLETE.md, docs/design/FUNCTION_MANAGER_PHASE2_COMPLETE.md,
  and docs/design/UNIVERSAL_FUNCTION_CALLING_COMPLETE.md.
