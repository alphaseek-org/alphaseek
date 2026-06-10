# Token Registry for Authenticated Requests

This document describes the design for a centralized token management system that enables secure, automatic authentication for HTTP requests and CLI commands in distributed Alphaseek agents.

---

## 1. Motivation

**Background:**

Alphaseek uses Flame to execute agents remotely on worker nodes. When these agents need to interact with authenticated APIs (Gitea, GitHub, etc.), they currently lack access to the necessary credentials because:

1. **Environment variables are not forwarded** — Worker nodes don't have access to `GITEA_TOKEN`, `GITHUB_TOKEN`, etc.
2. **Generic HTTP functions have no auth** — `http_post`, `http_get` make raw requests without authentication
3. **Bridge credentials stay on the bridge** — The `GiteaBridge` has the token but remote agents don't

This results in 401 Unauthorized errors when remote agents attempt API calls:

```
http_post({'url': 'http://gitea:3000/api/v1/.../comments', ...})
→ HTTP/1.1 401 Unauthorized
```

**Target:**
1. Enable remote agents to make authenticated HTTP requests without exposing secrets to the LLM
2. Enable remote agents to run authenticated CLI commands (git, gh) without exposing secrets to the LLM
3. Provide a secure, discoverable mechanism for LLMs to use available tokens
4. Support multiple authentication patterns (HTTP headers, query params, environment variables)
5. Maintain backward compatibility with existing function signatures

**Success Criteria:**

- Remote agents can successfully authenticate with Gitea/GitHub APIs via HTTP
- Remote agents can successfully run authenticated git commands
- LLM never sees actual token values (only names and descriptions)
- Existing `http_xxx` and `run_cmd` functions continue to work without breaking changes
- Token injection is automatic based on `token_name` parameter

---

## 2. Function Specification

### Configuration

Tokens are automatically extracted from existing bridge configurations. No new configuration is required.

**Existing Bridge Config (already works):**

```toml
[[bridge.gitea]]
name = "gitea-bridge"
gitea_url = "http://gitea:3000"
gitea_repo = "owner/repo"
gitea_token = "${GITEA_TOKEN}"
gitea_username = "alphaseek-bot"

[[bridge.github]]
name = "github-bridge"
github_repo = "owner/repo"
github_token = "${GITHUB_TOKEN}"
github_username = "alphaseek-bot"
```

**Token Extraction:**
The same token is used for both HTTP API calls and git HTTPS operations:

| Bridge Type | Token Source | HTTP Auth | Git Auth | Description Generated |
|-------------|--------------|-----------|----------|----------------------|
| `gitea` | `gitea_token` | `Authorization: token xxx` | GIT_ASKPASS (user: from config, pass: token) | "Gitea API and git for {gitea_repo}" |
| `github` | `github_token` | `Authorization: Bearer xxx` | GIT_ASKPASS (user: `x-access-token`, pass: token) | "GitHub API and git for {github_repo}" |

**Note:** Both GitHub and Gitea personal access tokens work for git HTTPS authentication. The token is passed as the password via the `GIT_ASKPASS` mechanism.

### API

#### New Function: `list_tokens`

```python
def list_tokens(config: Config) -> dict:
    """List available authentication tokens.
    
    Returns token names and descriptions only — secret values are never exposed.
    Use the token name with http_get/http_post/http_put/http_delete.
    
    Returns:
        {
            "success": True,
            "tokens": [
                {"name": "gitea", "description": "Gitea API and git for owner/repo"},
                {"name": "github", "description": "GitHub API and git for owner/repo"}
            ]
        }
    
    Example:
        >>> result = list_tokens(config)
        >>> for token in result["tokens"]:
        ...     print(f"{token['name']}: {token['description']}")
        gitea: Gitea API and git for owner/repo
        github: GitHub API and git for owner/repo
    """
```

#### Updated HTTP Functions

All HTTP functions gain an optional `token_name` parameter:

```python
def http_get(
    config: Config,
    url: str,
    headers: dict[str, str] | None = None,
    timeout: int | None = None,
    token_name: str | None = None,  # NEW
) -> dict[str, Any]:
    """Make HTTP GET request with optional token-based authentication.
    
    Args:
        url: Request URL
        headers: Optional request headers (token auth is merged, not replaced)
        timeout: Request timeout in seconds
        token_name: If provided, automatically inject authentication from 
                   token registry. Use list_tokens() to see available tokens.
    
    Returns:
        {"success": True, "status_code": int, "headers": dict, "body": str|dict}
        or {"success": False, "error": str}
    
    Example:
        >>> # Without auth
        >>> result = http_get(config, "https://api.example.com/public")
        
        >>> # With auth
        >>> result = http_get(config, "https://api.github.com/user", token_name="github")
    """

def http_post(
    config: Config,
    url: str,
    headers: dict[str, str] | None = None,
    body: str | None = None,
    json_body: dict[str, Any] | None = None,
    timeout: int | None = None,
    token_name: str | None = None,  # NEW
) -> dict[str, Any]:
    """Make HTTP POST request with optional token-based authentication."""

def http_put(
    config: Config,
    url: str,
    headers: dict[str, str] | None = None,
    body: str | None = None,
    json_body: dict[str, Any] | None = None,
    timeout: int | None = None,
    token_name: str | None = None,  # NEW
) -> dict[str, Any]:
    """Make HTTP PUT request with optional token-based authentication."""

def http_delete(
    config: Config,
    url: str,
    headers: dict[str, str] | None = None,
    timeout: int | None = None,
    token_name: str | None = None,  # NEW
) -> dict[str, Any]:
    """Make HTTP DELETE request with optional token-based authentication."""
```

#### Updated `run_cmd` Function

The `run_cmd` function gains an optional `token_name` parameter for CLI authentication:

```python
def run_cmd(
    config: Config,
    command: list[str],
    cwd: str | None = None,
    timeout: int = 300,
    env: dict[str, str] | None = None,
    token_name: str | None = None,  # NEW
) -> dict[str, Any]:
    """Run a shell command with optional token-based authentication.
    
    When token_name is provided, the token's configured environment variables
    are automatically injected into the command's environment. For git commands,
    a GIT_ASKPASS script is created to provide credentials securely.
    
    Args:
        command: Command with arguments (e.g., ["git", "push"])
        cwd: Working directory relative to workspace
        timeout: Command timeout in seconds
        env: Additional environment variables (merged with token env vars)
        token_name: If provided, inject token's CLI environment variables.
                   Use list_tokens() to see available tokens.
    
    Returns:
        {"success": True, "stdout": str, "stderr": str, "returncode": int}
        or {"success": False, "error": str}
    
    Example:
        >>> # Without auth (public repo)
        >>> run_cmd(command=["git", "clone", "https://github.com/public/repo.git"])
        
        >>> # With auth (private repo) — token injects GITHUB_TOKEN env var
        >>> run_cmd(
        ...     command=["git", "push", "origin", "main"],
        ...     cwd="repo",
        ...     token_name="github"
        ... )
    """
    """
```

### Scope

**In Scope:**

- Token extraction from `bridge_configs` (gitea, github)
- New `list_tokens` function for LLM discovery
- `token_name` parameter on all `http_xxx` functions
- `token_name` parameter on `run_cmd` function for CLI authentication
- Support for `bearer`, `token`, `header`, and `query` HTTP auth types
- Support for environment variable injection for CLI tools
- Automatic auth header/env injection based on token configuration

**Out of Scope:**

- Dedicated `[tokens]` config section (may be added in future)
- Token refresh/rotation mechanisms
- Per-domain token auto-selection (LLM must explicitly specify `token_name`)
- OAuth2 flows or complex auth schemes

**Limitations:**

- Tokens must be configured via bridge configs (no standalone token config yet)
- Each token has a single auth type (no per-request override)
- Token names must be unique across all bridges

### Feature Interaction

**Related Features:**

| Feature | Interaction |
|---------|-------------|
| HTTP Functions | Extended with `token_name` parameter |
| Shell Functions | `run_cmd` extended with `token_name` parameter |
| Bridge Configs | Source of token extraction |
| FunctionManager | Registers new `list_tokens` function |
| RemoteAgent | Carries token registry to workers |
| Config | Gains `_token_registry` field |

