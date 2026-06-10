# Function Manager Design

**Date:** 2026-02-02  
**Status:** 📋 Planned  
**Purpose:** Introduce FunctionManager to provide built-in functions for AI agents

---

## 1. Motivation

### Background

Alphaseek currently has a Skills system for custom workflows, but lacks built-in function primitives for common operations. This creates several problems:

**Current Limitations:**
- No built-in function primitives for common operations (filesystem, HTTP, database)
- Each skill must implement basic operations (file I/O, etc.) independently
- No standardized way to provide core functionality
- Redundant implementations across skills

**User Pain Points:**
- Cannot ask "What's in my README.md?" without custom skill
- Skills become complex when needing basic operations
- No clear separation between primitives and workflows
- Difficult to test and maintain skill implementations

**Example Problem:**
```python
# Current: Each skill implements file I/O itself
class WeatherSkill:
    def get_weather(self, location):
        # Skill must handle file I/O directly
        cache_file = Path(".cache") / f"weather_{location}.json"
        if cache_file.exists():
            with open(cache_file) as f:
                data = json.load(f)
        # ... more custom implementation
```

### Target

**Primary Goals:**
1. **Introduce FunctionManager** - Central manager for built-in function primitives
2. **Establish Two-Layer Architecture:**
   - **Functions Layer:** Low-level primitives (read_fs, write_fs, http_get, etc.)
   - **Skills Layer:** High-level workflows that leverage functions
3. **Verify Interface Design** - Use read_fs/write_fs as example functions
4. **Enable Dual Usage:**
   - AI can call functions directly (via OpenAI function calling)
   - Skills can use functions as building blocks

**Success Criteria:**
- FunctionManager provides simple, clear interface: `register()`, `execute()`, `get_schemas()`
- read_fs/write_fs functions work end-to-end with OpenAI provider
- Skills can use FunctionManager to simplify their implementations
- Architecture supports easy addition of new functions (http_get, db_query, etc.)

**Architecture Vision:**

```
┌─────────────────────────────────────────────────────┐
│                     Skills Layer                     │
│  (High-level workflows, domain logic)               │
│                                                      │
│  Example: "weather" skill                           │
│  • Parses location from user input                  │
│  • Calls external weather API                       │
│  • Uses write_fs() to cache results                 │
│  • Formats response for user                        │
└─────────────────────────────────────────────────────┘
                        ↓ uses
┌─────────────────────────────────────────────────────┐
│                   Functions Layer                    │
│  (Low-level primitives, built-in capabilities)      │
│                                                      │
│  Provided by FunctionManager:                       │
│  • read_fs() - Read files                           │
│  • write_fs() - Write files                         │
│  • http_get() - Make HTTP requests (future)         │
│  • db_query() - Query database (future)             │
└─────────────────────────────────────────────────────┘
```

---

## 2. Function Specification

### Configuration

**Config Schema (`alphaseek/config.py`):**

```python
@dataclass
class Config:
    # ... existing fields ...
    
    # Built-in functions settings
    builtin_functions_enabled: bool = True
    filesystem_base_path: Path = field(default_factory=Path.cwd)
    filesystem_allowed_paths: list[Path] = field(default_factory=list)
    filesystem_read_only: bool = False
```

**TOML Configuration (`~/.alphaseek/config.toml`):**

```toml
[functions]
enabled = true

[functions.filesystem]
base_path = "."  # Workspace root
read_only = false
allowed_paths = [
    ".",
    "~/Documents",
]
```

**Environment Variables:**
- `ALPHASEEK_FUNCTIONS_ENABLED`: Enable/disable built-in functions (default: true)
- `ALPHASEEK_FILESYSTEM_BASE_PATH`: Base path for filesystem operations
- `ALPHASEEK_FILESYSTEM_READ_ONLY`: Set filesystem to read-only mode

### API

**FunctionManager Interface:**

```python
class FunctionManager:
    """Manages built-in functions for AI agents."""
    
    def register(
        name: str,
        description: str,
        parameters: dict[str, Any],
        implementation: Callable,
    ) -> None:
        """Register a new function.
        
        Args:
            name: Unique function name
            description: Human-readable description
            parameters: JSON Schema for parameters (OpenAI format)
            implementation: Callable that executes the function
        """
    
    def execute(name: str, arguments: dict[str, Any]) -> dict[str, Any]:
        """Execute a function by name.
        
        Args:
            name: Function name
            arguments: Function arguments
            
        Returns:
            Result dictionary with at minimum {"success": bool}
        """
    
    def get_schemas() -> list[dict[str, Any]]:
        """Get function schemas for OpenAI API.
        
        Returns:
            List of function schemas in OpenAI format
        """
    
    def list_functions() -> list[str]:
        """List all registered function names."""
    
    def has_function(name: str) -> bool:
        """Check if function exists."""
```

