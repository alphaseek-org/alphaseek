# Flame Runtime Integration for Alphaseek

> **Status:** Active  
> **Author:** AI Assistant  
> **Date:** 2026-02-11  
> **Flamepy Version:** 0.3.0  
> **Related:** [flamepy](https://github.com/xflops/flame), [Alphaseek](../../alphaseek/)

## 1. Overview

### 1.1 Problem Statement

Alphaseek currently operates as a standalone application with:

- **Local storage only**: Sessions are stored in local JSON files
- **Local execution only**: LLM agents run in the local process
- **No distributed capabilities**: Cannot scale or share sessions across machines

### 1.2 Proposed Solution

Integrate Alphaseek with Flame's runtime capabilities:

1. **Session Storage** (`FlameStorageBackend`): Persist sessions using Flame's distributed object cache
2. **Remote Agent Execution** (`FlameAgentRunner`): Run AI agents remotely using Flame's `Runner` API

```mermaid
graph TB
    subgraph Alphaseek["Alphaseek Application"]
        CLI["CLI Daemon"]
        SM["SessionManager"]
        AM["AgentManager"]
        
        subgraph Storage["Storage Layer"]
            JSON["JSONStorageBackend"]
            FS["FlameStorageBackend"]
        end
        
        subgraph Execution["Execution Layer"]
            LOCAL["Local Agent"]
            REMOTE["FlameAgentRunner"]
        end
    end
    
    subgraph Flame["Flame Cluster"]
        CACHE["Cache Server"]
        EXEC["Executors"]
    end
    
    SM --> Storage
    AM --> Execution
    FS -->|"put/get objects"| CACHE
    REMOTE -->|"Runner API"| EXEC
    
    style FS fill:#90EE90
    style REMOTE fill:#90EE90
```

### 1.3 Design Goals

| Goal | Description |
|------|-------------|
| **1:1 Session Mapping** | Alphaseek session ID = Flame session ID |
| **Remote Execution** | Run agents on Flame executors |
| **Stateful Agents** | Persist agent state across invocations |
| **Seamless Integration** | Drop-in replacement for existing components |

---

## 2. Flamepy APIs

### 2.1 Object Storage API

Session-scoped object storage via Arrow Flight protocol:

```python
from flamepy.core import put_object, get_object, update_object, ObjectRef

# Store an object (returns ObjectRef)
ref = put_object(session_id: str, obj: Any) -> ObjectRef

# Retrieve an object
obj = get_object(ref: ObjectRef) -> Any

# Update an existing object (same key)
new_ref = update_object(ref: ObjectRef, new_obj: Any) -> ObjectRef
```

### 2.2 Runner API

Remote execution via the `Runner` class (from `flamepy.runner`):

```python
from flamepy.runner import Runner, ObjectFuture

# Simple usage - auto-starts, no context manager needed
rr = Runner("app-name")
service = rr.service(execution_object)
future: ObjectFuture = service(arg1, arg2)
result = future.get()
rr.close()  # Explicit cleanup

# Context manager still works
with Runner("app-name") as rr:
    service = rr.service(my_func)
    result = service(1, 2).get()

# Control behavior when app already exists
rr = Runner("app-name", fail_if_exists=True)  # Raises if exists
rr = Runner("app-name", fail_if_exists=False)  # Default: skip silently
```

**Key Classes:**

| Class | Description |
|-------|-------------|
| `Runner` | Manages deployment lifecycle with auto-start |
| `RunnerService` | Wraps execution object for remote invocation |
| `ObjectFuture` | Handle for pending remote result |

**Runner Parameters:**

| Parameter | Default | Description |
|-----------|---------|-------------|
| `name` | required | Application name for Flame deployment |
| `fail_if_exists` | `False` | If `True`, raise error when app exists; if `False`, skip registration silently |

### 2.3 Error Handling

Flame provides structured error handling via `FlameError` and `FlameErrorCode`:

```python
from flamepy import FlameError, FlameErrorCode

try:
    runner = Runner("my-app")
    service = runner.service(my_agent)
    result = service.chat(messages).get()
except FlameError as e:
    if e.code == FlameErrorCode.ALREADY_EXISTS:
        logger.warning(f"Application already registered: {e}")
    elif e.code == FlameErrorCode.INVALID_CONFIG:
        logger.error(f"Configuration error: {e}")
    elif e.code == FlameErrorCode.INTERNAL:
        logger.error(f"Internal Flame error: {e}")
    else:
        logger.error(f"Flame error [{e.code}]: {e}")
```

**Common Error Codes:**

| Code | Description | Typical Cause |
|------|-------------|---------------|
| `ALREADY_EXISTS` | Resource already exists | App registered with `fail_if_exists=True` |
| `INVALID_CONFIG` | Invalid configuration | Missing `package` config in flame.yaml |
| `INVALID_STATE` | Invalid operation state | Calling methods after `close()` |
| `INTERNAL` | Internal error | Network issues, serialization failures |

Alphaseek wraps `FlameError` in domain-specific exceptions:

```python
# In alphaseek/agent/executor.py
class _RunnerError(Exception):
    code: FlameErrorCode | None
    message: str

    @classmethod
    def from_flame_error(cls, error: FlameError) -> "_RunnerError":
        return cls(str(error), error.code)

# In alphaseek/agent/storage.py
class ConnectionError(Exception):
    @classmethod
    def from_flame_error(cls, error: FlameError) -> "ConnectionError":
        return cls(f"Flame connection error: {error}", error.code)

class StorageError(Exception):
    @classmethod
    def from_flame_error(cls, error: FlameError) -> "StorageError":
        return cls(f"Flame storage error: {error}", error.code)
```

### 2.4 Agent API (Alternative to Runner)

For pre-registered agent services, flamepy provides a simpler `Agent` class:

```python
from flamepy.agent import Agent

# Create a new agent session
with Agent("my-agent-service", ctx=initial_context) as agent:
    response = agent.invoke(request)
    current_ctx = agent.context()

# Resume an existing session
with Agent(session_id="existing-session-id") as agent:
    response = agent.invoke(follow_up_request)
```

**Agent vs Runner:**

| Feature | Agent | Runner |
|---------|-------|--------|
| Use case | Pre-registered services | Dynamic deployment |
| Registration | Required beforehand | Automatic |
| State management | Via `context()` | Derived from execution object type |
| Best for | Production services | Development/testing |

**Note:** Alphaseek currently uses `Runner` for dynamic deployment, enabling development without pre-registering services.

### 2.5 Runner Batch Methods

For handling multiple async operations:

```python
from flamepy.runner import Runner, ObjectFuture, ObjectFutureIterator

runner = Runner("batch-app")
service = runner.service(my_func)

# Submit multiple tasks
futures = [service(i) for i in range(10)]

# Wait for all to complete
runner.wait(futures)

# Get all results
results = runner.get(futures)  # Returns List[Any]

# Get refs without fetching objects
refs = runner.ref(futures)  # Returns List[ObjectRef]

# Process as they complete (first-completed order)
for future in runner.select(futures):
    result = future.get()
    print(f"Completed: {result}")
```

---

## 3. Part 1: Session Storage

### 3.1 Architecture

```mermaid
graph TB
    subgraph Alphaseek["Alphaseek Application"]
        FW1["Session: 550e8400-..."]
        FW2["Session: 6ba7b810-..."]
    end
    
    subgraph Flame["Flame Cluster"]
        subgraph FS1["Flame Session: 550e8400-..."]
            M1["metadata"]
            MSG1["messages"]
        end
        subgraph FS2["Flame Session: 6ba7b810-..."]
            M2["metadata"]
            MSG2["messages"]
        end
        subgraph FSI["Flame Session: alphaseek-index"]
            IDX["sessions index"]
        end
    end
    
    FW1 -->|"1:1 mapping"| FS1
    FW2 -->|"1:1 mapping"| FS2
    FW1 -.->|"registers"| FSI
    FW2 -.->|"registers"| FSI
```

**Key Design Decision:** Alphaseek session ID = Flame session ID

### 3.2 Data Model Mapping

| Alphaseek Concept | Flame Session ID | Object Key | Content |
|------------------|------------------|------------|---------|
| Session metadata | `{alphaseek_session_id}` | `metadata` | `Session.to_dict()` |
| Session messages | `{alphaseek_session_id}` | `messages` | `[Message.to_dict(), ...]` |
| Session index | `alphaseek-index` | `sessions` | `{session_id: metadata, ...}` |

### 3.3 FlameStorageBackend Implementation

```python
"""Flame-based storage backend for session persistence."""

from flamepy.core import ObjectRef, get_object, put_object, update_object
from alphaseek.storage import StorageBackend

INDEX_SESSION_ID = "alphaseek-index"


class FlameStorageBackend(StorageBackend):
    """Storage backend using Flame's distributed object cache."""

    def __init__(self):
        self._refs_cache: dict[str, FlameSessionRefs] = {}
        self._index_ref: ObjectRef | None = None
        self._check_flame_connection()

    def save_session(self, session: Session) -> None:
        """Save session to Flame cache."""
        refs = self._refs_cache.get(session.id, FlameSessionRefs(session_id=session.id))
        
        # Save metadata and messages using session.id as Flame session ID
        if refs.metadata_ref:
            refs.metadata_ref = update_object(refs.metadata_ref, session.to_dict())
        else:
            refs.metadata_ref = put_object(session.id, session.to_dict())
        
        messages_data = {"messages": [m.to_dict() for m in session.messages]}
        if refs.messages_ref:
            refs.messages_ref = update_object(refs.messages_ref, messages_data)
        else:
            refs.messages_ref = put_object(session.id, messages_data)
        
        self._refs_cache[session.id] = refs
        self._update_session_index(session)

    def load_session(self, session_id: str) -> Session | None:
        """Load session from Flame cache."""
        refs = self._refs_cache.get(session_id) or self._get_refs_from_index(session_id)
        if not refs:
            return None
        
        metadata = get_object(refs.metadata_ref)
        messages_data = get_object(refs.messages_ref) if refs.messages_ref else {}
        messages = [Message.from_dict(m) for m in messages_data.get("messages", [])]
        
        return Session.from_dict(metadata, messages)
```

### 3.4 Session Lifecycle

```mermaid
sequenceDiagram
    participant FW as Alphaseek
    participant FB as FlameStorageBackend
    participant FC as Flame Cache
    
    Note over FW: Create new session
    FW->>FW: Session.create_new()<br/>id = "550e8400-..."
    FW->>FB: save_session(session)
    FB->>FC: put_object("550e8400-...", metadata)
    FC-->>FB: ObjectRef(metadata)
    FB->>FC: put_object("550e8400-...", messages)
    FC-->>FB: ObjectRef(messages)
    FB->>FC: update index in "alphaseek-index"
    FB-->>FW: success
```

---

## 4. Part 2: Remote Agent Execution

### 4.1 Architecture

```mermaid
graph TB
    subgraph Client["Alphaseek Client"]
        CLI["CLI Daemon"]
        FAR["FlameAgentRunner"]
    end
    
    subgraph Flame["Flame Cluster"]
        SM["Session Manager"]
        subgraph Executor["Executor (microVM)"]
            AGENT["AI Agent Instance"]
            LLM["LLM Provider Client"]
        end
        CACHE["Object Cache"]
    end
    
    subgraph External["External Services"]
        API["LLM API<br/>(OpenAI, Kimi, etc.)"]
    end
    
    UI -->|"user message"| FAR
    FAR -->|"Runner API"| SM
    SM -->|"create session"| Executor
    AGENT -->|"API calls"| API
    AGENT -->|"state persistence"| CACHE
    Executor -->|"response"| FAR
    FAR -->|"stream response"| UI
```

### 4.2 SkillManager Enhancement

The `SkillManager` is enhanced to auto-download skills from the `xflops/skills` GitHub repository if the skills directory doesn't exist:

```python
# In alphaseek/skills/manager.py

class SkillManager:
    """Manages skill discovery, loading, and execution.
    
    Auto-downloads skills from xflops/skills if directory doesn't exist.
    """
    
    # GitHub repository for skills
    SKILLS_REPO = "xflops/skills"
    SKILLS_ARCHIVE_URL = "https://github.com/xflops/skills/archive/refs/heads/main.zip"
    
    def __init__(self, skills_dir: Path):
        """Initialize SkillManager.
        
        Args:
            skills_dir: Directory containing skills. If it doesn't exist,
                       skills will be downloaded from xflops/skills repo.
        """
        self.skills_dir = skills_dir
        
        # Auto-download skills if directory doesn't exist
        if not self.skills_dir.exists():
            self._download_skills()
        
        # Discover available skills
        self._discover_skills()
    
    def _download_skills(self) -> None:
        """Download all skills from xflops/skills GitHub repository.
        
        Downloads the entire repository as a zip archive and extracts
        to the skills directory.
        """
        import shutil
        import urllib.request
        import zipfile
        import io
        
        try:
            logger.info(f"Skills directory not found, downloading from {self.SKILLS_REPO}...")
            
            with urllib.request.urlopen(self.SKILLS_ARCHIVE_URL) as response:
                zip_data = io.BytesIO(response.read())
            
            # Extract to temporary location
            with zipfile.ZipFile(zip_data) as zf:
                # GitHub archives have a root folder like "skills-main/"
                temp_dir = self.skills_dir.parent / "_skills_temp"
                zf.extractall(temp_dir)
                
                # Find the extracted folder (e.g., "skills-main")
                extracted_folders = list(temp_dir.iterdir())
                if extracted_folders:
                    extracted_root = extracted_folders[0]
                    
                    # Move contents to skills directory
                    shutil.move(str(extracted_root), str(self.skills_dir))
                
                # Cleanup temp directory
                if temp_dir.exists():
                    shutil.rmtree(temp_dir)
            
            logger.info(f"Successfully downloaded skills to {self.skills_dir}")
            
        except Exception as e:
            logger.error(f"Failed to download skills: {e}")
            # Create empty skills directory so initialization doesn't fail
            self.skills_dir.mkdir(parents=True, exist_ok=True)
```

**Behavior:**
- If `skills_dir` exists → Use existing skills (no download)
- If `skills_dir` doesn't exist → Download from `xflops/skills` repo

This allows:
1. **Local development**: Pre-populate skills directory, no network needed
2. **Remote execution**: Auto-download on first use
3. **Caching**: Once downloaded, skills persist for subsequent runs

### 4.3 FlameAgentRunner Design

The `FlameAgentRunner` wraps an AI agent class for remote execution using the enhanced Runner API:

```python
"""Remote agent execution using Flame Runner."""

from pathlib import Path
from flamepy.runner import Runner, ObjectFuture
from alphaseek.agent import AgentManager
from alphaseek.config import Config
from alphaseek.models import Message, ProviderConfig

# Import SkillManager if available
try:
    from alphaseek.skills.manager import SkillManager
except ImportError:
    SkillManager = None


class RemoteAgentConfig:
    """Configuration for remote agent execution.
    
    Wraps the standard Config with modifications for remote execution:
    - Skills directory is always the working directory on executor
    - SkillManager auto-downloads skills from xflops/skills if directory doesn't exist
    - Built-in functions enabled with filesystem sandboxed to working directory
    """
    
    def __init__(
        self,
        provider_config: ProviderConfig,
        system_prompt: str = "",
        skills_enabled: bool = False,
        builtin_functions_enabled: bool = True,
        filesystem_read_only: bool = False,
    ):
        """Initialize remote agent configuration.
        
        Args:
            provider_config: LLM provider configuration
            system_prompt: System prompt for the agent
            skills_enabled: Whether to enable skills support
                           (downloads all skills from xflops/skills repo)
            builtin_functions_enabled: Enable built-in functions (read_fs, write_fs, http_*, etc.)
            filesystem_read_only: If True, only read_fs is available (no write_fs)
        """
        self.provider_config = provider_config
        self.system_prompt = system_prompt
        self.skills_enabled = skills_enabled
        self.builtin_functions_enabled = builtin_functions_enabled
        self.filesystem_read_only = filesystem_read_only
    
    def to_config(self) -> Config:
        """Convert to a Config object for AgentManager.
        
        The filesystem is sandboxed to the current working directory:
        - filesystem_base_path = Path.cwd()
        - filesystem_allowed_paths = [Path.cwd()]
        
        This ensures the agent can only read/write within the executor's
        working directory, providing security isolation.
        """
        # Create a minimal config for remote execution
        config = Config()
        config._api_key = self.provider_config.api_key
        config._provider = self.provider_config.provider
        config._model = self.provider_config.model
        config._system_prompt = self.system_prompt
        
        # Enable built-in functions
        config._builtin_functions_enabled = self.builtin_functions_enabled
        
        # Sandbox filesystem to working directory only
        working_dir = Path.cwd()
        config._filesystem_base_path = working_dir
        config._filesystem_allowed_paths = [working_dir]
        config._filesystem_read_only = self.filesystem_read_only
        
        # Skills directory is always working directory on executor
        if self.skills_enabled:
            config._skills_dir = working_dir / "skills"
            config._skills_enabled = True
        
        return config


class RemoteAgent:
    """Agent that runs on Flame executors."""
    
    def __init__(self, remote_config: RemoteAgentConfig):
        self.remote_config = remote_config
        self._agent: AgentManager | None = None
        self._skill_manager = None
    
    def _ensure_agent(self) -> AgentManager:
        """Lazy initialization of agent with skills support."""
        if self._agent is None:
            # Initialize SkillManager if skills enabled
            # SkillManager handles downloading skills if directory doesn't exist
            if self.remote_config.skills_enabled and SkillManager is not None:
                skills_dir = Path.cwd() / "skills"
                self._skill_manager = SkillManager(skills_dir)
            
            # Create config and agent
            config = self.remote_config.to_config()
            self._agent = AgentManager(
                config=config,
                skill_manager=self._skill_manager,
            )
        return self._agent
    
    def chat(self, messages: list[dict]) -> str:
        """Process chat messages and return response."""
        agent = self._ensure_agent()
        msg_objects = [Message.from_dict(m) for m in messages]
        
        # Collect streamed response
        response_parts = []
        for choice_idx, chunk, is_complete in agent.send_message(msg_objects[-1].content):
            if choice_idx == 0:  # Only use first choice
                response_parts.append(chunk)
        
        return "".join(response_parts)


class FlameAgentRunner:
    """Manages remote agent execution via Flame.
    
    Uses the enhanced Runner API with auto-start - no context manager needed.
    Context manager is still supported for convenience.
    """
    
    def __init__(self, app_name: str = "alphaseek-agent", fail_if_exists: bool = False):
        """Initialize FlameAgentRunner.
        
        Args:
            app_name: Application name for Flame deployment
            fail_if_exists: If True, raise error when app exists
        """
        self.app_name = app_name
        # Runner auto-starts in __init__
        self._runner = Runner(app_name, fail_if_exists=fail_if_exists)
        self._services: dict[str, RemoteAgentService] = {}
    
    def __enter__(self):
        """Context manager entry (runner already started)."""
        return self
    
    def __exit__(self, *args):
        """Context manager exit - calls close()."""
        self.close()
    
    def create_agent(
        self, 
        remote_config: RemoteAgentConfig,
    ) -> "RemoteAgentService":
        """Create a remote agent service.
        
        Args:
            remote_config: Remote agent configuration (includes provider, skills)
        """
        agent = RemoteAgent(remote_config)
        # Object instances are fixed stateful services in Flame 0.6.
        service = self._runner.service(agent)
        remote_service = RemoteAgentService(service, self._runner)
        return remote_service
    
    def close(self) -> None:
        """Explicitly close the runner and cleanup resources.
        
        Safe to call multiple times (idempotent).
        """
        if self._runner:
            self._runner.close()
            self._runner = None


class RemoteAgentService:
    """Wrapper for remote agent invocations."""
    
    def __init__(self, service, runner: Runner):
        self._service = service
        self._runner = runner
    
    def chat(self, messages: list[Message]) -> str:
        """Send messages and get response."""
        messages_data = [m.to_dict() for m in messages]
        future: ObjectFuture = self._service.chat(messages_data)
        return future.get()
    
    def chat_async(self, messages: list[Message]) -> ObjectFuture:
        """Send messages and return future for async handling."""
        messages_data = [m.to_dict() for m in messages]
        return self._service.chat(messages_data)
```

### 4.4 Usage Example

```python
from alphaseek.flame import FlameAgentRunner, RemoteAgentConfig
from alphaseek.models import Message, ProviderConfig

# Configure provider
provider_config = ProviderConfig(
    provider="openai",
    model="gpt-4",
    api_key="sk-...",
)

# Create remote agent config with full capabilities
# When skills_enabled=True, all skills from xflops/skills are downloaded
remote_config = RemoteAgentConfig(
    provider_config=provider_config,
    system_prompt="You are a helpful assistant.",
    skills_enabled=True,              # Downloads all skills from xflops/skills
    builtin_functions_enabled=True,   # Enable read_fs, write_fs, http_*, get_env
    filesystem_read_only=False,       # Allow both read and write
)

# Create runner (auto-starts, no context manager needed)
runner = FlameAgentRunner("my-chat-agent")

try:
    # Create remote agent with skills and functions
    agent = runner.create_agent(remote_config)
    
    # Agent can now use built-in functions (sandboxed to working directory)
    messages = [Message(role="user", content="Read the README.md file")]
    response = agent.chat(messages)
    print(response)
    
    # Agent has access to all skills from xflops/skills
    messages.append(Message(role="assistant", content=response))
    messages.append(Message(role="user", content="Use the web-search skill to find Python tutorials"))
    response = agent.chat(messages)
    print(response)
finally:
    runner.close()

# Read-only mode - agent can only read files, not write
readonly_config = RemoteAgentConfig(
    provider_config=provider_config,
    builtin_functions_enabled=True,
    filesystem_read_only=True,  # Only read_fs available
)

with FlameAgentRunner("readonly-agent") as runner:
    agent = runner.create_agent(readonly_config)
    response = agent.chat([Message(role="user", content="Read config.yaml")])

# Minimal config - no skills, no built-in functions
minimal_config = RemoteAgentConfig(
    provider_config=provider_config,
    skills_enabled=False,
    builtin_functions_enabled=False,  # Pure LLM, no functions
)
```

### 4.5 Execution Flow

```mermaid
sequenceDiagram
    participant CLI as CLI Daemon
    participant FAR as FlameAgentRunner
    participant Runner as Flame Runner
    participant Exec as Executor
    participant Agent as RemoteAgent
    participant LLM as LLM API
    
    Note over FAR: Auto-start on __init__
    CLI->>FAR: FlameAgentRunner("app")
    FAR->>Runner: Runner("app") [auto-starts]
    Runner->>Exec: Package, upload, register app
    Exec-->>Runner: Ready
    
    CLI->>FAR: create_agent(config)
    FAR->>Runner: service(RemoteAgent)
    Runner->>Exec: Create session
    Exec-->>Runner: Session ready
    Runner-->>FAR: RemoteAgentService
    
    CLI->>FAR: agent.chat(messages)
    FAR->>Runner: service.chat(messages)
    Runner->>Exec: Submit task
    Exec->>Agent: chat(messages)
    Agent->>LLM: API request
    LLM-->>Agent: Response
    Agent->>Exec: Persist object state
    Exec-->>Runner: ObjectRef(result)
    Runner-->>FAR: ObjectFuture
    FAR->>Runner: future.get()
    Runner-->>FAR: Response string
    FAR-->>CLI: Response
    
    CLI->>FAR: runner.close()
    FAR->>Runner: close()
    Runner->>Exec: Cleanup
```

### 4.6 Runner Object Service Behavior

Flame 0.6 derives service behavior from the execution object type:

| Execution object | State | Autoscale | Use case |
|------------------|-------|-----------|----------|
| Object instance | Stateful | Fixed | Context-bound chat agents |
| Function/class | Stateless | Optional | Independent batch work |

Alphaseek passes a `_RemoteAgent` object instance to Runner, so the service is
always fixed and stateful. Explicit statefulness is no longer part of the Runner
service call.

### 4.7 Security Model

The remote agent runs in a sandboxed environment with restricted capabilities:

```mermaid
graph TB
    subgraph Executor["Executor Environment"]
        subgraph Sandbox["Sandboxed Working Directory"]
            WD["Working Directory<br/>(Path.cwd())"]
            SKILLS["skills/"]
            FILES["user files"]
        end
        
        subgraph Forbidden["Outside Sandbox (Forbidden)"]
            SYS["/etc, /usr, ..."]
            HOME["~/.ssh, ~/.aws, ..."]
            OTHER["Other directories"]
        end
    end
    
    AGENT["RemoteAgent"] -->|"read_fs/write_fs"| WD
    AGENT -->|"❌ blocked"| Forbidden
    
    style Sandbox fill:#90EE90
    style Forbidden fill:#FFB6C1
```

**Filesystem Restrictions:**

| Setting | `read_fs` | `write_fs` | Allowed Paths |
|---------|-----------|------------|---------------|
| `filesystem_read_only=False` | ✅ | ✅ | Working directory only |
| `filesystem_read_only=True` | ✅ | ❌ | Working directory only |
| `builtin_functions_enabled=False` | ❌ | ❌ | N/A |

**Security Guarantees:**
- **Path validation**: All paths resolved and validated against `filesystem_allowed_paths`
- **No escape**: `..` traversal and symlinks resolved before validation
- **Working directory only**: `filesystem_base_path` and `filesystem_allowed_paths` both set to `Path.cwd()`
- **Isolation**: Each executor runs in its own microVM with separate working directory

**Available Built-in Functions:**

| Function | Description | Security |
|----------|-------------|----------|
| `read_fs` | Read file contents | Sandboxed to working directory |
| `write_fs` | Write file contents | Sandboxed, can be disabled |
| `http_get` | HTTP GET request | Unrestricted (network access) |
| `http_post` | HTTP POST request | Unrestricted (network access) |
| `http_put` | HTTP PUT request | Unrestricted (network access) |
| `http_delete` | HTTP DELETE request | Unrestricted (network access) |
| `get_env` | Read environment variable | Access to executor's env |
| `load_skill` | Load skill documentation | Sandboxed to skills directory |

---

## 5. Configuration

### 5.1 Config File

```toml
# ~/.alphaseek/config.toml

[runtime]
# Mode: "local" (default) or "flame"
# - "local": JSON storage + local agent execution
# - "flame": Flame distributed storage + remote agent execution
mode = "flame"

# Application name for Flame deployment
name = "alphaseek-agent"
```

### 5.2 Flame Configuration

Required `~/.flame/flame.yaml`:

```yaml
endpoint: "grpc://localhost:8080"

cache:
  endpoint: "grpc://localhost:9090"

package:
  storage: "file:///path/to/package/storage"
  excludes:
    - ".venv"
    - "__pycache__"
    - "*.pyc"
    - ".git"

runner:
  template: "flmrun"
```

---

## 6. Error Handling

### 6.1 Error Flow

```mermaid
flowchart TD
    OP["Operation"]
    
    OP --> CHECK{"Flame Available?"}
    
    CHECK -->|Yes| TRY["Try Operation"]
    CHECK -->|No| ERROR["Raise Error"]
    
    TRY --> SUCCESS{"Success?"}
    SUCCESS -->|Yes| DONE["Return Result"]
    SUCCESS -->|No| RETRY{"Retries Left?"}
    
    RETRY -->|Yes| TRY
    RETRY -->|No| ERROR
```

### 6.2 Error Categories

| Error Type | Handling |
|------------|----------|
| **Connection failure** | Raise error |
| **Serialization error** | Log and raise |
| **Network timeout** | Retry with backoff |
| **Executor failure** | Log and raise |
| **LLM API error** | Propagate to client |

---

## 7. Testing Strategy

### 7.1 Unit Tests

```python
class TestRemoteAgentConfig:
    """Tests for RemoteAgentConfig."""

    def test_to_config_sandboxes_filesystem_to_cwd(self):
        """Test that filesystem is sandboxed to working directory."""
        provider_config = ProviderConfig(provider="openai", model="gpt-4")
        remote_config = RemoteAgentConfig(
            provider_config=provider_config,
            builtin_functions_enabled=True,
        )
        
        config = remote_config.to_config()
        
        # Filesystem restricted to working directory
        assert config._filesystem_base_path == Path.cwd()
        assert config._filesystem_allowed_paths == [Path.cwd()]
        assert config._builtin_functions_enabled == True

    def test_to_config_read_only_mode(self):
        """Test read-only filesystem mode."""
        provider_config = ProviderConfig(provider="openai", model="gpt-4")
        remote_config = RemoteAgentConfig(
            provider_config=provider_config,
            builtin_functions_enabled=True,
            filesystem_read_only=True,
        )
        
        config = remote_config.to_config()
        assert config._filesystem_read_only == True

    def test_to_config_skills_directory(self):
        """Test that skills directory is set to working directory."""
        provider_config = ProviderConfig(provider="openai", model="gpt-4")
        remote_config = RemoteAgentConfig(
            provider_config=provider_config,
            skills_enabled=True,
        )
        
        config = remote_config.to_config()
        assert config._skills_dir == Path.cwd() / "skills"
        assert config._skills_enabled == True

    def test_to_config_builtin_functions_disabled(self):
        """Test config with built-in functions disabled."""
        provider_config = ProviderConfig(provider="openai", model="gpt-4")
        remote_config = RemoteAgentConfig(
            provider_config=provider_config,
            builtin_functions_enabled=False,
        )
        
        config = remote_config.to_config()
        assert config._builtin_functions_enabled == False


class TestFlameAgentRunner:
    """Tests for FlameAgentRunner."""

    @pytest.fixture
    def mock_runner(self):
        with patch("alphaseek.flame.Runner") as mock:
            yield mock

    def test_auto_start_on_init(self, mock_runner):
        """Test that Runner auto-starts on initialization."""
        runner = FlameAgentRunner("test-agent")
        
        mock_runner.assert_called_once_with("test-agent", fail_if_exists=False)

    def test_create_agent_with_remote_config(self, mock_runner):
        """Test creating agent with RemoteAgentConfig."""
        runner = FlameAgentRunner("test-agent")
        
        provider_config = ProviderConfig(provider="openai", model="gpt-4")
        remote_config = RemoteAgentConfig(
            provider_config=provider_config,
            skills_enabled=True,
            builtin_functions_enabled=True,
        )
        
        agent = runner.create_agent(remote_config)
        
        mock_runner.return_value.service.assert_called_once()
        call_kwargs = mock_runner.return_value.service.call_args[1]
        assert call_kwargs == {}

    def test_explicit_close(self, mock_runner):
        """Test explicit close() cleanup."""
        runner = FlameAgentRunner("test-agent")
        runner.close()
        
        mock_runner.return_value.close.assert_called_once()

    def test_close_idempotent(self, mock_runner):
        """Test that close() can be called multiple times safely."""
        runner = FlameAgentRunner("test-agent")
        runner.close()
        runner.close()  # Should not raise


class TestRemoteAgent:
    """Tests for RemoteAgent on executor."""

    def test_skill_manager_auto_download(self, tmp_path, monkeypatch):
        """Test SkillManager auto-downloads when directory doesn't exist."""
        monkeypatch.chdir(tmp_path)
        skills_dir = tmp_path / "skills"
        
        # Skills directory doesn't exist
        assert not skills_dir.exists()
        
        # Mock urllib to avoid actual network calls
        with patch("urllib.request.urlopen") as mock_urlopen:
            # Create a mock zip file
            import zipfile
            import io
            
            zip_buffer = io.BytesIO()
            with zipfile.ZipFile(zip_buffer, 'w') as zf:
                zf.writestr("skills-main/web-search/SKILL.md", "# Web Search Skill")
                zf.writestr("skills-main/code-analysis/SKILL.md", "# Code Analysis Skill")
            zip_buffer.seek(0)
            
            mock_response = MagicMock()
            mock_response.read.return_value = zip_buffer.read()
            mock_response.__enter__ = MagicMock(return_value=mock_response)
            mock_response.__exit__ = MagicMock(return_value=False)
            mock_urlopen.return_value = mock_response
            
            # SkillManager should auto-download
            skill_manager = SkillManager(skills_dir)
            
            # Verify download was triggered
            mock_urlopen.assert_called_once()
            assert "xflops/skills" in mock_urlopen.call_args[0][0]

    def test_skill_manager_skip_download_if_exists(self, tmp_path, monkeypatch):
        """Test SkillManager skips download when directory exists."""
        monkeypatch.chdir(tmp_path)
        skills_dir = tmp_path / "skills"
        
        # Pre-create skills directory
        skills_dir.mkdir()
        (skills_dir / "my-skill").mkdir()
        (skills_dir / "my-skill" / "SKILL.md").write_text("# My Skill")
        
        with patch("urllib.request.urlopen") as mock_urlopen:
            # SkillManager should NOT download
            skill_manager = SkillManager(skills_dir)
            
            # Verify no download occurred
            mock_urlopen.assert_not_called()

    def test_filesystem_sandbox(self, tmp_path, monkeypatch):
        """Test that filesystem is sandboxed to working directory."""
        monkeypatch.chdir(tmp_path)
        
        provider_config = ProviderConfig(provider="openai", model="gpt-4")
        remote_config = RemoteAgentConfig(
            provider_config=provider_config,
            builtin_functions_enabled=True,
        )
        
        config = remote_config.to_config()
        
        # Should be able to read/write within working directory
        assert config._filesystem_base_path == tmp_path
        assert config._filesystem_allowed_paths == [tmp_path]
```

### 7.2 Integration Tests

```python
@pytest.mark.integration
@pytest.mark.skipif(not flame_available(), reason="Flame cluster required")
class TestFlameIntegration:
    """Integration tests requiring Flame cluster."""

    def test_remote_agent_chat(self):
        """Test full remote agent chat flow."""
        provider_config = ProviderConfig(
            provider="openai",
            model="gpt-3.5-turbo",
            api_key=os.environ["OPENAI_API_KEY"],
        )
        
        remote_config = RemoteAgentConfig(
            provider_config=provider_config,
            builtin_functions_enabled=True,
            filesystem_read_only=True,
        )
        
        runner = FlameAgentRunner("integration-test")
        try:
            agent = runner.create_agent(remote_config)
            
            messages = [Message(role="user", content="Say hello")]
            response = agent.chat(messages)
            
            assert isinstance(response, str)
            assert len(response) > 0
        finally:
            runner.close()

    def test_remote_agent_with_builtin_functions(self):
        """Test remote agent can use built-in functions."""
        provider_config = ProviderConfig(
            provider="openai",
            model="gpt-4",
            api_key=os.environ["OPENAI_API_KEY"],
        )
        
        remote_config = RemoteAgentConfig(
            provider_config=provider_config,
            builtin_functions_enabled=True,
            filesystem_read_only=False,
        )
        
        runner = FlameAgentRunner("functions-test")
        try:
            agent = runner.create_agent(remote_config)
            
            # Test file operations (sandboxed to working directory)
            messages = [Message(role="user", content="Create a file called test.txt with 'Hello World'")]
            response = agent.chat(messages)
            
            assert isinstance(response, str)
        finally:
            runner.close()

    def test_remote_agent_with_skills_auto_download(self):
        """Test remote agent auto-downloads skills from xflops/skills."""
        provider_config = ProviderConfig(
            provider="openai",
            model="gpt-4",
            api_key=os.environ["OPENAI_API_KEY"],
        )
        
        remote_config = RemoteAgentConfig(
            provider_config=provider_config,
            skills_enabled=True,  # SkillManager will auto-download
            builtin_functions_enabled=True,
        )
        
        runner = FlameAgentRunner("skills-test")
        try:
            agent = runner.create_agent(remote_config)
            
            # Agent should have access to all skills from xflops/skills
            messages = [Message(role="user", content="List available skills")]
            response = agent.chat(messages)
            
            assert isinstance(response, str)
        finally:
            runner.close()
```

---

## 8. Implementation Plan

### Phase 1: Storage Backend (Week 1)

- [ ] Implement `FlameStorageBackend` class
- [ ] Add `FlameSessionRefs` dataclass
- [ ] Implement save/load/delete operations
- [ ] Add session index management
- [ ] Write unit tests

### Phase 2: SkillManager Enhancement (Week 1)

- [x] Add auto-download logic to `SkillManager.__init__`
- [x] Implement `_download_skills()` method
- [x] Add `SKILLS_REPO` and `SKILLS_ARCHIVE_URL` constants
- [x] Write unit tests for auto-download behavior

### Phase 3: Remote Execution (Week 2)

- [x] Implement `RemoteAgentConfig` class
- [x] Implement `RemoteAgent` class
- [x] Implement `FlameAgentRunner` class
- [x] Implement `RemoteAgentService` wrapper
- [x] Add configuration support
- [x] Write unit tests

### Phase 4: Integration (Week 3)

- [x] Integrate with `SessionManager`
- [x] Integrate with `AgentManager`
- [ ] Add CLI flags for Flame mode
- [x] Write integration tests
- [x] Documentation updates

### Phase 5: Bridge Integration (Week 3)

- [x] Create `AgentExecutor` abstraction (`LocalAgentExecutor`, `FlameAgentExecutor`)
- [x] Implement `create_agent_executor()` factory function
- [x] Update `GitHubBridge` to use executor abstraction
- [x] Bridges automatically use Flame runtime when `runtime.mode = "flame"`

---

## 9. References

- [Flamepy Object Storage](https://github.com/xflops/flame/blob/main/sdk/python/src/flamepy/core/cache.py)
- [Flamepy Runner API](https://github.com/xflops/flame/blob/main/sdk/python/src/flamepy/runner/runner.py)
- [Runner API Enhancement PR #342](https://github.com/xflops/flame/pull/342) - Auto-start and fail_if_exists
- [Module Rename PR #341](https://github.com/xflops/flame/pull/341) - flamepy.rl → flamepy.runner
- [Flame Cache Design](https://github.com/xflops/flame/blob/main/docs/designs/RFE318-cache/FS.md)
- [xflops/skills Repository](https://github.com/xflops/skills) - Skills repository
- [Alphaseek Storage Backend](../../alphaseek/storage.py)
- [Alphaseek Agent Manager](../../alphaseek/agent.py)
- [Alphaseek SkillManager](../../alphaseek/skills/manager.py)
- [Alphaseek Bridge Executor](../../alphaseek/bridges/executor.py)