**Updates Required:**

- `alphaseek/functions/http.py` — Add `token_name` parameter
- `alphaseek/functions/shell.py` — Add `token_name` parameter to `run_cmd`
- `alphaseek/functions/manager.py` — Register `list_tokens`
- `alphaseek/agent/executor.py` — Extract tokens, populate registry
- `alphaseek/config.py` — Add `_token_registry` field

**Compatibility:**

- Fully backward compatible — `token_name` is optional
- Existing code continues to work without changes
- No breaking changes to function signatures

---

## 3. Implementation Detail

### Architecture

```
┌─────────────────────────────────────────────────────────────────────┐
│                         Alphaseek Bridge Host                         │
│                                                                      │
│  ┌──────────────┐     ┌─────────────────┐     ┌─────────────────┐  │
│  │ Environment  │────▶│  bridge_configs │────▶│ _RemoteAgent    │  │
│  │ GITEA_TOKEN  │     │  gitea_token    │     │   Config        │  │
│  │ GITHUB_TOKEN │     │  github_token   │     │   + tokens[]    │  │
│  └──────────────┘     └─────────────────┘     └────────┬────────┘  │
│                                                         │           │
└─────────────────────────────────────────────────────────┼───────────┘
                                                          │
                              cloudpickle serialization   │
                                                          ▼
┌─────────────────────────────────────────────────────────────────────┐
│                         Flame Worker Node                            │
│                                                                      │
│  ┌─────────────────┐     ┌─────────────────┐     ┌──────────────┐  │
│  │ _RemoteAgent    │────▶│ Config          │────▶│ FunctionMgr  │  │
│  │   tokens[]      │     │ _token_registry │     │ http_xxx()   │  │
│  └─────────────────┘     └─────────────────┘     └──────────────┘  │
│                                                         │           │
│                                                         ▼           │
│                                              ┌──────────────────┐  │
│                                              │ LLM calls:       │  │
│                                              │ list_tokens()    │  │
│                                              │ http_post(       │  │
│                                              │   token_name=    │  │
│                                              │   "gitea")       │  │
│                                              └──────────────────┘  │
└─────────────────────────────────────────────────────────────────────┘
```

### Components

#### TokenConfig (new dataclass)

```python
# alphaseek/functions/tokens.py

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
    cli_env_vars: dict[str, str] | None = None
    cli_git_auth: bool = False  # Enable GIT_ASKPASS for git commands
    cli_git_username: str = "x-access-token"  # Username for git HTTPS auth
    def to_safe_dict(self) -> dict[str, str]:
        """Return dict safe for LLM exposure (no secret value)."""
        return {
            "name": self.name,
            "description": self.description,
        }
    def apply_to_request(
        self, 
        headers: dict[str, str] | None, 
        url: str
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
        elif self.auth_type == "query":
            if self.query_param:
                separator = "&" if "?" in url else "?"
                url = f"{url}{separator}{self.query_param}={self.value}"
        return headers, url
    def apply_to_env(
        self,
        env: dict[str, str] | None
    ) -> dict[str, str]:
        """Inject authentication into CLI environment variables.
        Args:
            env: Existing environment variables (will be copied, not mutated)
        Returns:
            Updated environment dictionary with token vars injected
        """
        env = dict(env or {})
            for var_name, var_template in self.cli_env_vars.items():
                env[var_name] = var_template.replace("{value}", self.value)
```

#### Token Extraction Function

```python
# alphaseek/functions/tokens.py
    bridge_configs: list[dict[str, Any]]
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
                    description=f"Gitea API and git operations for {repo}",
                    value=token_value,
                    auth_type="token",  # Gitea API uses "token xxx" format
                    cli_env_vars={
                        "GITEA_TOKEN": "{value}",
                    },
                    cli_git_auth=True,  # Enable GIT_ASKPASS for git commands
                    cli_git_username=username,  # Use configured username
                )
        elif bridge_type == "github":
            token_value = cfg.get("github_token")
            if token_value:
                repo = cfg.get("github_repo", "unknown repo")
                tokens["github"] = TokenConfig(
                    name="github",
                    description=f"GitHub API and git operations for {repo}",
                    value=token_value,
                    auth_type="bearer",  # GitHub API uses "Bearer xxx" format
                    cli_env_vars={
                        "GITHUB_TOKEN": "{value}",  # For tools that read this env var
                    },
                    cli_git_auth=True,  # Enable GIT_ASKPASS for git commands
                    cli_git_username="x-access-token",  # GitHub's token username
                )
        
        # Add more bridge types as needed
    return tokens
```

