# Alphaseek Project Structure

```
alphaseek/
│
├── 📄 .gitignore                    # Git ignore patterns
├── 📄 .python-version               # Python version specification
├── 📄 LICENSE                       # Project license
├── 📄 pyproject.toml               # Project configuration & dependencies
├── 📄 uv.lock                      # Dependency lock file
│
├── 📄 main.py                      # Main application entry point (Textual UI)
├── 📄 README.md                    # Comprehensive user documentation
├── 📄 QUICKSTART.md                # 5-minute getting started guide
├── 📄 IMPLEMENTATION_SUMMARY.md    # Technical implementation overview
├── 📄 PROJECT_STRUCTURE.md         # This file
│
├── 📁 alphaseek/                    # Main package
│   ├── 📄 __init__.py             # Package initialization & exports
│   ├── 📄 models.py               # Data models (Message, Session, SessionMetadata)
│   ├── 📄 storage.py              # Storage backends (JSONStorageBackend)
│   ├── 📄 session.py              # SessionManager for CRUD operations
│   ├── 📄 agent.py                # AgentManager for OpenAI integration
│   ├── 📄 config.py               # Configuration management
│   └── 📄 cli.py                  # Command-line interface
│
├── 📁 docs/                        # Documentation
│   ├── 📁 design/                 # Design and technical docs
│   │   ├── 📄 agent.md            # Design specification
│   │   ├── 📄 PROJECT_STRUCTURE.md
│   │   ├── 📄 IMPLEMENTATION_SUMMARY.md
│   │   ├── 📄 PROVIDER_IMPLEMENTATION.md
│   │   ├── 📄 CHANGES_SUMMARY.md
│   │   ├── 📄 DEEPSEEK_ADDED.md
│   │   └── 📄 UNIFIED_COMMAND.md
│   ├── 📁 bugs/                   # Bug fix documentation
│   │   ├── 📄 README.md           # Bug fix guidelines
│   │   └── 📄 BUGFIX_CONFIG_SAVE.md
│   └── 📁 templates/              # Documentation templates
│       └── 📄 design.md           # Design document template
│
├── 📁 examples/                    # Usage examples
│   ├── 📄 basic_usage.py          # Basic API usage example
│   ├── 📄 resume_session.py       # Session resumption example
│   └── 📄 config_example.toml     # Configuration template
│
└── 📁 tests/                       # Test suite
    ├── 📄 __init__.py             # Test package init
    └── 📄 test_models.py          # Unit tests for data models

Generated at runtime (in user's home directory):
~/.alphaseek/
├── 📄 config.toml                 # User configuration (optional)
└── 📁 sessions/                   # Session storage
    ├── 📁 <session-uuid-1>/
    │   ├── 📄 session.json       # Session metadata
    │   └── 📄 messages.json      # Message history
    └── 📁 <session-uuid-2>/
        ├── 📄 session.json
        └── 📄 messages.json
```

## Module Descriptions

### Core Package (`alphaseek/`)

| File | Purpose | Lines | Key Classes/Functions |
|------|---------|-------|----------------------|
| `models.py` | Data structures | ~200 | Message, Session, SessionMetadata |
| `storage.py` | Persistence layer | ~350 | StorageBackend, JSONStorageBackend |
| `session.py` | Session management | ~250 | SessionManager |
| `agent.py` | AI agent integration | ~200 | AgentManager, MockAgent |
| `config.py` | Configuration system | ~250 | Config |
| `cli.py` | Command-line interface | ~400 | CLI commands |
| `__init__.py` | Package exports | ~20 | Public API |

### Application Files

| File | Purpose | Lines | Description |
|------|---------|-------|-------------|
| `main.py` | Textual UI application | ~300 | ChatApp with session integration |
| `pyproject.toml` | Project metadata | ~25 | Dependencies, scripts, build config |

### Documentation

| File | Purpose | Words | Description |
|------|---------|-------|-------------|
| `README.md` | User guide | ~1,500 | Complete usage documentation |
| `QUICKSTART.md` | Quick start | ~500 | 5-minute setup guide |
| `IMPLEMENTATION_SUMMARY.md` | Tech overview | ~2,000 | Implementation details |
| `PROJECT_STRUCTURE.md` | This file | ~400 | Project organization |
| `docs/design/agent.md` | Design spec | ~5,000 | Original design document |

### Examples

| File | Purpose | Lines | Description |
|------|---------|-------|-------------|
| `basic_usage.py` | Basic API example | ~80 | Creating and using sessions |
| `resume_session.py` | Resume example | ~90 | Loading existing sessions |
| `config_example.toml` | Config template | ~40 | All configuration options |

### Tests

| File | Purpose | Lines | Description |
|------|---------|-------|-------------|
| `test_models.py` | Model tests | ~150 | Unit tests for data models |