**Function Implementation Signature:**

```python
def function_impl(config: Config, **kwargs) -> dict[str, Any]:
    """Standard function implementation signature.
    
    Args:
        config: Configuration object
        **kwargs: Function-specific arguments
        
    Returns:
        Result dictionary with:
        - success: bool (required)
        - error: str (if success=False)
        - ... other result fields
    """
```

### CLI

No new CLI commands required. Functions are used internally by:
1. AI (automatically via OpenAI function calling)
2. Skills (programmatically via FunctionManager)

### Scope

**In Scope (Phase 1):**
- FunctionManager core implementation
- Function registration and execution interface
- OpenAI function calling integration
- Filesystem functions (read_fs, write_fs) as examples
- Path validation and security
- Integration with OpenAI provider
- Integration with Skills system
- Configuration options
- Unit and integration tests

**Out of Scope (Future Phases):**
- Additional function categories (HTTP, database, git, shell)
- User confirmation prompts for destructive operations
- Audit logging for function calls
- Function result caching
- Streaming support for large results
- Support for other providers (Kimi, DeepSeek)
- Web UI for function management
- Function marketplace/registry

**Limitations:**
- Initial implementation focuses on OpenAI provider only
- Synchronous execution only (no async support in Phase 1)
- Single function call per LLM turn (no batch execution)
- File size limits for read_fs (practical limits based on LLM context)

### Feature Interaction

**Related Features:**

1. **Skills System:**
   - Skills will leverage FunctionManager as building blocks
   - FunctionManager passed to SkillManager via dependency injection
   - Skills check for function availability before using

2. **Provider System:**
   - OpenAI provider receives FunctionManager
   - Provider exposes functions to LLM via OpenAI function calling
   - Provider executes functions when LLM requests them

3. **Configuration System:**
   - New configuration section for function settings
   - Inherits existing config loading mechanism

**Updates Required:**

1. **`alphaseek/agent.py` (AgentManager):**
   - Create FunctionManager instance
   - Pass to provider during initialization
   - Pass to SkillManager if skills enabled

2. **`alphaseek/providers/openai_provider.py`:**
   - Accept FunctionManager in constructor
   - Include function schemas in API calls
   - Handle function_call responses
   - Execute functions via FunctionManager

3. **`alphaseek/skills/manager.py` (SkillManager):**
   - Accept FunctionManager via `set_function_manager()`
   - Pass to skills during instantiation

**Integration Points:**

```
AgentManager
    ↓ creates
FunctionManager
    ├─→ passed to → OpenAI Provider (for AI function calls)
    └─→ passed to → SkillManager → Skills (as primitives)
```

**Compatibility:**
- ✅ Backward Compatible: Existing skills continue to work without changes
- ✅ Existing configurations unaffected (new config section optional)
- ✅ No breaking changes to provider interface
- ✅ Functions are opt-in via configuration

**Breaking Changes:**
- None

---

## 3. Implementation Detail

### Architecture

**System Overview:**

```
┌─────────────────────────────────────────────────────────────┐
│                       Alphaseek Agent                         │
│  ┌────────────────────────────────────────────────────────┐ │
│  │              AgentManager (agent.py)                   │ │
│  │  • Orchestrates Skills and Functions                   │ │
│  │  • Sends messages to LLM provider                      │ │
│  │  • Handles responses and executions                    │ │
│  └────────────────────────────────────────────────────────┘ │
│            │                                │                │
│            ↓                                ↓                │
│  ┌──────────────────────┐      ┌────────────────────────┐  │
│  │  FunctionManager     │      │   SkillManager         │  │
│  │  (functions/)        │◄─────┤   (skills/)            │  │
│  │                      │ uses │                        │  │
│  │  Core Primitives:    │      │  High-level Workflows: │  │
│  │  • read_fs           │      │  • Weather skill       │  │
│  │  • write_fs          │      │  • Code analyzer       │  │
│  │  • http_get (future) │      │  • Git assistant       │  │
│  │  • db_query (future) │      │  (leverage functions)  │  │
│  │                      │      │                        │  │
│  │  Interface:          │      │  Interface:            │  │
│  │  • register()        │      │  • execute_skill()     │  │
│  │  • execute()         │      │  • load_skill()        │  │
│  │  • get_schemas()     │      │  • list_skills()       │  │
│  └──────────────────────┘      └────────────────────────┘  │
│            │                                                 │
└────────────┼─────────────────────────────────────────────────┘
             │
             ↓
    ┌─────────────────┐
    │   OpenAI API    │
    │  (Function Call │
    │    Support)     │
    └─────────────────┘
```