#### list_tokens Function

```python
# alphaseek/functions/tokens.py

def list_tokens(config: Config) -> dict[str, Any]:
    """List available authentication tokens.
    
    Returns token names and descriptions only — secret values are never exposed.
    Use the token name with http_get/http_post/http_put/http_delete.
    
    Args:
        config: Alphaseek configuration (contains token registry)
        
    Returns:
        {
            "success": True,
            "tokens": [{"name": str, "description": str}, ...]
        }
    """
    token_registry: dict[str, TokenConfig] = getattr(config, "_token_registry", {})
    
    return {
        "success": True,
        "tokens": [token.to_safe_dict() for token in token_registry.values()],
    }
```

#### Updated HTTP Functions

```python
# alphaseek/functions/http.py (modifications)

def _resolve_token(
    config: Config, 
    token_name: str | None
) -> TokenConfig | None:
    """Resolve token name to TokenConfig."""
    if not token_name:
        return None
    
    token_registry: dict[str, TokenConfig] = getattr(config, "_token_registry", {})
    return token_registry.get(token_name)


def _make_request(
    config: Config,
    method: str,
    url: str,
    headers: dict[str, str] | None = None,
    body: str | None = None,
    json_body: dict[str, Any] | None = None,
    timeout: int | None = None,
    token_name: str | None = None,  # NEW
) -> dict[str, Any]:
    """Make HTTP request with common error handling."""
    
    # Apply token authentication if specified
    if token_name:
        token = _resolve_token(config, token_name)
        if not token:
            available = list(getattr(config, "_token_registry", {}).keys())
            return {
                "success": False,
                "error": f"Token '{token_name}' not found. Available tokens: {available}. "
                         f"Use list_tokens() to see available tokens.",
            }
        headers, url = token.apply_to_request(headers, url)
    
    # ... rest of existing implementation
```

#### Updated run_cmd Function
# alphaseek/functions/shell.py (modifications)
import tempfile
import stat


