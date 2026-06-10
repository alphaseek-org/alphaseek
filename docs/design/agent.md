# Design Document: Agent with Session Persistence

**Alphaseek - An Open AI Assistant with [Flame](https://github.com/xflops/flame)** 🔥

## 1. Motivation

**Background:**
Alphaseek is an Open AI Assistant built on top of [Flame](https://github.com/xflops/flame) - enhancing the core Flame framework with multi-provider support, session persistence, and a beautiful Textual-based terminal UI. Currently, the application lacks the ability to maintain conversation context across sessions. When the application is restarted, all previous conversation history is lost, leading to a poor user experience where the agent cannot reference past interactions or maintain long-term context.

Users need the ability to:
- Continue conversations across application restarts
- Reference historical interactions
- Maintain separate conversation threads for different topics
- Export or backup their conversation history

**Target:**
Build an agent system that persists conversation sessions locally, enabling:
- Automatic saving of conversation history to local storage
- Seamless restoration of previous sessions on application startup
- Support for multiple concurrent sessions with unique identifiers
- Efficient storage and retrieval of conversation data
- Privacy-first approach with all data stored locally on the user's machine

Success criteria:
- Sessions are automatically saved after each message exchange
- Users can resume their last session on application restart
- No conversation data is lost due to unexpected shutdowns (with reasonable recovery)
- Session data is stored in a human-readable format for transparency
- Performance impact of persistence is minimal (<100ms per message)

## 2. Function Specification

**Configuration:**

**Environment Variables:**
- `ALPHASEEK_API_KEY`: API key for the selected provider (can also be set in config file)
- `OPENAI_API_KEY`: OpenAI API key (alternative name for compatibility)
- `KIMI_API_KEY`: Kimi/Moonshot AI API key (provider-specific)
- `ALPHASEEK_DATA_DIR`: Base directory for all session data (default: `~/.alphaseek/sessions`)
- `ALPHASEEK_SESSION_FORMAT`: Storage format - `json` or `sqlite` (default: `json`)
- `ALPHASEEK_MAX_SESSIONS`: Maximum number of sessions to keep (default: `100`)
- `ALPHASEEK_AUTO_SAVE`: Enable automatic session saving (default: `true`)
- `ALPHASEEK_SESSION_RETENTION_DAYS`: Days to retain old sessions (default: `30`)

**Configuration File Location:** `~/.alphaseek/config.toml`

**Supported Model Providers:**
1. **OpenAI** - GPT-4o, GPT-4, o1, o3 series
2. **Anthropic** - Claude 3.5 Sonnet, Claude 3 Opus/Sonnet/Haiku
3. **Kimi (Moonshot AI)** - kimi-k2.5, moonshot-v1-8k/32k/128k
4. **Custom OpenAI-compatible APIs** - Any API following OpenAI format (Ollama, vLLM, etc.)

**Note:** All providers use a unified `AgentProvider` implementation powered by the OpenAI Agents SDK.

**API Key Setup Options:**

1. **Environment Variable (Recommended for security):**
   ```bash
   # Generic API key (provider selected in config)
   # Linux/macOS
   export ALPHASEEK_API_KEY='sk-...'
   alphaseek
   
   # Windows PowerShell
   $env:ALPHASEEK_API_KEY='sk-...'
   alphaseek
   
   # Provider-specific environment variables
   export OPENAI_API_KEY='sk-...'
   export KIMI_API_KEY='sk-...'
   ```

2. **Configuration File (Alternative):**
   ```toml
   [agent]
   provider = "openai"  # or "kimi", "anthropic", "custom"
   api_key = "sk-..."  # Not recommended - use environment variable instead
   model = "gpt-4"
   temperature = 0.7
   max_tokens = 2000
   ```

3. **Interactive Prompt (First-time setup):**
   - Prompt user to select provider (OpenAI, Kimi, etc.)
   - Prompt for API key
   - Prompt for preferred model
   - Store encrypted in system keyring (if available)
   - Fall back to config file with user confirmation

**API Key Priority Order:**
1. Provider-specific environment variable (e.g., `OPENAI_API_KEY`, `KIMI_API_KEY`)
2. Generic environment variable `ALPHASEEK_API_KEY`
3. Config file `~/.alphaseek/config.toml`
4. System keyring (if configured)
5. Interactive prompt

**Example Configuration:**

**OpenAI Configuration:**
```toml
[session]
data_dir = "~/.alphaseek/sessions"
format = "json"
max_sessions = 100
auto_save = true
retention_days = 30

[agent]
provider = "openai"
# api_key = "sk-..."  # Prefer environment variable instead
model = "gpt-4"
temperature = 0.7
max_tokens = 2000
system_prompt = "You are a helpful AI assistant."

[ui]
theme = "dark"
show_token_count = true
```

**Kimi (Moonshot AI) Configuration:**
```toml
[agent]
provider = "kimi"
# api_key = "sk-..."  # Prefer environment variable KIMI_API_KEY
model = "moonshot-v1-32k"
base_url = "https://api.moonshot.cn/v1"  # Optional, uses default if not specified
temperature = 0.7
max_tokens = 2000

[ui]
theme = "dark"
show_token_count = true
```

**Custom OpenAI-Compatible API Configuration:**
```toml
[agent]
provider = "custom"
# api_key = "..."
model = "custom-model-name"
base_url = "https://your-api-endpoint.com/v1"
temperature = 0.7
max_tokens = 2000
```

**API:**
Not applicable for this feature (internal API only).

**CLI:**
```bash
# First-time setup: configure provider, API key, and model
alphaseek --setup
# Interactive prompts:
#   1. Select provider (OpenAI, Kimi, Anthropic, Custom)
#   2. Enter API key
#   3. Select model from available models
#   4. Choose storage location (keyring, config file, env var only)

# Start with a new session (uses configured provider and model)
alphaseek

# Start with a specific provider and model (override config)
alphaseek --provider openai --model gpt-4

# Resume the last session
alphaseek --resume

# Resume a specific session by ID
alphaseek --session <session_id>

# List all saved sessions
alphaseek --list-sessions

# Delete old sessions
alphaseek --clean-sessions [--older-than <days>]

# Export a session
alphaseek --export <session_id> --output <file>

# Show current configuration
alphaseek --show-config

# Validate API key and test connection
alphaseek --validate-api-key

# List available models for configured provider
alphaseek --list-models

# Switch provider (reconfigure)
alphaseek --setup --provider kimi
```

**Other Interfaces:**
Python SDK interfaces for programmatic access:

```python
from alphaseek.session import SessionManager

# Create session manager
manager = SessionManager(data_dir="~/.alphaseek/sessions")

# Create new session
session = manager.create_session()

# Load existing session
session = manager.load_session(session_id)

# Save session
manager.save_session(session)

# List all sessions
sessions = manager.list_sessions()
```

**Scope:**

**In Scope:**
- **Multi-Provider Support:**
  - OpenAI (GPT models)
  - Kimi/Moonshot AI (moonshot-v1 models)
  - Custom OpenAI-compatible APIs
  - Provider abstraction layer for easy extensibility
- **Session Management:**
  - Local file-based session persistence (JSON format)
  - Automatic session saving after each message exchange
  - Session restoration on application startup
  - Multiple session support with unique identifiers
  - Session metadata (creation time, last modified, message count, provider info)
  - Basic session cleanup and retention policies
- **Configuration:**
  - Interactive setup wizard for provider/model selection
  - Multiple API key storage options (env, config, keyring)
  - Per-session provider configuration

**Out of Scope:**
- **Providers:**
  - Google Gemini integration (deferred to future)
  - Azure OpenAI integration (deferred to future)
- **Features:**
  - Cloud synchronization or remote storage
  - Session encryption (may be added in future)
  - Session sharing between users
  - Real-time collaboration features
  - Session merging or branching
  - Advanced search across sessions
  - Database-based storage (SQLite support deferred to future)
  - Multi-modal support (images, audio) - depends on provider capabilities

**Limitations:**
- All sessions stored locally; no built-in backup or sync
- No built-in search functionality across sessions
- Session size limited by available disk space
- No concurrent access protection for multi-process scenarios
- Recovery from corrupted session files is best-effort only

**Feature Interaction:**

**Related Features:**
- Chat UI (Textual-based interface in `main.py`)
- OpenAI Agent integration (openai-agents library)
- Future: Session search and filtering
- Future: Agent memory and context management

**Updates Required:**
- `ChatApp` class needs session management integration
- Agent initialization must load session context
- Message handling must trigger session saves
- Application shutdown must ensure final session save

**Integration Points:**
- Session data feeds into openai-agents thread context
- Textual Log widget displays historical messages from session
- Input handler triggers session updates
- Application lifecycle hooks for session management

**Compatibility:**
- Backward compatible (new installations start fresh)
- No breaking changes to existing API
- Session format versioned for future migrations

**Breaking Changes:**
None. This is a new feature with no impact on existing functionality.

## 3. Implementation Detail

**Architecture:**

```
┌─────────────────────────────────────────────────────────┐
│                     ChatApp (Textual)                    │
│  ┌────────────┐  ┌──────────────┐  ┌─────────────────┐ │
│  │   Input    │  │   Log        │  │  Status Bar     │ │
│  └────────────┘  └──────────────┘  └─────────────────┘ │
└────────────┬─────────────────────────────────────────────┘
             │
             ▼
┌─────────────────────────────────────────────────────────┐
│                   AgentManager                           │
│  ┌─────────────────────────────────────────────────┐   │
│  │         Provider Abstraction Layer               │   │
│  │  ┌──────────┐  ┌──────────┐  ┌──────────────┐  │   │
│  │  │ OpenAI   │  │   Kimi   │  │  Anthropic   │  │   │
│  │  │ Provider │  │ Provider │  │   Provider   │  │   │
│  │  └──────────┘  └──────────┘  └──────────────┘  │   │
│  │  ┌──────────────────────────────────────────┐  │   │
│  │  │      Custom Provider Support             │  │   │
│  │  └──────────────────────────────────────────┘  │   │
│  └─────────────────────────────────────────────────┘   │
└────────────┬─────────────────────────────────────────────┘
             │
             ▼
┌─────────────────────────────────────────────────────────┐
│                   SessionManager                         │
│  ┌───────────┐  ┌───────────┐  ┌──────────────────┐   │
│  │  Session  │  │  Storage  │  │  Serialization   │   │
│  │  Model    │  │  Backend  │  │  (JSON/Pickle)   │   │
│  └───────────┘  └───────────┘  └──────────────────┘   │
└────────────┬─────────────────────────────────────────────┘
             │
             ▼
┌─────────────────────────────────────────────────────────┐
│              File System Storage                         │
│  ~/.alphaseek/                                            │
│    ├── config.toml                                       │
│    └── sessions/                                         │
│        ├── metadata.json                                 │
│        ├── <session_id_1>/                              │
│        │   ├── session.json                             │
│        │   └── messages.json                            │
│        └── <session_id_2>/                              │
│            ├── session.json                              │
│            └── messages.json                             │
└─────────────────────────────────────────────────────────┘
```

**Components:**

1. **Provider Abstraction Layer**
   - Responsibilities:
     - Define common interface for all LLM providers
     - Unified implementation using OpenAI Agents SDK
     - Handle provider-specific configurations via `PROVIDER_CONFIGS`
     - Normalize responses across different providers
   - Interactions:
     - Used by AgentManager to communicate with LLMs
     - Instantiated based on config or CLI parameters
   - Implementation:
     - `BaseProvider`: Abstract base class defining provider interface
     - `AgentProvider`: Unified provider using OpenAI Agents SDK (handles all providers)

2. **SessionManager**
   - Responsibilities:
     - Create, load, save, and delete sessions
     - Manage session lifecycle and metadata
     - Handle session serialization/deserialization
     - Implement retention policies
   - Interactions:
     - Used by AgentManager to persist conversation state
     - Reads/writes to file system storage

3. **Session (Data Model)**
   - Responsibilities:
     - Store session metadata (id, timestamps, title)
     - Store message history
     - Store agent configuration (including provider info)
   - Interactions:
     - Serialized by SessionManager
     - Passed to AgentManager for context restoration

4. **AgentManager**
   - Responsibilities:
     - Initialize and manage agent instance with selected provider
     - Integrate session data with conversation threads
     - Coordinate message exchange with session updates
     - Switch providers dynamically if needed
   - Interactions:
     - Consumes Session data to restore context
     - Uses Provider abstraction to send messages
     - Notifies SessionManager of updates

5. **ConfigManager**
   - Responsibilities:
     - Load and validate configuration from multiple sources
     - Manage API keys (env vars, config file, keyring)
     - Handle provider-specific configuration
     - Provide interactive setup wizard
   - Interactions:
     - Used by AgentManager to initialize providers
     - Reads from environment, config file, and keyring

6. **StorageBackend**
   - Responsibilities:
     - Abstract interface for storage operations
     - Implement file-based storage (JSON)
     - Handle file I/O and error recovery
   - Interactions:
     - Used by SessionManager for persistence

**Data Structures:**

```python
@dataclass
class Message:
    """Represents a single message in a conversation."""
    role: Literal["user", "assistant", "system"]
    content: str
    timestamp: datetime
    metadata: dict[str, Any] = field(default_factory=dict)

@dataclass
class ProviderConfig:
    """Configuration for an LLM provider."""
    provider: Literal["openai", "kimi", "anthropic", "custom"]
    model: str
    api_key: str | None = None  # Loaded from env or keyring
    base_url: str | None = None  # For custom providers
    temperature: float = 0.7
    max_tokens: int = 2000
    system_prompt: str = "You are a helpful AI assistant."
    extra_params: dict[str, Any] = field(default_factory=dict)
    
    @classmethod
    def from_config(cls, config: dict) -> "ProviderConfig":
        """Load provider config from configuration dictionary."""
        pass

@dataclass
class Session:
    """Represents a conversation session."""
    id: str  # UUID
    title: str  # Auto-generated or user-defined
    created_at: datetime
    updated_at: datetime
    messages: list[Message]
    provider_config: ProviderConfig  # Provider and model info
    metadata: dict[str, Any] = field(default_factory=dict)
    
    def to_dict(self) -> dict:
        """Serialize session to dictionary."""
        pass
    
    @classmethod
    def from_dict(cls, data: dict) -> "Session":
        """Deserialize session from dictionary."""
        pass

@dataclass
class SessionMetadata:
    """Lightweight metadata for session listing."""
    id: str
    title: str
    provider: str
    model: str
    created_at: datetime
    updated_at: datetime
    message_count: int
    size_bytes: int

# Provider abstraction
from abc import ABC, abstractmethod

class BaseProvider(ABC):
    """Abstract base class for LLM providers."""
    
    def __init__(self, config: ProviderConfig):
        self.config = config
    
    @abstractmethod
    async def send_message(self, messages: list[Message]) -> AsyncIterator[tuple[int, str]]:
        """Send messages and stream response."""
        pass
    
    @abstractmethod
    def validate_api_key(self) -> bool:
        """Validate API key with the provider."""
        pass
    
    @abstractmethod
    def list_models(self) -> list[str]:
        """List available models for this provider."""
        pass

# All providers use a single unified implementation
class AgentProvider(BaseProvider):
    """Unified provider using OpenAI Agents SDK.
    
    Supports all OpenAI-compatible APIs through a single implementation:
    - OpenAI (default)
    - Anthropic Claude
    - Kimi/Moonshot AI
    - Custom APIs (Ollama, vLLM, etc.)
    """
    
    async def send_message(self, messages: list[Message]) -> AsyncIterator[tuple[int, str]]:
        # Implementation using OpenAI Agents SDK with Runner.run_streamed()
        pass
```

**JSON Storage Schema:**

`~/.alphaseek/sessions/<session_id>/session.json`:
```json
{
  "id": "550e8400-e29b-41d4-a716-446655440000",
  "title": "Discussion about Python design patterns",
  "created_at": "2026-02-01T10:30:00Z",
  "updated_at": "2026-02-01T11:45:00Z",
  "provider_config": {
    "provider": "openai",
    "model": "gpt-4",
    "base_url": null,
    "temperature": 0.7,
    "max_tokens": 2000,
    "system_prompt": "You are a helpful AI assistant.",
    "extra_params": {}
  },
  "metadata": {
    "version": "1.0",
    "tags": ["python", "design-patterns"]
  }
}
```

Example with Kimi provider:
```json
{
  "id": "661f9511-e29b-41d4-a716-446655440001",
  "title": "AI capabilities discussion",
  "created_at": "2026-02-01T14:20:00Z",
  "updated_at": "2026-02-01T15:30:00Z",
  "provider_config": {
    "provider": "kimi",
    "model": "moonshot-v1-32k",
    "base_url": "https://api.moonshot.cn/v1",
    "temperature": 0.7,
    "max_tokens": 2000,
    "system_prompt": "You are a helpful AI assistant.",
    "extra_params": {}
  },
  "metadata": {
    "version": "1.0",
    "tags": ["ai", "kimi"]
  }
}
```

`~/.alphaseek/sessions/<session_id>/messages.json`:
```json
{
  "messages": [
    {
      "role": "user",
      "content": "What are some common Python design patterns?",
      "timestamp": "2026-02-01T10:30:00Z",
      "metadata": {}
    },
    {
      "role": "assistant",
      "content": "Here are some common Python design patterns...",
      "timestamp": "2026-02-01T10:30:15Z",
      "metadata": {
        "model": "gpt-4",
        "tokens_used": 150
      }
    }
  ]
}
```

**Provider Implementation Details:**

All providers use a unified `AgentProvider` class powered by the OpenAI Agents SDK:

1. **Unified Agent Architecture:**
   - Uses `OpenAIChatCompletionsModel` or `OpenAIResponsesModel` based on endpoint
   - Single codebase handles all OpenAI-compatible APIs
   - Provider-specific configurations in `PROVIDER_CONFIGS` dict
   - Automatic tool/function calling via `FunctionTool`

2. **Provider-Specific Configurations:**
   - **OpenAI**: Default base URL, supports gpt-4o, o1, o3 models
   - **Anthropic**: Claude models via compatible API
   - **Kimi**: Thinking mode disabled for tool calling via `extra_body`
   - **Custom**: User-provided base_url for any OpenAI-compatible API

**Provider Selection Algorithm:**
```python
from alphaseek.providers.agent_provider import PROVIDER_CONFIGS, AgentProvider

SUPPORTED_PROVIDERS = ["openai", "kimi", "anthropic", "custom"]

def get_provider(config: ProviderConfig, function_manager=None) -> BaseProvider:
    """Factory function to create provider instance."""
    if config.provider not in SUPPORTED_PROVIDERS:
        raise ValueError(f"Unknown provider: {config.provider}")
    
    # All providers use the unified AgentProvider
    return AgentProvider(config, function_manager)
```

**API Key Resolution:**
```python
def resolve_api_key(provider: str, config: dict) -> str:
    """Resolve API key from multiple sources in priority order."""
    # 1. Provider-specific environment variable
    env_var = f"{provider.upper()}_API_KEY"
    if key := os.getenv(env_var):
        return key
    
    # 2. Generic environment variable
    if key := os.getenv("ALPHASEEK_API_KEY"):
        return key
    
    # 3. Config file
    if key := config.get("agent", {}).get("api_key"):
        return key
    
    # 4. System keyring
    try:
        import keyring
        if key := keyring.get_password("alphaseek", provider):
            return key
    except ImportError:
        pass
    
    # 5. Interactive prompt
    return prompt_for_api_key(provider)
```

**Algorithms:**

1. **Session Restoration:**
   ```
   function restore_session(session_id):
       1. Load session metadata from session.json
       2. Load messages from messages.json
       3. Reconstruct Session object
       4. Initialize agent with historical context
       5. Return Session object
   
   Time complexity: O(n) where n = number of messages
   Space complexity: O(n) for message storage in memory
   ```

2. **Auto-save Strategy:**
   ```
   function auto_save_session(session):
       1. Check if auto_save is enabled
       2. Create debounced save operation (wait 1s for more changes)
       3. Serialize session to JSON
       4. Write atomically (write to temp file, then rename)
       5. Update metadata index
   
   Debouncing prevents excessive I/O during rapid message exchanges
   ```

3. **Session Cleanup:**
   ```
   function cleanup_old_sessions(retention_days):
       1. Load all session metadata
       2. Filter sessions older than retention_days
       3. Sort by last_updated (oldest first)
       4. Keep up to max_sessions most recent
       5. Delete remaining sessions
   
   Runs on application startup or manual trigger
   ```

**Edge Cases and Error Handling:**
- Corrupted session files: Log error, attempt to recover messages, create new session if unrecoverable
- Disk full: Catch write errors, notify user, disable auto-save until space available
- Permission errors: Fall back to temp directory or notify user
- Concurrent access: Use file locking or atomic operations (rename)
- Invalid JSON: Log error, attempt to restore from backup if available

**System Considerations:**

**Performance:**
- Session loading: < 100ms for sessions with < 1000 messages
- Auto-save: < 50ms (async, non-blocking)
- Debounced saves reduce I/O during rapid message exchanges
- Lazy loading for message history (load on demand)
- Memory usage: Keep only active session in memory
- Provider response times:
  - OpenAI: Typically 1-3 seconds for streaming responses
  - Kimi: Similar to OpenAI (1-3 seconds)
  - Local models (future): Depends on hardware
- Provider switching: Instantaneous (just changes API endpoint)

**Scalability:**
- Support for 100+ sessions per user
- Individual sessions up to 10,000 messages
- Total storage: Limited by disk space (est. 1MB per 1000 messages)
- Graceful degradation with large sessions (pagination, lazy loading)

**Reliability:**
- **Session Persistence:**
  - Atomic file writes prevent corruption (write to temp, then rename)
  - Automatic recovery from partial writes
  - Periodic auto-save prevents data loss
  - Graceful handling of missing or corrupted files
  - Session versioning for future migrations
- **Provider Reliability:**
  - Retry logic for transient API failures (3 retries with exponential backoff)
  - Graceful degradation if provider is unavailable
  - Timeout handling (30 seconds default)
  - Informative error messages for API errors
  - Session data preserved even if API call fails
  - Option to switch provider mid-session if one is down

**Resource Usage:**
- Memory: ~5-10 MB per active session (depending on message count)
- Disk: ~1 KB per message (JSON format)
- CPU: Minimal (JSON serialization is fast)
- I/O: Debounced writes minimize disk operations

**Security:**
- **API Key Protection:**
  - Prefer environment variables over config files
  - Config file should have restricted permissions (chmod 600)
  - Never log or display API keys
  - Option to use system keyring for secure storage
  - Warn users if API key is stored in config file
- **Session Data:**
  - All data stored locally on user's machine
  - File permissions: User-only read/write (chmod 600)
  - No sensitive data transmitted over network (except to OpenAI API)
  - Future: Optional encryption at rest for session data
  - Session IDs use UUIDs (non-guessable)
- **Network:**
  - HTTPS only for OpenAI API communication
  - No telemetry or analytics data sent anywhere
  - Validate SSL certificates

**Observability:**
- Log session creation, loading, and saving operations
- Track session sizes and message counts
- Monitor save operation duration
- Alert on save failures or corrupted sessions
- Metrics: sessions_created, sessions_loaded, save_errors

**Operational:**
- Zero-configuration for basic use (sensible defaults)
- Configuration file optional
- Manual cleanup command available
- Export/import for backup purposes
- Directory structure is human-readable

**Dependencies:**

**External Dependencies:**
- **Core:**
  - `openai` (>= 1.0): OpenAI API client (used by multiple providers)
  - `textual` (>= 7.5.0): Terminal UI framework
  - `httpx` (>= 0.24): HTTP client for API requests
  - `aiohttp` (optional): Alternative async HTTP client

- **Provider Support:**
  - `openai-agents` (>= 0.7.0): OpenAI agent functionality
  - OpenAI-compatible providers (Kimi) use standard `openai` SDK
  - `anthropic` (future): Anthropic Claude API client

- **Configuration & Storage:**
  - `keyring` (optional): Secure API key storage in system keyring
  - `tomli` / `tomli-w`: TOML configuration file parsing
  - `pydantic` (>= 2.0): Data validation and settings management

- **Python Standard Library:**
  - `json`: Session serialization
  - `pathlib`: File system operations
  - `uuid`: Session ID generation
  - `datetime`: Timestamp handling
  - `dataclasses`: Data models
  - `os`: Environment variable access
  - `abc`: Abstract base classes for provider interface

**Internal Dependencies:**
- None (this is a foundational feature)

**Version Requirements:**
- Python >= 3.13 (as specified in pyproject.toml)

## 4. Use Cases

**Basic Use Cases:**

**Example 1: First-Time Setup with Provider and Model Selection**
- User installs Alphaseek
- User runs: `alphaseek` or `alphaseek --setup` for the first time
- System starts interactive setup wizard:

```
Welcome to Alphaseek! Let's set up your AI assistant.

Step 1: Select your LLM provider
  [1] OpenAI (GPT-4, GPT-3.5)
  [2] Kimi/Moonshot AI (moonshot-v1 models)
  [3] Anthropic (Claude) [Coming soon]
  [4] Custom (OpenAI-compatible API)
  
Choice: 2

Step 2: Enter your Kimi API key
You can get an API key from: https://platform.moonshot.cn/
API Key: sk-...

Validating API key... ✓ Valid

Step 3: Select a model
Available models:
  [1] moonshot-v1-8k (Fast, 8K context)
  [2] moonshot-v1-32k (Balanced, 32K context) [Recommended]
  [3] moonshot-v1-128k (Large context, 128K tokens)
  
Choice: 2

Step 4: Where should we store your API key?
  [1] System keyring (Most secure - recommended)
  [2] Config file at ~/.alphaseek/config.toml (Convenient but less secure)
  [3] Don't save (I'll use environment variable KIMI_API_KEY)
  
Choice: 1

✓ Configuration saved!
✓ API key stored in system keyring
✓ Provider: Kimi (moonshot-v1-32k)

Starting Alphaseek...
```

- Expected outcome: User can immediately start chatting with their chosen provider and model

**Example 2: Starting a New Conversation**
- User launches Alphaseek for the first time
- System creates a new session with generated UUID
- User types: "What is Python's GIL?"
- Agent responds with explanation
- Session is auto-saved with 2 messages (user + assistant)
- Session title is auto-generated from first message: "Python's GIL"
- Expected outcome: New session directory created at `~/.alphaseek/sessions/<uuid>/`

**Example 2: Resuming Last Conversation**
- User launches Alphaseek (default behavior: resume last session)
- System loads most recent session from disk
- Chat Log displays previous message history
- User continues conversation: "Can you give me an example?"
- Agent has context from previous messages and provides relevant example
- Session is updated and auto-saved
- Expected outcome: Seamless continuation of conversation with full context

**Example 3: Managing Multiple Sessions**
- User has multiple ongoing conversations
- User runs: `alphaseek --list-sessions`
- System displays:
  ```
  ID: 550e8400... | Python's GIL              | 2026-02-01 10:30 | 15 messages
  ID: 661f9511... | Machine Learning Basics   | 2026-01-30 14:20 | 32 messages
  ID: 772fa622... | Web Development Tips      | 2026-01-28 09:15 | 8 messages
  ```
- User runs: `alphaseek --session 661f9511...`
- System loads the Machine Learning session
- Expected outcome: User can work on multiple topics in separate sessions

**Example 4: Session Cleanup**
- User has accumulated 150 sessions over several months
- User runs: `alphaseek --clean-sessions --older-than 30`
- System:
  1. Finds all sessions older than 30 days
  2. Keeps 100 most recent sessions (based on config)
  3. Deletes 50 oldest sessions
  4. Displays: "Cleaned up 50 sessions, freed 25 MB"
- Expected outcome: Old sessions are removed, disk space is freed

**Advanced Use Cases:**

**Example 5: Exporting Conversation for Sharing**
- User wants to share interesting conversation with colleague
- User runs: `alphaseek --export 550e8400... --output conversation.json`
- System exports session to human-readable JSON file
- User can share or archive the file
- Expected outcome: Portable conversation export in standard format

**Example 6: Recovery from Application Crash**
- User is mid-conversation when application crashes
- User restarts Alphaseek
- System detects incomplete session save
- System recovers last successfully saved state
- Only the last message (if unsaved) is lost
- Expected outcome: Minimal data loss, conversation can continue

**Example 7: Custom Session Naming**
- User starts conversation about multiple topics
- Session title auto-generated from first message may not be representative
- User can update session metadata:
  ```python
  session.title = "Q1 2026 Project Planning"
  session.metadata["tags"] = ["planning", "q1-2026"]
  ```
- Expected outcome: Better organization and findability of sessions

**Example 8: Switching Between Providers**
- User has OpenAI configured by default
- User wants to try Kimi for a specific conversation
- User runs: `alphaseek --provider kimi --model moonshot-v1-32k`
- System checks for Kimi API key:
  - If not found, prompts: "Kimi API key not found. Enter API key:"
  - User enters key
  - System asks to save it (keyring/config/env only)
- System starts new session with Kimi provider
- Conversation proceeds using Kimi model
- Each session remembers which provider it was created with
- Expected outcome: Different sessions can use different providers seamlessly

**Example 9: Listing Sessions with Provider Info**
- User has conversations with multiple providers
- User runs: `alphaseek --list-sessions`
- System displays:
  ```
  ID          | Title                    | Provider | Model            | Updated      | Messages
  ─────────────────────────────────────────────────────────────────────────────────────────────────
  550e8400... | Python's GIL             | openai   | gpt-4           | Feb 01 10:30 | 15
  661f9511... | Machine Learning Basics  | kimi     | moonshot-v1-32k | Jan 30 14:20 | 32
  772fa622... | Web Development Tips     | openai   | gpt-3.5-turbo   | Jan 28 09:15 | 8
  883fb733... | AI Ethics Discussion     | kimi     | moonshot-v1-8k  | Jan 25 16:45 | 22
  ```
- User can see which provider/model was used for each session
- Expected outcome: Clear visibility into provider usage across sessions

## 5. References

**Related Documents:**
- Alphaseek Architecture Overview (TBD)
- OpenAI Agents Integration Guide (TBD)
- Textual UI Design Document (TBD)

**External References:**
- **Provider APIs:**
  - [OpenAI API Documentation](https://platform.openai.com/docs/api-reference)
  - [OpenAI Agents Library](https://github.com/openai/openai-agents)
  - [Kimi/Moonshot AI API Documentation](https://platform.moonshot.cn/docs)
  - [Anthropic Claude API](https://docs.anthropic.com/claude/reference/getting-started-with-the-api)
- **Frameworks & Tools:**
  - [Textual Framework Documentation](https://textual.textualize.io/)
  - [Python Keyring Library](https://github.com/jaraco/keyring)
  - [Pydantic Documentation](https://docs.pydantic.dev/)
- **Standards:**
  - [JSON Schema Specification](https://json-schema.org/)
  - [TOML Configuration Format](https://toml.io/)
  - [OpenAI API Compatibility](https://platform.openai.com/docs/api-reference/making-requests)

**Implementation References:**
- `main.py`: ChatApp implementation (entry point)
- `alphaseek/session.py`: SessionManager implementation
- `alphaseek/agent/executor.py`: AgentExecutor implementation
- `alphaseek/providers/`: Provider implementations
  - `alphaseek/providers/base.py`: BaseProvider abstract class
  - `alphaseek/providers/agent_provider.py`: Unified AgentProvider (handles all providers)
  - `alphaseek/providers/factory.py`: Provider factory function
- `alphaseek/config.py`: Config implementation
- `alphaseek/storage.py`: StorageBackend implementation
- `alphaseek/cli.py`: CLI commands and bridge integration
- `alphaseek/setup_cli.py`: Full-screen setup wizard
- `tests/`: Test suite (480+ tests)

**Related Standards:**
- XDG Base Directory Specification (for config/data directory locations)
- ISO 8601 (timestamp format)
- RFC 4122 (UUID specification)