**Key Relationships:**

1. **Functions ← Skills:** Skills call functions as primitives
   - Weather skill uses `http_get()` to fetch data
   - Weather skill uses `write_fs()` to cache results
   - Code skill uses `read_fs()` to analyze files

2. **FunctionManager ← Provider:** Provider exposes functions to LLM
   - Converts function definitions to OpenAI schema
   - Routes function calls to implementations
   - Returns results to LLM

### Components

**1. FunctionManager (`alphaseek/functions/manager.py`)**

Central manager for built-in functions.

**Responsibilities:**
- Register built-in functions with schemas
- Provide function schemas to providers
- Execute functions by name
- Query available functions

**Interface:**
```python
class FunctionManager:
    def __init__(self, config: Config)
    def register(name, description, parameters, implementation)
    def execute(name, arguments) -> dict
    def get_schemas() -> list[dict]
    def list_functions() -> list[str]
    def has_function(name) -> bool
```

**2. Filesystem Functions (`alphaseek/functions/filesystem.py`)**

Implements filesystem operations.

**Responsibilities:**
- Read files from filesystem
- Write files to filesystem
- Validate paths for security
- Handle encoding

**Interface:**
```python
def read_fs(config: Config, path: str, encoding: str = "utf-8") -> dict
def write_fs(config: Config, path: str, content: str, encoding: str = "utf-8", create_dirs: bool = True) -> dict
def _validate_path(config: Config, path: Path) -> Path
```

**3. OpenAI Provider Integration (`alphaseek/providers/openai_provider.py`)**

Updated to support function calling.

**Responsibilities:**
- Accept FunctionManager in constructor
- Include function schemas in API requests
- Detect function_call responses
- Execute functions via FunctionManager
- Return results to LLM

**Changes:**
```python
class OpenAIProvider(BaseProvider):
    def __init__(self, config: ProviderConfig, function_manager: FunctionManager | None = None)
    def send_message(self, messages: list[Message]) -> list[str]
        # Pass functions to OpenAI API
        # Handle function_call responses
        # Execute via function_manager.execute()
```

**4. AgentManager Integration (`alphaseek/agent.py`)**

Orchestrates functions and skills.

**Responsibilities:**
- Create FunctionManager instance
- Pass to provider
- Pass to SkillManager

**Changes:**
```python
class AgentManager:
    def __init__(self, config, session, skill_manager):
        self.function_manager = FunctionManager(config)
        self._provider = self._initialize_provider()  # Pass function_manager
        if self.skill_manager:
            self.skill_manager.set_function_manager(self.function_manager)
```

### Data Structures

**Function Registration:**

```python
{
    "name": "read_fs",
    "description": "Read contents of a file from the filesystem",
    "parameters": {
        "type": "object",
        "properties": {
            "path": {
                "type": "string",
                "description": "Path to the file to read"
            }
        },
        "required": ["path"]
    },
    "implementation": <callable>
}
```

**Function Result:**

```python
{
    "success": True,  # or False
    "error": "Error message",  # if success=False
    # ... function-specific result fields
}
```

**Example read_fs Result:**

```python
{
    "success": True,
    "path": "README.md",
    "content": "# Alphaseek\n\n...",
    "size": 1245,
    "encoding": "utf-8"
}
```

### Algorithms

**Path Validation Algorithm:**

```python
def _validate_path(config: Config, path: Path) -> Path:
    """Validate path is within allowed paths.
    
    Security checks:
    1. Resolve to absolute path (handles .., symlinks)
    2. Check against allowed_paths list
    3. Raise ValueError if outside allowed paths
    """
    base_path = config.filesystem_base_path
    allowed_paths = config.filesystem_allowed_paths or [base_path]
    
    # Make absolute
    if not path.is_absolute():
        path = base_path / path
    
    # Resolve (follows symlinks, resolves ..)
    resolved = path.resolve()
    
    # Check allowed
    for allowed_path in allowed_paths:
        try:
            resolved.relative_to(allowed_path.resolve())
            return resolved  # OK
        except ValueError:
            continue
    
    raise ValueError(f"Path outside allowed paths")
```