def _create_git_askpass_script(username: str, token: str) -> str:
    """Create temporary GIT_ASKPASS script for git HTTPS authentication.
    
    Git calls this script with a prompt like "Username for 'https://github.com':"
    or "Password for 'https://...':" and expects the credential on stdout.
    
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
    
    # Create temporary file with secure permissions
    fd, path = tempfile.mkstemp(prefix="git_askpass_", suffix=".sh")
    with os.fdopen(fd, 'w') as f:
        f.write(script_content)
    
    # Make executable (owner only: 0700)
    os.chmod(path, stat.S_IRWXU)
    
    return path


def run_cmd(
    config: Config,
    command: list[str],
    cwd: str | None = None,
    timeout: int = 300,
    env: dict[str, str] | None = None,
    token_name: str | None = None,  # NEW
) -> dict[str, Any]:
    """Run a shell command with optional token-based authentication."""
    askpass_script = None  # Track for cleanup
    
    try:
        # Apply token authentication if specified
        if token_name:
            token = _resolve_token(config, token_name)
            if not token:
                available = list(getattr(config, "_token_registry", {}).keys())
                return {
                    "success": False,
                    "error": f"Token '{token_name}' not found. Available tokens: {available}. "
                             f"Use list_tokens() to see available tokens.",
                }
            
            # Apply environment variables (e.g., GITHUB_TOKEN for other tools)
        env = token.apply_to_env(env)
            # Apply GIT_ASKPASS for git commands if enabled
            if token.cli_git_auth:
                askpass_script = _create_git_askpass_script(
                    token.cli_git_username, 
                    token.value
                )
                env = env or {}
                env["GIT_ASKPASS"] = askpass_script
                env["GIT_TERMINAL_PROMPT"] = "0"  # Disable interactive prompts
    # Prepare environment (merge with system env)
        run_env = os.environ.copy()
        if env:
        run_env.update(env)
        # ... rest of existing implementation (subprocess.run, etc.)
        
    finally:
        # Cleanup: delete temporary askpass script
        if askpass_script and os.path.exists(askpass_script):
            try:
                os.unlink(askpass_script)
            except OSError:
                pass  # Best-effort cleanup
```

### Data Flow

1. **Bridge Startup:**
   - `GiteaBridge` sets `alphaseek_config._bridge_configs` with `gitea_token`
   - Similar for `GitHubBridge`

2. **AgentExecutor Creation:**
   - Calls `extract_tokens_from_bridge_configs(config.get_bridge_configs())`
   - Stores tokens in `_RemoteAgentConfig.tokens`

3. **Remote Execution:**
   - `_RemoteAgent` receives config with tokens via cloudpickle
   - `to_config()` populates `config._token_registry`
   - `FunctionManager` receives config with registry

4. **LLM Function Call (HTTP):**
   - LLM calls `list_tokens()` → sees available token names
   - LLM calls `http_post(..., token_name="gitea")`
   - Function resolves token, injects auth header, makes request

5. **LLM Function Call (CLI with git):**
   - LLM calls `run_cmd(command=["git", "push", ...], token_name="github")`
   - Function resolves token:
     - Creates temporary `GIT_ASKPASS` script for git authentication
     - Sets `GIT_TERMINAL_PROMPT=0` to disable interactive prompts
     - Optionally sets env vars (e.g., `GITHUB_TOKEN`) for other tools
   - Git calls askpass script to get credentials
   - Command completes, askpass script is deleted

### System Considerations

**Performance:**

- Token extraction is O(n) where n = number of bridges (typically 1-3)
- Token lookup is O(1) dictionary access
- No runtime overhead for requests without `token_name`

**Security:**
- Tokens transmitted via cloudpickle (same as other config)
- No logging of token values
- Memory-only storage (tokens not persisted to disk by workers)
- GIT_ASKPASS script:
  - Created with 0700 permissions (owner-only executable)
  - Deleted immediately after command completes
  - Token not visible in process list or command arguments

**Observability:**

- Log token name (not value) when auth is applied
- Log error when token_name not found
- Include token count in agent startup logs

---

## 4. Use Cases

### Use Case 1: Remote Agent Posts Gitea Comment

**Description:** A remote agent running on a Flame worker needs to post a comment to a Gitea issue.

**Workflow:**

1. LLM receives task to respond to Gitea issue
2. LLM calls `list_tokens()` to discover available authentication
3. Response shows `{"tokens": [{"name": "gitea", "description": "Gitea API and git for owner/repo"}]}`
4. LLM constructs API call with token:
   ```python
   http_post(
       url="http://gitea:3000/api/v1/repos/owner/repo/issues/1/comments",
       json_body={"body": "Thank you for the report!"},
       token_name="gitea"
   )
   ```
5. Function resolves "gitea" → TokenConfig, injects `Authorization: token xxx`
6. Request succeeds with 201 Created

**Expected Outcome:** Comment posted successfully, no 401 error.

### Use Case 2: Remote Agent Pushes Git Changes
**Description:** A remote agent needs to push code changes to a GitHub repository.

**Workflow:**
1. LLM receives task to implement a feature and push changes
2. LLM clones repository (public clone, no auth needed):
   ```python
   run_cmd(command=["git", "clone", "https://github.com/owner/repo.git"])
   ```
3. LLM makes changes using `write_file` and commits:
   ```python
   run_cmd(command=["git", "add", "."], cwd="repo")
   run_cmd(command=["git", "commit", "-m", "feat: add feature"], cwd="repo")
   ```
4. LLM pushes with authentication:
   ```python
   run_cmd(
       command=["git", "push", "origin", "main"],
       cwd="repo",
       token_name="github"  # Creates GIT_ASKPASS script + sets env vars
   )
   ```
5. Function resolves "github" → TokenConfig:
   - Creates temporary askpass script that returns `x-access-token` / token
   - Sets `GIT_ASKPASS=/tmp/git_askpass_xxx.sh`
   - Sets `GIT_TERMINAL_PROMPT=0`
   - Sets `GITHUB_TOKEN` env var (for other tools that read it)
6. Git calls askpass script when it needs credentials
7. Push completes, askpass script is deleted
**Expected Outcome:** Push succeeds, no authentication prompt or failure.

### Use Case 3: Remote Agent Creates PR via HTTP API

**Description:** A remote agent uses the GitHub/Gitea REST API to create a pull request.

**Workflow:**
1. LLM creates and pushes a feature branch:
   ```python
   run_cmd(command=["git", "checkout", "-b", "feature/new"], cwd="repo")
   # ... make changes ...
   run_cmd(command=["git", "push", "-u", "origin", "feature/new"], cwd="repo", token_name="github")
   ```
2. LLM creates PR using HTTP API:
   ```python
   http_post(
       url="https://api.github.com/repos/owner/repo/pulls",
       json_body={
           "title": "Add feature",
           "body": "Description",
           "head": "feature/new",
           "base": "main"
       },
       token_name="github"  # Injects Authorization: Bearer xxx
   )
   ```
3. Function resolves token, injects `Authorization: Bearer xxx` header
4. GitHub API creates the PR

**Expected Outcome:** PR created successfully via REST API.

### Use Case 4: Gitea PR via HTTP API

**Description:** A remote agent creates a PR on a Gitea instance.

**Workflow:**

1. LLM pushes feature branch:
   ```python
   run_cmd(command=["git", "push", "-u", "origin", "feature/new"], cwd="repo", token_name="gitea")
   ```
2. LLM creates PR via Gitea API:
   ```python
   http_post(
       url="http://gitea:3000/api/v1/repos/owner/repo/pulls",
       json_body={
           "title": "Add feature",
           "body": "Description",
           "head": "feature/new",
           "base": "main"
       },
       token_name="gitea"  # Injects Authorization: token xxx
   )
   ```

**Expected Outcome:** PR created successfully on Gitea.

### Use Case 5: Mixed Auth Requests

**Description:** Agent needs to call both Gitea and an unauthenticated external API.

**Workflow:**

1. LLM calls external weather API (no auth needed):
   ```python
   http_get(url="https://api.weather.com/current?city=SF")
   ```
2. LLM calls Gitea API (auth needed):
   ```python
   http_post(url="http://gitea:3000/api/v1/.../comments", json_body={...}, token_name="gitea")
   ```

**Expected Outcome:** Both requests succeed. First has no auth header, second has Gitea token.

### Use Case 6: Token Not Found Error

**Description:** LLM tries to use a non-existent token.

**Workflow:**

1. LLM calls:
   ```python
   http_post(url="...", json_body={...}, token_name="gitlab")
   ```
2. Function returns:
   ```python
   {
       "success": False,
       "error": "Token 'gitlab' not found. Available tokens: ['gitea', 'github']. Use list_tokens() to see available tokens."
   }
   ```
3. LLM can recover by calling `list_tokens()` and using correct name

**Expected Outcome:** Clear error message helps LLM self-correct.

### Use Case 7: Backward Compatibility

**Description:** Existing code without `token_name` continues to work.

**Workflow:**

1. Existing code calls:
   ```python
   http_get(url="https://api.example.com/public")
   ```
2. No `token_name` provided, no auth injected
3. Request proceeds as before

**Expected Outcome:** No breaking changes, existing integrations unaffected.

---

## 5. References

**Related Documents:**

- [Function Calling in Alphaseek](./function-calling.md) — Core function system design
- [Flame Runtime Integration](../flame-runtime.md) — Distributed execution architecture
- [GitHub Bridge](../github_bridge.md) — Bridge pattern and token usage

**Implementation References:**

- `alphaseek/functions/http.py` — HTTP function implementations
- `alphaseek/functions/manager.py` — FunctionManager registration
- `alphaseek/agent/executor.py` — RemoteAgent and token transport
- `alphaseek/bridges/gitea/bridge.py` — Gitea bridge config source

**External References:**

- [Gitea API Authentication](https://docs.gitea.com/development/api-usage#authentication)
- [GitHub API Authentication](https://docs.github.com/en/rest/authentication)
