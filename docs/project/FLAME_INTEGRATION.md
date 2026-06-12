# Flame Integration

**How Alphaseek Integrates with [Flame](https://github.com/xflops/flame)**

> **Flamepy Version:** 0.3.0  
> **Last Updated:** 2026-02-11

---

## Overview

Alphaseek is built on top of the [Flame](https://github.com/xflops/flame) project, extending it with additional features for a complete AI assistant experience.

## The Relationship

```
┌─────────────────────────────────────────┐
│   Flame (github.com/xflops/flame)       │
│   - Distributed runtime platform        │
│   - Object cache (Arrow Flight)         │
│   - Tool execution services             │
│   - Agent API for service invocation    │
└──────────────┬──────────────────────────┘
               │
               ▼
┌─────────────────────────────────────────┐
│   Alphaseek (this project)               │
│   + Multi-provider LLM support          │
│   + Distributed session persistence     │
│   + Local agent execution               │
│   + Daily analysis publishing daemon    │
│   + Configuration management            │
└─────────────────────────────────────────┘
```

## What Flame Provides

The [Flame](https://github.com/xflops/flame) project provides:

### Core Runtime
- **Distributed execution**: Run code on remote executors
- **Object cache**: Persist objects via Arrow Flight protocol
- **Application lifecycle**: Package, deploy, and manage applications

### flamepy SDK (v0.3.0)
- **`flamepy.runner.Runner`**: Flame capability for remote Python execution; Alphaseek does not use it to host agents
- **`flamepy.agent.Agent`**: Invoke pre-registered agent services
- **`flamepy.core`**: Object storage (`put_object`, `get_object`, `update_object`)
- **`flamepy.FlameError`**: Structured error handling with error codes

## What Alphaseek Adds

Alphaseek extends Flame with:

### 1. Multi-Provider Support
- **OpenAI** - GPT-4, GPT-3.5 Turbo
- **Kimi/Moonshot AI** - moonshot-v1 models
- **DeepSeek** - deepseek-chat, deepseek-coder
- **Custom** - Any OpenAI-compatible API
- Provider abstraction layer for easy extensibility

### 2. Session Persistence
- Automatic session saving
- JSON-based local storage
- Session restoration across restarts
- Multiple concurrent sessions
- Session export and management

### 3. Daily Publishing Daemon
- Generates daily AI industry analysis reports
- Writes Jekyll-ready Markdown posts
- Runs as the default CLI bridge
- Skips already-published report dates

### 4. Configuration Management
- Multiple API key storage options
- Provider-specific configuration
- Environment variable support
- Secure keyring integration
- Interactive setup wizard

### 5. Enhanced Features
- Session listing and filtering
- Session cleanup and retention
- Provider switching
- Model selection
- Export functionality

### 6. Agent Skills Integration
- Support for Agent Skills specification
- Extensible skill management system

## Architecture

### Flame Layer (Runtime)
```python
# Flame provides distributed runtime and cache capabilities
from flamepy import FlameError, FlameErrorCode
from flamepy.core import put_object, get_object, update_object, ObjectRef

# Store objects in distributed cache
ref = put_object(session_id, data)
data = get_object(ref)
```

### Alphaseek Layer (Enhancement)
```python
# Alphaseek adds LLM providers, session management, and UI
from alphaseek.agent import AgentExecutor
from alphaseek.agent.storage import AgentStorageBackend
from alphaseek.config import Config

# High-level agent execution runs locally
config = Config.load()
executor = AgentExecutor(config, session)
for choice_idx, chunk, is_complete in executor.send_message("Hello"):
    print(chunk, end="")

# Distributed session storage (uses Flame cache internally)
backend = AgentStorageBackend()
backend.save_session(session)
loaded = backend.load_session(session_id)
```

## Why This Separation?

### Flame's Role
- **Focus**: Core AI capabilities
- **Stability**: Foundational framework
- **Reusability**: Can be used by many projects
- **Simplicity**: Clean, minimal API

### Alphaseek's Role
- **Focus**: Publishing workflow and practical agent features
- **Flexibility**: Multiple providers and configurations
- **Persistence**: Long-term conversation management
- **Interface**: Backend daemon and bridge integrations

## Integration Points

### 1. Local Agent Execution
Alphaseek's `AgentExecutor` runs agent conversations locally. Flame is not used
to host the root agent or team member agents:
```python
# alphaseek/agent/executor.py
from alphaseek.agent import AgentExecutor

executor = AgentExecutor(config, session_id=session.id)
for choice_idx, chunk, is_complete in executor.send_message("Hello"):
    ...
```

### 2. Distributed Session Storage
Alphaseek's `AgentStorageBackend` uses Flame's object cache:
```python
# alphaseek/agent/storage.py
from flamepy.core import put_object, get_object, update_object, ObjectRef

class AgentStorageBackend(StorageBackend):
    def save_session(self, session: Session) -> None:
        # Store metadata and messages in Flame cache
        refs.metadata_ref = put_object(session.id, session.to_dict())
        refs.messages_ref = put_object(session.id, messages_data)
    
    def load_session(self, session_id: str) -> Session:
        metadata = get_object(refs.metadata_ref)
        messages_data = get_object(refs.messages_ref)
        return Session.from_dict(metadata, messages)
```

### 3. Flame-Backed Tools
Alphaseek still uses `flamepy` for tool integrations such as `run_script`,
which executes Python code through Flame flmexec instead of a local subprocess.

### 4. Error Handling
Alphaseek wraps Flame errors in domain-specific tool/storage exceptions where
those integrations call Flame:
```python
from flamepy import FlameError, FlameErrorCode

try:
    ref = put_object(session_id, data)
except FlameError as e:
    ...
```

## Benefits of This Architecture

### For Users
- ✅ Best of both worlds - Flame's power + Alphaseek's features
- ✅ Reliable core with enhanced capabilities
- ✅ Flexible and extensible
- ✅ Beautiful user experience

### For Developers
- ✅ Clear separation of concerns
- ✅ Flame updates benefit Alphaseek automatically
- ✅ Can contribute to either project
- ✅ Easy to understand and extend

### For the Ecosystem
- ✅ Flame can focus on core AI capabilities
- ✅ Alphaseek can focus on user experience
- ✅ Other projects can build on Flame too
- ✅ Shared improvements benefit all

## Dependencies

```toml
[project]
name = "alphaseek"
dependencies = [
    # Flame SDK (distributed runtime)
    "flamepy @ git+https://github.com/xflops/flame.git#subdirectory=sdk/python",
    
    # HTTP
    "httpx>=0.24.0",
    
    # LLM providers
    "openai>=1.0.0",
    
    # Configuration
    "tomli>=2.0.0",
    "tomli-w>=1.0.0",
    # ... other dependencies
]
```

### Flame Configuration

Alphaseek requires a Flame configuration file (`~/.flame/flame.yaml`):

```yaml
endpoint: "grpc://localhost:8080"

cache:
  endpoint: "grpc://localhost:9090"

package:
  storage: "file:///path/to/packages"
  excludes:
    - ".venv"
    - "__pycache__"
    - ".git"

runner:
  template: "flmrun"
```

## Future Integration

As Flame evolves, Alphaseek will:
- ✅ Adopt new Flame features automatically
- ✅ Provide Alphaseek-specific enhancements
- ✅ Maintain backward compatibility
- ✅ Contribute improvements back to Flame

## Learn More

- **Flame Project**: https://github.com/xflops/flame
- **Flamepy SDK**: https://github.com/xflops/flame/tree/main/sdk/python
- **Flame Runtime Design**: [docs/design/flame-runtime.md](../design/flame-runtime.md) for Flame-backed tools and storage
- **Alphaseek Documentation**: See this repository's docs/

---

**Alphaseek** 🪵 fuels the **Flame** 🔥  
Together they create something amazing! ✨