**Function Execution Flow:**

```
User: "What's in README.md?"
  ↓
AgentManager.send_message()
  ↓
Provider.send_message(messages, functions=schemas)
  ↓
OpenAI API (decides to call read_fs)
  ↓
Provider detects function_call in response
  ↓
function_manager.execute("read_fs", {"path": "README.md"})
  ↓
read_fs(config, path="README.md")
  ├─ _validate_path() - security check
  ├─ file_path.read_text() - read file
  └─ return {"success": True, "content": "...", ...}
  ↓
Provider sends result back to OpenAI
  ↓
OpenAI formats final response
  ↓
User sees: "Here's your README: ..."
```

### System Considerations

**Performance:**
- Function execution overhead: < 50ms for read_fs (small files)
- Path validation: < 5ms
- API round-trip: ~1-2 seconds (includes model processing)
- Total: ~2-3 seconds per function call

**Scalability:**
- Functions are stateless (scales horizontally)
- No persistent state in FunctionManager
- File I/O limited by disk speed
- Future: Add caching layer for repeated reads

**Reliability:**
- All errors caught and returned as {"success": False, "error": "..."}
- No uncaught exceptions escape to provider
- Atomic file writes (future: temp file + rename)
- Graceful degradation if function unavailable

**Resource Usage:**
- Memory: ~1MB per FunctionManager instance
- File reads: Limited by available memory (practical limit: 10MB per file)
- No background threads or processes
- Minimal CPU usage

**Security:**
- Path validation prevents directory traversal
- Symlink resolution prevents escaping allowed paths
- Read-only mode available
- No arbitrary code execution
- Future: Audit logging for all operations

**Observability:**
- Structured logging: `[FUNCTION-MANAGER] Registered function: read_fs`
- Execution logging: `[FUNCTION-MANAGER] Executing: read_fs({'path': '...'})`
- Error logging: `[FUNCTION-MANAGER] Error executing read_fs: ...`
- Debug mode via `alphaseek -v`

**Operational:**
- No deployment changes required
- No database migrations
- Configuration is optional (sane defaults)
- Backward compatible with existing installations

### Dependencies

**External Dependencies:**
- None (uses Python standard library only)

**Internal Dependencies:**
- `alphaseek.config.Config` - Configuration system
- `alphaseek.providers.base.BaseProvider` - Provider interface
- `alphaseek.models.Message` - Message data model

**Version Requirements:**
- Python 3.13+ (existing requirement)
- No new package dependencies

---

## 4. Use Cases

### Basic Use Cases

#### Use Case 1: AI Reads File Directly

**Description:** User asks AI to read a file, AI uses read_fs function directly.

**Workflow:**
1. User: "What's in my README.md?"
2. AgentManager sends message to provider
3. Provider includes function schemas in OpenAI API call
4. OpenAI decides to call `read_fs` function
5. Provider executes: `function_manager.execute("read_fs", {"path": "README.md"})`
6. Function reads file and returns content
7. Provider sends result to OpenAI
8. OpenAI generates formatted response

**Expected Outcome:**
```
Here's what's in your README.md:

# Alphaseek
An Open AI Assistant with session persistence...

The README describes Alphaseek as an open AI assistant that provides
persistent chat sessions across multiple LLM providers.
```

**Code Flow:**
```python
# Behind the scenes:
result = function_manager.execute("read_fs", {"path": "README.md"})
# Returns: {"success": True, "content": "# Alphaseek\n...", "size": 1245}
```

#### Use Case 2: AI Writes File Directly

**Description:** User asks AI to create a file.

**Workflow:**
1. User: "Create a Python script that prints hello world"
2. OpenAI decides to call `write_fs` function
3. Function executes: `write_fs(config, path="hello.py", content="print('Hello, World!')\n")`
4. File is created
5. OpenAI formats success response

**Expected Outcome:**
```
✓ I've created hello.py with the following content:

```python
print('Hello, World!')
```

You can run it with: `python hello.py`
```

#### Use Case 3: Skill Uses Functions

**Description:** Weather skill leverages filesystem functions for caching.