## Module Dependencies

```
main.py
  └─ alphaseek.{agent, config, session}
       └─ alphaseek.{models, storage}

alphaseek.cli
  └─ alphaseek.{agent, config, session}

alphaseek.session
  └─ alphaseek.{config, models, storage}

alphaseek.agent
  └─ alphaseek.{config, models}
  └─ openai_agent (external)

alphaseek.storage
  └─ alphaseek.models

alphaseek.config
  └─ tomllib, tomli_w, keyring (external, optional)
```

## Entry Points

### User Entry Points
1. **`python main.py`** - Launch Textual UI
2. **`python -m alphaseek.cli`** - Run CLI commands
3. **`from alphaseek import ...`** - Programmatic API

### System Entry Points (after install)
- **`alphaseek`** - CLI command (via pyproject.toml scripts)

## Key Design Patterns

### 1. **Separation of Concerns**
- Models (data) ← Storage (persistence) ← Session (management) ← Agent (AI) ← UI (presentation)

### 2. **Dependency Injection**
- Config and storage backends can be injected for testing
- AgentManager accepts session objects

### 3. **Abstract Interfaces**
- `StorageBackend` ABC allows multiple implementations
- Currently: JSONStorageBackend (implemented), SQLite (future)

### 4. **Factory Pattern**
- `Session.create_new()` for session creation
- `Config.load()` for configuration loading

### 5. **Strategy Pattern**
- Multiple API key sources (env, file, keyring)
- Priority-based selection

### 6. **Observer Pattern**
- Session save callbacks for notifications
- `session_manager.register_save_callback()`

## Data Flow Examples

### Creating a New Session
```
User → CLI/UI → SessionManager.create_session()
                    ↓
                Session.create_new() (with UUID)
                    ↓
                JSONStorageBackend.save_session()
                    ↓
                File System (~/.alphaseek/sessions/<uuid>/)
```

### Sending a Message
```
User Input → ChatApp.on_input_submitted()
                ↓
            AgentManager.send_message()
                ↓
            OpenAI API (external)
                ↓
            Session.add_message() (user + assistant)
                ↓
            SessionManager.save_session() (debounced)
                ↓
            JSONStorageBackend._atomic_write()
                ↓
            File System (atomic: temp → rename)
```

### Loading a Session
```
User → main.py --resume
         ↓
     SessionManager.get_last_session()
         ↓
     SessionManager.list_sessions() (sorted by updated_at)
         ↓
     JSONStorageBackend.load_session()
         ↓
     File System → session.json + messages.json
         ↓
     Session object with full history
         ↓
     AgentManager.set_session() (restore context)
         ↓
     ChatApp displays history
```

## File Size Estimates

### Installed Package
- Python code: ~2,500 lines (~100 KB)
- Documentation: ~10,000 words (~150 KB)
- Total: ~250 KB

### Runtime Data
- Config file: ~1 KB
- Session metadata: ~500 bytes/session
- Messages: ~1 KB per message
- Example: 100 sessions × 50 messages = ~5 MB

## Configuration Files

### Development
- `.python-version` - Python version (3.13)
- `pyproject.toml` - Project metadata
- `uv.lock` - Locked dependencies
- `.gitignore` - Ignore patterns

### Runtime (User's Home)
- `~/.alphaseek/config.toml` - User configuration
- `~/.alphaseek/sessions/` - Session storage

## Testing

### Current Coverage
- ✓ Data models (Message, Session, SessionMetadata)
- ✗ Storage backend (TODO)
- ✗ Session manager (TODO)
- ✗ Agent manager (TODO)
- ✗ Configuration (TODO)
- ✗ Integration tests (TODO)

### Test Structure
```
tests/
├── test_models.py       # Data model tests
├── test_storage.py      # TODO: Storage tests
├── test_session.py      # TODO: Session management tests
├── test_agent.py        # TODO: Agent tests
├── test_config.py       # TODO: Configuration tests
└── test_integration.py  # TODO: End-to-end tests
```

## Future Structure

As the project grows, consider:

```
alphaseek/
├── core/               # Core data structures
│   ├── models.py
│   └── exceptions.py
├── storage/            # Storage backends
│   ├── base.py        # Abstract backend
│   ├── json.py        # JSON implementation
│   └── sqlite.py      # Future: SQLite
├── agent/              # Agent integrations
│   ├── openai.py      # OpenAI integration
│   └── mock.py        # Mock agent
├── ui/                 # User interfaces
│   ├── textual.py     # Textual UI
│   └── web.py         # Future: Web UI
└── utils/              # Utilities
    ├── config.py
    └── logging.py
```

---

**Last Updated**: 2026-02-01  
**Project Version**: 0.1.0  
**Total Files**: 19  
**Total Lines**: ~2,500+