**Workflow:**
1. User: "Get weather for Austin"
2. AgentManager detects weather skill call
3. WeatherSkill executes:
   ```python
   # Try to read cache
   result = self.function_manager.execute("read_fs", {
       "path": ".cache/weather/austin.json"
   })
   
   if not result.get("success"):
       # Cache miss - fetch from API
       weather = self._fetch_from_api("Austin")
       
       # Write to cache
       self.function_manager.execute("write_fs", {
           "path": ".cache/weather/austin.json",
           "content": json.dumps(weather)
       })
   ```
4. Skill returns formatted weather data

**Expected Outcome:**
```
Weather in Austin, TX:
🌤️ 72°F (22°C), Partly Cloudy
Humidity: 45%
Wind: 5 mph

(Cached data used for faster response)
```

### Advanced Use Cases

#### Use Case 4: Skill Composition with Multiple Functions

**Description:** Code analysis skill uses multiple functions to analyze a project.

**Workflow:**
```python
class CodeAnalyzerSkill:
    def analyze_project(self, path: str):
        # List Python files
        files_result = self.fm.execute("list_fs", {
            "path": path,
            "pattern": "*.py",
            "recursive": True
        })
        
        analysis = {}
        for file_info in files_result["entries"]:
            # Read each file
            content_result = self.fm.execute("read_fs", {
                "path": file_info["path"]
            })
            
            # Analyze content
            analysis[file_info["path"]] = self._analyze_code(
                content_result["content"]
            )
        
        # Write analysis report
        self.fm.execute("write_fs", {
            "path": ".analysis/report.json",
            "content": json.dumps(analysis, indent=2)
        })
        
        return analysis
```

**Benefits:**
- Skill doesn't implement file I/O itself
- Uses standardized, secure functions
- Easier to test and maintain

#### Use Case 5: Security - Path Validation

**Description:** Attempt to read file outside allowed paths is blocked.

**Workflow:**
1. User (malicious): "Read /etc/passwd"
2. AI calls: `read_fs(path="/etc/passwd")`
3. Path validation detects path outside allowed paths
4. Function returns: `{"success": False, "error": "Path outside allowed paths"}`
5. AI responds to user explaining the restriction

**Expected Outcome:**
```
I cannot read that file because it's outside the allowed paths.
I can only access files within the workspace directory.
```

#### Use Case 6: Read-Only Mode

**Description:** Configuration sets filesystem to read-only, preventing writes.

**Configuration:**
```toml
[functions.filesystem]
read_only = true
```

**Workflow:**
1. User: "Create a file called test.txt"
2. AI calls: `write_fs(path="test.txt", content="...")`
3. Function checks `config.filesystem_read_only`
4. Returns: `{"success": False, "error": "Filesystem is in read-only mode"}`
5. AI explains to user

**Expected Outcome:**
```
I cannot create files because the filesystem is in read-only mode.
This is a security setting configured by your administrator.
```

---

## 5. References

### Related Documents

**Design Documents:**
- `docs/design/FUNCTION_EXECUTION.md` - Skill function execution (legacy pattern)
- `docs/design/PROVIDER_IMPLEMENTATION.md` - Provider architecture
- `docs/design/skills.md` - Skills system overview
- `docs/templates/design.md` - This template

**Project Documentation:**
- `AGENTS.md` - AI agent guidance
- `README.md` - User documentation
- `QUICKSTART.md` - Getting started guide

### External References

**Standards:**
- [OpenAI Function Calling Documentation](https://platform.openai.com/docs/guides/function-calling)
- [JSON Schema Specification](https://json-schema.org/)

**Implementation References:**
- [OpenAI Python SDK](https://github.com/openai/openai-python)
- [Python pathlib documentation](https://docs.python.org/3/library/pathlib.html)

### Implementation References

**Code Locations (To Be Created):**
- `alphaseek/functions/manager.py` - FunctionManager implementation
- `alphaseek/functions/filesystem.py` - Filesystem functions
- `alphaseek/providers/openai_provider.py` - Provider integration (modified)
- `alphaseek/agent.py` - AgentManager integration (modified)

**Test Files (To Be Created):**
- `tests/test_function_manager.py` - FunctionManager unit tests
- `tests/test_filesystem_functions.py` - Filesystem function tests
- `tests/test_function_integration.py` - Integration tests

**Example Files:**
- `examples/function_usage.py` - Example function usage (future)
- `examples/skill_with_functions.py` - Example skill using functions (future)

---

**Document History:**
- 2026-02-02: Initial design (refactored to template format)
- Status: Planned (Phase 1 implementation pending)
