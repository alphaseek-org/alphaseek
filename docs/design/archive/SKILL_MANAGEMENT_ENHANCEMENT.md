# Design Document: Skill Management Enhancement

> **Status**: ✅ **Implemented** - This document describes the current discovery-based skill management approach used in Alphaseek. The `--install-skill` and `--uninstall-skill` commands have been removed in favor of automatic discovery from configured paths.

## 1. Motivation

**Background:**

The current skill management system in Alphaseek implements a comprehensive approach with installation, registry support, caching, and complex lifecycle management. This adds significant complexity for the common use case where users simply want to use skills stored in local directories.

Current pain points:
- **Complexity**: Users must "install" skills even when they're already on disk
- **Installation friction**: Skills require explicit installation steps before use
- **Path confusion**: `.alphaseek` directory is automatically added to `allowed_paths`, creating implicit behavior
- **Over-engineering**: Registry, caching, and installation mechanisms are rarely used in practice
- **Discovery overhead**: Skills must be in specific installed locations

The fundamental issue is that the system was designed around a "download and install" workflow when most users simply want to:
1. Place skill folders in a directory
2. Have them automatically discovered and available
3. Use them immediately without installation

**Target:**

Simplify skill management to focus on **discovery and loading** rather than installation:

**Goals:**
1. **Zero-installation model**: Skills are discovered and loaded from configured directories without explicit installation
2. **Decoupled security**: Discovery paths separate from filesystem allowed_paths
   - Skills loaded via **internal privileged functions** (not filesystem functions)
   - Agent filesystem access controlled separately via `allowed_paths`
3. **Default discovery path**: Skills discovered from `./skills` by default (project-local)
4. **Explicit configuration**: Remove implicit `.alphaseek` from `allowed_paths` - users control all agent access
5. **Simplified configuration**: Reduce configuration surface area to essential options
6. **Performance**: Skill discovery adds <20ms to startup (down from current <50ms target)

**Success Criteria:**
- Skills work immediately when placed in `./skills` (zero configuration)
- Skills can be discovered from ANY path (not restricted by `allowed_paths`)
- Skills loaded via internal Alphaseek functions (bypasses filesystem function restrictions)
- Agent filesystem access controlled independently via `allowed_paths`
- No `alphaseek --install-skill` command needed for local skills
- `filesystem_allowed_paths` does not include `.alphaseek` by default
- Installation/registry code removed entirely (not optional)
- Clean, simple implementation without legacy compatibility

## 2. Function Specification

**Configuration:**

**Default Behavior (Zero Configuration):**
```python
# Default skill discovery path:
[
    Path.cwd() / "skills",                    # Project-local skills only
]

# Default filesystem_allowed_paths (NO .alphaseek):
[
    Path.cwd(),                               # Current working directory
]

# IMPORTANT: Discovery paths are INDEPENDENT of allowed_paths
# - Skills loaded via internal Alphaseek functions (not restricted by allowed_paths)
# - Agent filesystem functions controlled by allowed_paths
# - Skills in ~/cursor/skills can be discovered even if not in allowed_paths
```

**Configuration File:** `~/.alphaseek/config.toml`

```toml
[skills]
# Enable skills system globally
enabled = true

# Skills discovery paths (default: ["./skills"])
# These are INDEPENDENT of filesystem allowed_paths
# Skills are loaded via internal Alphaseek functions
discovery_paths = [
    "./skills"                 # Project-local skills (default)
]

# Optional: Maximum skill size validation (MB)
max_skill_size = 100

# Optional: Skill loading timeout (seconds)
load_timeout = 30

[functions.filesystem]
# Base path for filesystem functions (default: current directory)
base_path = "."

# Allowed paths for AGENT filesystem access
# This controls what the agent can read/write during conversations
# This is SEPARATE from skill discovery paths
# NOTE: .alphaseek is NOT automatically added
allowed_paths = [
    ".",                       # Project root
]

read_only = false

# Example: Adding Cursor skills (they can be discovered from anywhere)
# [skills]
# discovery_paths = ["./skills", "~/.cursor/skills"]
# 
# [functions.filesystem]
# allowed_paths = ["."]  # Agent access - independent of skill paths
#
# Note: Skills from ~/.cursor/skills are discovered and work
# But agent cannot access files in ~/.cursor/skills unless added to allowed_paths
```

**Important: Discovery Paths Are Independent of Allowed Paths**

Skills discovery and agent filesystem access are **separate concerns**:

1. **Skill Discovery (`discovery_paths`)**:
   - Where Alphaseek looks for SKILL.md files
   - Skills loaded via **internal privileged functions** (not filesystem functions)
   - Skills can be discovered from ANY path (not restricted by `allowed_paths`)
   - Alphaseek reads SKILL.md directly using pathlib

2. **Agent Filesystem Access (`allowed_paths`)**:
   - Controls what files the **agent** can access during conversations
   - Used by filesystem functions (read_file, write_file, etc.)
   - Only matters if skills reference files the agent should access
   - Completely independent of where skills are loaded from

**Example - Skills Outside Agent Access:**
```toml
[skills]
discovery_paths = ["./skills", "~/.cursor/skills"]

[functions.filesystem]
allowed_paths = ["."]  # Agent can only access project root
```

**What works:**
- ✅ Skills from `./skills` discovered and loaded
- ✅ Skills from `~/.cursor/skills` discovered and loaded
- ✅ Agent can access files in `.` (project root) via filesystem functions
- ✅ Agent can access skill files via `load_skill()` function (any location)

**Using load_skill() for Skill Files:**
Skills can reference their own files, and the agent accesses them via the `load_skill()` function:

```markdown
# In SKILL.md:
When user asks for a template:
1. Load template: `load_skill("my-skill", "templates/foo.txt")`
2. Customize and use the template
```

The agent can load files from skills in `~/.cursor/skills` or any discovery path using `load_skill()`, regardless of `allowed_paths`.

**When you DON'T need to add skill paths to allowed_paths:**
- Skills reference their own files (use `load_skill()` instead)
- Skills provide instructions only
- Most common case: no additional configuration needed

**When you DO need to add paths to allowed_paths:**
- Agent needs to access arbitrary files in that directory (not skill-specific)
- Skills reference external files outside their own directory
- Rare case: usually `load_skill()` is sufficient

**CLI:**

**Simplified Skill Commands:**

```bash
# List discovered skills (no installation required)
alphaseek --list-skills

# List skills with details
alphaseek --list-skills --verbose

# Show skill details
alphaseek --show-skill <skill-id>

# Validate a skill directory
alphaseek --validate-skill <path>

# Refresh skill discovery cache
alphaseek --refresh-skills

# Show skill discovery paths
alphaseek --show-skill-paths
```

**Removed Commands:**
```bash
# REMOVED (no longer available):
# alphaseek --install-skill <path|url|id>
# alphaseek --uninstall-skill <skill-id>
# alphaseek --update-skill <skill-id>
# alphaseek --search-skills <query>
```

**Note for Alpha Users:**
If you have skills in `~/.alphaseek/skills/` from previous installations, manually add them to your config:
```toml
[skills]
discovery_paths = [
    "~/.alphaseek/skills",  # Your previously installed skills
    "~/.cursor/skills",
    "./skills"
]
```

**Built-in Function:**

**`load_skill(name: str, path: str | None = None) -> dict`**

A built-in function exposed to the agent for accessing skill files during conversations. Returns a Result-like dictionary for better error handling.

**Parameters:**
- `name` (str): The skill name or ID (e.g., "python-refactoring" or "core/testing")
- `path` (str | None): Optional path to a file within the skill directory
  - If `None`: Returns the content of SKILL.md
  - If provided: Returns the content of the file at that relative path within the skill directory

**Returns:**
A dictionary with Result-like structure:

**Success:**
```python
{
    "ok": True,
    "content": "file content here...",
    "error": None
}
```

**Failure:**
```python
{
    "ok": False,
    "content": None,
    "error": "error message"  # e.g., "Skill 'foo' not found", "File 'bar.txt' not found in skill"
}
```

**Error Messages:**
- `"Skill '{name}' not found"` - Skill not discovered
- `"File '{path}' not found in skill '{name}'"` - File doesn't exist
- `"Path '{path}' attempts to escape skill directory"` - Path traversal attempt
- `"Permission denied reading '{path}'"` - File read error

**Examples:**

```python
# Get skill instructions (SKILL.md content)
result = load_skill("python-refactoring")
if result["ok"]:
    instructions = result["content"]
    # Use instructions...
else:
    print(f"Error: {result['error']}")

# Get a template file from the skill
result = load_skill("python-refactoring", "templates/class_template.py")
if result["ok"]:
    template = result["content"]
    # Use template...
else:
    print(f"Failed to load template: {result['error']}")

# Skill not found
result = load_skill("nonexistent-skill")
# Returns: {"ok": False, "content": None, "error": "Skill 'nonexistent-skill' not found"}

# File not found in skill
result = load_skill("python-refactoring", "missing.txt")
# Returns: {"ok": False, "content": None, "error": "File 'missing.txt' not found in skill 'python-refactoring'"}

# Compact usage pattern
content = load_skill("my-skill", "template.py").get("content")
if content:
    # Use content...
```

**Security:**
- **Path validation**: Only files within the skill directory can be accessed (no path traversal)
- **No allowed_paths needed**: Skills can be in any discovery path, function accesses them directly
- **Read-only**: This function only reads files, cannot write or modify
- **Skill scope**: Can only access files within discovered skill directories
- **Error safety**: Returns error information instead of raising exceptions

**Use Cases:**
- Agent needs to read a template file from a skill
- Agent wants to re-read skill instructions dynamically
- Skills with multiple supporting files (templates, examples, configs)
- No need to add skill directories to `allowed_paths`
- Better error handling than `None` return values

**Implementation Notes:**
- This function is part of the built-in functions system (like `read_file`, `write_file`)
- Uses the skill manager to resolve skill names to paths
- Validates that requested files are within the skill directory (security)
- Returns Result-like dict: `{"ok": bool, "content": str | None, "error": str | None}`
- Graceful error handling: no exceptions, detailed error messages

**Design Rationale - Result Pattern:**

Why return a dict instead of just the content or `None`?

1. **Better Error Information**: Returning `None` loses context about why the operation failed
   - Was the skill not found?
   - Was the file missing?
   - Was there a permission error?
   
2. **Rust-Inspired Pattern**: Similar to Rust's `Result<T, E>` type
   - `{"ok": True, "content": "...", "error": None}` ≈ `Ok(T)`
   - `{"ok": False, "content": None, "error": "..."}` ≈ `Err(E)`

3. **Agent-Friendly**: LLMs can check `result["ok"]` and handle errors appropriately
   ```python
   if result["ok"]:
       use(result["content"])
   else:
       handle_error(result["error"])
   ```

4. **No Exceptions**: Avoids exception handling complexity in agent code

5. **JSON-Serializable**: Dict format works well with JSON-based function calling

**API:**

**SkillManager Simplified Interface:**

```python
class SkillManager:
    """Manages skill discovery and loading (no installation)."""
    
    def __init__(
        self,
        discovery_paths: list[Path] | None = None,
        max_skill_size_mb: int = 100,
    ):
        """Initialize skill manager.
        
        Args:
            discovery_paths: Paths to discover skills from
            max_skill_size_mb: Maximum skill size for validation
        """
    
    def discover_skills(self) -> dict[str, Skill]:
        """Discover all skills from discovery paths.
        
        Returns:
            Dictionary mapping skill IDs to Skill objects
        """
    
    def get_skill(self, skill_id: str) -> Skill | None:
        """Get a discovered skill by ID.
        
        Args:
            skill_id: Skill ID
            
        Returns:
            Skill object or None if not found
        """
    
    def list_skills(self, enabled_only: bool = False) -> list[Skill]:
        """List discovered skills.
        
        Args:
            enabled_only: If True, only return enabled skills
            
        Returns:
            List of discovered skills
        """
    
    def validate_skill(self, skill_path: Path) -> tuple[bool, list[str]]:
        """Validate a skill directory.
        
        Args:
            skill_path: Path to skill directory
            
        Returns:
            Tuple of (is_valid, validation_messages)
        """
    
    def get_enabled_skills_context(self) -> str:
        """Get context string for enabled skills to inject into agent.
        
        Returns:
            Formatted string with skill instructions
        """
```

**Removed Components:**
- `SkillRegistry` class - Deleted entirely (including all registry code)
- `SkillsIndex` class - Deleted entirely (no persistence)
- `SkillManager.install()` - Deleted (skills discovered, not installed)
- `SkillManager.update()` - Deleted (no version management)
- `SkillManager.uninstall()` - Deleted (skills removed by deleting directory)
- `SkillManager._save_index()` - Deleted (no index to save)
- `SkillManager._load_index()` - Deleted (no index to load)

**Scope:**

**In Scope:**
- Remove installation workflow entirely
- Automatic discovery from configured paths
- Skill validation and loading
- Remove `.alphaseek` from default `allowed_paths`
- Add `${base_path}/skills` to default discovery
- Simplified configuration and CLI
- Remove registry, caching, and index code
- Documentation updates

**Out of Scope:**
- Registry/remote skill downloading (removed entirely)
- Skill versioning and dependency management
- Skill marketplace or catalog
- Automatic skill updates
- Skill signing or security features
- Installation workflow (removed entirely)
- Skill caching infrastructure (removed entirely)

**Limitations:**
- Skills must be manually placed in discovery directories
- No automatic skill updates or version checking
- No central skill discovery mechanism
- Skills with conflicting IDs: later discovery path wins (no conflict resolution UI)
- **Skills use internal loading**: Skills loaded via internal functions, but if skills reference files, those files must be in `allowed_paths` for agent to access them

**Feature Interaction:**

**Related Features:**
- **Filesystem Functions**: Skills discovered from `${filesystem_base_path}/skills` need filesystem access
- **Configuration System**: Simplified skills configuration in `config.toml`
- **Agent Context**: Skills inject instructions into agent system prompt
- **Session Management**: Skills remain session-agnostic (global configuration)

**Updates Required:**
1. **Config Module (`config.py`)**:
   - Remove `.alphaseek` from default `filesystem_allowed_paths` (lines 80-84, 99-103, 272-282)
   - Remove skills environment variable processing from `_apply_env_vars()`
   - Update skills configuration loading (config file only)
   - Add `${base_path}/skills` to default discovery

2. **Skill Manager (`skills/manager.py`)**:
   - Remove installation methods: `install()`, `uninstall()`, `update()`
   - Remove index persistence (no longer needed)
   - Simplify to discovery and loading only
   - Use internal functions for skill loading

3. **Skill Discovery (`skills/discovery.py`)**:
   - Add default `${base_path}/skills` discovery
   - Update default paths to exclude `~/.cursor/skills` from defaults
   - Use internal functions for file access

4. **Internal Functions (`skills/internal.py`)** - NEW:
   - Create `_read_skill_file()` for privileged skill file reading
   - Create `_list_skill_directories()` for finding SKILL.md files
   - These bypass filesystem function restrictions
   - Security: Only accessible to Alphaseek internals

5. **Built-in Skill Function (`functions/skills.py`)** - NEW:
   - Implement `load_skill(name, path) -> dict` for agent access to skill files
   - Returns Result-like dict with error information
   - Path validation and security checks
   - Integration with SkillManager
   - Error handling (returns detailed error messages)

6. **CLI (`cli.py`)**:
   - Remove installation commands
   - Simplify skill listing commands
   - Update help text

7. **Documentation**:
   - Update README with simplified workflow
   - Update AGENTS.md with new conventions
   - Add breaking changes notice for alpha users

**Integration Points:**
- **AgentManager**: Loads enabled skills and injects context
- **SkillManager**: Provides skill discovery and resolution for `load_skill()` function
- **Built-in Functions**: `load_skill()` function registered alongside filesystem functions
- **Filesystem Functions**: Agent uses for general files (controlled by `allowed_paths`)
- **Config Loading**: Skills configuration loaded at startup
- **Logging**: Skill discovery logged for debugging

**Breaking Changes (Alpha Software - No Compatibility Maintained):**
- `.alphaseek` removed from default `allowed_paths` (users must add explicitly if needed)
- Installation commands removed: `--install-skill`, `--uninstall-skill`, `--update-skill`
- Skills index file (`~/.alphaseek/skills/index.json`) removed
- Registry and caching infrastructure removed
- Skills environment variables removed (config-only)
- Skills in `~/.alphaseek/skills/` must be added to `discovery_paths` manually

**Clean Slate Approach:**
Since this is alpha software, we're making a clean break:
- Remove all installation/registry code (not just disable it)
- Remove `SkillRegistry` class entirely
- Remove `SkillsIndex` class entirely
- Simplify `SkillManager` to discovery + validation only
- No migration utilities or compatibility layers

## 3. Implementation Detail

**Architecture:**

```
┌─────────────────────────────────────────────────────────────┐
│                      Agent Manager                           │
│  - Loads enabled skills at startup                           │
│  - Injects skill context into system prompt                  │
└─────────────────────┬───────────────────────────────────────┘
                      │
                      ▼
┌─────────────────────────────────────────────────────────────┐
│                    Skill Manager                             │
│  - Discovers skills from configured paths (ANY location)     │
│  - Uses INTERNAL functions (bypasses allowed_paths)          │
│  - Validates skill structure                                 │
│  - Provides skill context                                    │
└─────────────┬───────────────────────────────────────────────┘
              │
              ├──────────────┬──────────────┬──────────┬───────┐
              ▼              ▼              ▼          ▼       ▼
      ┌──────────────┐ ┌──────────┐ ┌──────────┐ ┌───────┐ ┌─────────┐
      │   Discovery  │ │  Loader  │ │Validator │ │Internal│ │ Models  │
      │              │ │          │ │          │ │  Funcs │ │         │
      │ - Scans dirs │ │ - Parses │ │ - Checks │ │        │ │ - Skill │
      │ - Finds      │ │   SKILL  │ │   format │ │_read_  │ │ - Meta  │
      │   SKILL.md   │ │   .md    │ │ - Size   │ │_skill_ │ │   data  │
      │              │ │          │ │          │ │_file() │ │         │
      └──────────────┘ └──────────┘ └──────────┘ └───────┘ └─────────┘
                                                      │
                                                      │ Privileged
                                                      │ File Access
                                                      ▼
                                               ┌──────────────┐
                                               │  Filesystem  │
                                               │ (any path)   │
                                               └──────────────┘

SEPARATION OF CONCERNS:

┌─────────────────────────────────────┐   ┌──────────────────────────────┐
│  Skill Loading (Internal/Startup)  │   │ Agent File Access (Runtime)  │
│                                     │   │                              │
│  - Uses _read_skill_file()          │   │ - Uses filesystem functions  │
│  - Bypasses allowed_paths           │   │ - Restricted by allowed_paths│
│  - Only at startup                  │   │ - During conversations       │
│  - Alphaseek internal operation      │   │ - Agent-requested operations │
│  - discovery_paths (any location)   │   │ - allowed_paths (controlled) │
└─────────────────────────────────────┘   └──────────────────────────────┘

Configuration Flow:
1. Load config.toml
2. Get discovery_paths (default: ["./skills"])
3. Get allowed_paths (default: ["."])  ← INDEPENDENT
4. Discover skills from discovery_paths using internal functions
5. Load enabled skills (bypasses allowed_paths)
6. Inject into agent context
7. Agent file access controlled by allowed_paths (separate)
```

**Components:**

**1. Configuration (`config.py`)**
- **Responsibility**: Load and manage skill-related configuration
- **Changes**:
  - Remove `.alphaseek` from `filesystem_allowed_paths` defaults
  - Simplify skills configuration options
  - Add `${base_path}/skills` to discovery path logic
  
**2. Skill Manager (`skills/manager.py`)**
- **Responsibility**: Coordinate skill discovery and loading
- **Changes**:
  - Remove: `install()`, `uninstall()`, `update()`, `_save_index()`, `_load_index()`
  - Simplify: `list_skills()`, `get_skill()` delegate to discovery
  - Add: `get_enabled_skills_context()` for agent integration

**3. Skill Discovery (`skills/discovery.py`)**
- **Responsibility**: Discover skills from filesystem
- **Changes**:
  - Update `get_default_discovery_paths()` to exclude `.alphaseek`
  - Add logic to include `${base_path}/skills` if configured
  - Remove index-related logic

**4. Skill Loader (`skills/loader.py`)**
- **Responsibility**: Parse SKILL.md files using internal functions
- **Changes**:
  - Use `_read_skill_file()` internal function (not filesystem functions)
  - Direct pathlib access, bypasses `allowed_paths` restrictions
  - Privileged operation only for skill loading

**5. Internal Skill Functions (`skills/internal.py`)** - NEW
- **Responsibility**: Privileged file operations for skill loading
- **Functions**:
  - `_read_skill_file(path: Path) -> str`: Read SKILL.md directly
  - `_list_skill_directories(base_path: Path) -> list[Path]`: Find skill dirs
  - `_validate_skill_path(path: Path) -> bool`: Security validation
- **Security**: Only accessible to Alphaseek internal code, not exposed to agent
- **Note**: These bypass filesystem function restrictions intentionally

**6. Skill Validator (`skills/validator.py`)**
- **Responsibility**: Validate skill structure and content
- **Changes**: None (already stateless)

**7. Built-in Skill Function (`functions/skills.py`)** - NEW
- **Responsibility**: Agent-facing function to load skill files
- **Function**: `load_skill(name: str, path: str | None) -> dict`
- **Features**:
  - Load SKILL.md or other files from skill directory
  - Returns Result-like dict: `{"ok": bool, "content": str | None, "error": str | None}`
  - Clear error messages instead of None (Rust Result pattern)
  - Path validation (no traversal outside skill directory)
  - Works with skills in any discovery path (not restricted by `allowed_paths`)
- **Security**: Validates paths, read-only access, skill-scoped only
- **Note**: This is exposed to the agent (unlike internal functions)

**8. Models (`skills/models.py`)**
- **Responsibility**: Data structures for skills
- **Changes**:
  - Remove `SkillsIndex` (no longer needed)
  - Simplify `Skill` model (remove `installed_at`, `updated_at`)

**Data Structures:**

**Skill Model (Simplified):**
```python
@dataclass
class Skill:
    """Represents a discovered skill."""
    id: str                          # Unique identifier (e.g., "python/refactoring")
    path: Path                       # Path to skill directory
    metadata: SkillMetadata          # Skill metadata from frontmatter
    enabled: bool = True             # Whether skill is enabled
    
    def get_instructions(self) -> str:
        """Get skill instructions for agent context."""
        return (self.path / "SKILL.md").read_text()
```

**SkillMetadata Model (Unchanged):**
```python
@dataclass
class SkillMetadata:
    """Skill metadata from YAML frontmatter."""
    name: str                        # Display name
    version: str                     # Semantic version
    description: str                 # Brief description
    author: str = ""                 # Author name
    tags: list[str] = field(default_factory=list)
```

**Removed Models:**
```python
# NO LONGER NEEDED:
# class SkillsIndex - No persistent index
# Fields removed from Skill: installed_at, updated_at, last_used
```

**Algorithms:**

**Skill Discovery Algorithm:**
```python
def discover_skills(discovery_paths: list[Path]) -> dict[str, Skill]:
    """
    Discovery uses INTERNAL privileged functions, not filesystem functions.
    No dependency on allowed_paths.
    
    1. For each discovery path (in order, low to high priority):
       a. Check if path exists (skip if not)
       b. Use _list_skill_directories() to find SKILL.md files
       c. For each SKILL.md:
          - Use _read_skill_file() to load content (bypasses allowed_paths)
          - Parse metadata from frontmatter
          - Validate structure
          - Add to discovered dict (override if ID exists)
    
    2. Return discovered skills
    
    CRITICAL: Skills are loaded via internal functions that bypass filesystem
    function restrictions. This allows skills in ~/.cursor/skills to be
    discovered even if not in allowed_paths.
    
    Time complexity: O(n * m) where n = number of paths, m = avg skills per path
    Space complexity: O(s) where s = total number of skills
    
    Performance: ~10-20ms for typical setup (1-3 paths, 10-20 skills total)
    """
```

**Internal Skill Loading Functions:**
```python
# These are INTERNAL functions not exposed to the agent
# They have privileged access to read skill files

def _read_skill_file(skill_path: Path) -> str:
    """
    Internal function to read SKILL.md file.
    Bypasses allowed_paths restrictions.
    
    Args:
        skill_path: Path to SKILL.md file
        
    Returns:
        File contents as string
        
    Security: Only used by Alphaseek internals, never exposed to agent.
    """
    return skill_path.read_text(encoding="utf-8")

def _list_skill_directories(base_path: Path) -> list[Path]:
    """
    Internal function to find all SKILL.md files recursively.
    Bypasses allowed_paths restrictions.
    
    Args:
        base_path: Base directory to search
        
    Returns:
        List of paths to SKILL.md files
        
    Security: Only used by Alphaseek internals, never exposed to agent.
    """
    return list(base_path.rglob("SKILL.md"))
```

**Priority Handling:**
- Discovery paths processed in order (low to high priority)
- Later paths override earlier paths for same skill ID
- Example: `./skills/core/testing` overrides `~/.cursor/skills/core/testing`

**System Considerations:**

**Performance:**
- Target: <20ms for skill discovery (improved from <50ms)
- Optimization: Cache discovered skills after first load
- Lazy loading: Only load full skill content when needed for context
- Path filtering: Skip non-existent paths early

**Scalability:**
- Expected: 10-50 skills per installation
- Support: Up to 200 skills without performance degradation
- Large skills: Validate size limit (default 100MB per skill)

**Reliability:**
- Validation errors don't prevent other skills from loading
- Failed skill discovery logged as warnings
- Graceful degradation: Agent works without skills

**Resource Usage:**
- Memory: ~1-5MB for 50 skills (metadata only)
- Disk I/O: Minimal (only read SKILL.md files on discovery)
- CPU: Negligible (simple file parsing)

**Security:**
- **Internal Functions**: Skill loading functions are privileged and internal
  - `_read_skill_file()` and `_list_skill_directories()` bypass `allowed_paths`
  - This is **intentional and safe**: only Alphaseek internals can call these
  - Agent has no access to these functions (not exposed in function registry)
  - Skills loaded once at startup, not dynamically by agent requests
- **Path Traversal**: Protection in validator for skill paths
- **Size Limits**: Prevent resource exhaustion (default 100MB per skill)
- **No Code Execution**: Skills are markdown files, just parsed (no eval/exec)
- **User Responsibility**: Skills reviewed before placing in discovery paths
- **Separation of Concerns**: 
  - Skill loading = internal privileged operation (Alphaseek reads files)
  - Agent file access = controlled by `allowed_paths` (agent requests files)
  - Skills can be in restricted locations but still work safely

**Observability:**
- DEBUG logs: Each skill discovered/loaded
- INFO logs: Summary of discovery (e.g., "Discovered 12 skills from 3 paths")
- WARNING logs: Failed loads, validation errors
- Metrics: Discovery time, skill count, enabled vs total

**Operational:**
- Deployment: No database migrations (removed index)
- Configuration: Simple TOML-based
- Maintenance: No background processes or cron jobs
- Disaster recovery: Skills are just files (backup/restore straightforward)

**Dependencies:**

**Removed Components:**
- `SkillRegistry` class - Deleted entirely
- `SkillsIndex` class - Deleted entirely  
- HTTP download/caching logic - Deleted entirely
- Installation management code - Deleted entirely

**Required Dependencies:**
- `yaml` (or `pyyaml`) - For SKILL.md frontmatter parsing
- `pathlib` - For path operations (standard library)
- No external dependencies for core functionality

**Internal Dependencies:**
- `config.Config` - For configuration loading
- `agent.AgentManager` - For context injection
- `functions.filesystem` - Skills may use filesystem functions

## 4. Use Cases

**Basic Use Cases:**

**Use Case 1: Project-Local Skills**

**Description:** Developer creates project-specific skills for their team

**Workflow:**
1. Create `./skills/` directory in project root
2. Add skill directory with SKILL.md:
   ```bash
   mkdir -p ./skills/deploy-prod
   cat > ./skills/deploy-prod/SKILL.md << EOF
   ---
   name: Production Deployment
   version: 1.0.0
   description: Guide for deploying to production
   tags: [deployment, production]
   ---
   
   # Production Deployment Skill
   
   When user asks to deploy to production:
   1. Run tests: pytest
   2. Build: npm run build
   3. Deploy: ./scripts/deploy.sh prod
   4. Verify: Check https://status.example.com
   EOF
   ```
3. Start Alphaseek - skill automatically discovered
4. Use skill in conversation:
   ```
   User: Deploy to production
   Agent: [Follows deployment skill steps]
   ```

**Expected Outcome:**
- Zero configuration required
- Skill available immediately
- No installation step needed

**Use Case 2: Shared Team Skills**

**Description:** Team shares skills via Git repository

**Workflow:**
1. Team maintains skills in Git repo: `git@github.com:team/skills.git`
2. Each developer clones to their machine:
   ```bash
   cd ~/
   git clone git@github.com:team/skills.git team-skills
   ```
3. Add to Alphaseek config:
   ```toml
   [skills]
   discovery_paths = [
       "~/team-skills",
       "./skills"
   ]
   ```
4. Team skills now available in all projects
5. Update skills: `cd ~/team-skills && git pull`

**Expected Outcome:**
- Team skills shared without central infrastructure
- Easy updates via Git
- Project-local skills can override team skills

**Use Case 3: Validating New Skills**

**Description:** Developer creates new skill and wants to validate before use

**Workflow:**
1. Create skill directory structure in `./skills/`
2. Write SKILL.md with metadata and instructions
3. Validate skill:
   ```bash
   alphaseek --validate-skill ./skills/my-new-skill
   ```
4. Fix any validation errors
5. Skill automatically available once valid (in default discovery path)

**Expected Outcome:**
- Clear validation feedback
- Catch errors before use
- No installation step needed

**Use Case 4: Skills with Template Files Using load_skill()**

**Description:** Skill includes template files that the agent needs to access

**Skill Structure:**
```
./skills/python-project/
├── SKILL.md
└── templates/
    ├── class_template.py
    ├── test_template.py
    └── README_template.md
```

**SKILL.md Content:**
```markdown
---
name: Python Project Setup
version: 1.0.0
description: Create Python project from templates
---

# Python Project Setup Skill

When user asks to create a Python project:

1. Load the class template:
   ```
   result = load_skill("python-project", "templates/class_template.py")
   if not result["ok"]:
       return f"Error loading template: {result['error']}"
   template = result["content"]
   ```

2. Load the test template similarly

3. Customize templates based on user requirements

4. Write files to project using `write_file()`
```

**Agent Conversation:**
```
User: Create a new Python class called UserManager

Agent: I'll use the python-project skill to create this.
      
      [Calls: load_skill("python-project", "templates/class_template.py")]
      [Returns: {"ok": True, "content": "class template...", "error": None}]
      
      [Checks result["ok"] is True]
      [Gets template from result["content"]]
      [Customizes with user requirements: UserManager class]
      
      [Calls: write_file("user_manager.py", customized_content)]
      
      Done! Created user_manager.py with UserManager class.
```

**Error Handling Example:**
```
User: Create a project using the xyz template

Agent: [Calls: load_skill("python-project", "templates/xyz.py")]
      [Returns: {"ok": False, "content": None, "error": "File 'templates/xyz.py' not found in skill 'python-project'"}]
      
      I couldn't find the 'xyz.py' template in the python-project skill.
      Available templates are: class_template.py, test_template.py, README_template.md
```

**Expected Outcome:**
- ✅ Skill discovered from `./skills/python-project`
- ✅ Agent loads template via `load_skill()` function with Result pattern
- ✅ Clear error messages if template not found
- ✅ No need to add `./skills/python-project` to `allowed_paths`
- ✅ Templates accessible without filesystem permission configuration
- ✅ Clean separation: skills provide resources, agent uses them
- ✅ Better error handling than None return values

**Advanced Use Cases:**

**Use Case 5: Multiple Discovery Paths with Priority**

**Description:** User wants personal skills to override team skills

**Configuration:**
```toml
[skills]
discovery_paths = [
    "~/team-skills",           # Team skills (low priority)
    "~/.alphaseek/skills",      # Personal skills (medium)
    "./skills"                 # Project skills (highest)
]

[functions.filesystem]
allowed_paths = [
    ".",                       # Agent can only access project root
]
```

**Scenario:**
- Team has `core/testing` skill in `~/team-skills` with template files
- User creates personalized version in `~/.alphaseek/skills/core/testing`
- User's version takes precedence (higher priority path)
- Can be overridden again by project-local version in `./skills`

**Expected Outcome:**
- ✅ All skills discovered from all three paths
- ✅ Skills loaded via internal functions (no permission issues)
- ✅ Flexible skill organization with clear precedence
- ✅ Agent can access skill files via `load_skill()` regardless of location
- ✅ Skills in `~/team-skills` and `~/.alphaseek` work perfectly
- ✅ No need to add these paths to `allowed_paths`

**Use Case 6: Adding Cursor Skills**

**Description:** User wants to use Cursor skills in Alphaseek

**Workflow:**
1. User has skills in `~/.cursor/skills/` from Cursor usage
2. Update Alphaseek config to include them:
   ```toml
   [skills]
   discovery_paths = [
       "./skills",           # Project skills (higher priority)
       "~/.cursor/skills"    # Cursor skills
   ]
   
   [functions.filesystem]
   allowed_paths = [
       ".",                  # Agent access (independent of skills)
   ]
   ```
3. Restart Alphaseek
4. Skills from both locations now available

**Expected Outcome:**
- ✅ Cursor skills discovered and loaded (via internal functions)
- ✅ Project skills override Cursor skills if same ID
- ✅ Skills work immediately without additional configuration
- ✅ Agent can access skill files via `load_skill("skill-name", "path")`
- ✅ No need to add `~/.cursor/skills` to `allowed_paths`

**Example - Skills with Templates:**
Cursor skill includes template files:
```markdown
# Cursor Skill: React Component

When user asks to create a React component:
1. Load template:
   ```
   result = load_skill("react-component", "templates/component.tsx")
   if not result["ok"]:
       return f"Template error: {result['error']}"
   template = result["content"]
   ```
2. Customize template with user requirements
3. Write to project: `write_file("Component.tsx", customized_content)`
```

Agent can load templates via `load_skill()` even though `~/.cursor/skills` is not in `allowed_paths`. The Result pattern provides clear error messages if templates are missing.

**Key Point:** The `load_skill()` function provides controlled access to skill files regardless of their location or `allowed_paths` configuration.

**Use Case 7: Alpha Users with Existing Skills**

**Description:** Alpha user has skills in `~/.alphaseek/skills/` from previous version

**Workflow:**
1. Skills exist in `~/.alphaseek/skills/` from previous installation
2. User updates Alphaseek (breaking change - clean slate)
3. Skills are NOT automatically discovered (not in default paths)
4. User must explicitly add to config:
   ```toml
   [skills]
   discovery_paths = [
       "./skills",
       "~/.alphaseek/skills"   # Add this manually
   ]
   
   [functions.filesystem]
   allowed_paths = [
       "."                    # Agent access unchanged
   ]
   ```
5. Skills now work with new discovery system

**Expected Outcome:**
- ✅ Clean break - no automatic migration
- ✅ User explicitly configures discovery paths
- ✅ Skills discovered via internal functions (no permission issues)
- ✅ Agent can access skill files via `load_skill()` function
- ✅ Simple, predictable behavior
- ✅ No need to add `~/.alphaseek/skills` to `allowed_paths`

## 5. References

**Related Documents:**
- `docs/design/skills.md` - Original comprehensive skills design
- `docs/design/FILESYSTEM_BASE_PATH.md` - Filesystem base path configuration
- `docs/bugs/FILESYSTEM_SKILLS_ACCESS.md` - Previous skills access issues
- `AGENTS.md` - CLI naming conventions and development guidelines

**External References:**
- [Agent Skills Specification](https://agentskills.io/specification) - Open standard for skill format
- [Cursor Skills Documentation](https://docs.cursor.sh/skills) - Reference implementation
- [YAML Frontmatter](https://jekyllrb.com/docs/front-matter/) - Metadata format

**Implementation References:**
- `alphaseek/config.py` (lines 60-67, 80-86, 219-236, 272-282) - Configuration defaults
- `alphaseek/skills/manager.py` - SkillManager implementation (to be simplified)
- `alphaseek/skills/discovery.py` (lines 141-154) - Default discovery paths
- `alphaseek/skills/loader.py` - SKILL.md parsing (unchanged)
- `alphaseek/skills/internal.py` - NEW: Internal privileged functions for skill loading
- `alphaseek/functions/skills.py` - NEW: Built-in `load_skill()` function for agent
- `tests/test_skills.py` - Skill system tests (need updates)
- `tests/test_load_skill.py` - NEW: Tests for load_skill() function

**Breaking Changes (Alpha - No Migration):**
1. **Removed**: `alphaseek --install-skill`, `--uninstall-skill`, `--update-skill` commands
2. **Removed**: `SkillRegistry` class and all registry/installation code
3. **Removed**: `SkillsIndex` class and index persistence
4. **Removed**: Skills-related environment variables (config-only)
5. **Changed**: Default `filesystem_allowed_paths` no longer includes `~/.alphaseek`
6. **Changed**: `~/.alphaseek/skills/` no longer in default discovery paths

**Alpha User Notice:**
This is a breaking change with no backward compatibility. Previous installations require manual configuration updates. See "Use Case 7" for details.

---

## Summary of Simplifications

This design makes skills management dramatically simpler:

**Before (Complex):**
- Skills must be "installed" via `--install-skill` command
- Registry, caching, and index infrastructure
- Implicit `.alphaseek` in `allowed_paths`
- Skills discovery uses filesystem functions (restricted by `allowed_paths`)
- Confusion about discovery vs. access permissions
- Environment variable configuration

**After (Simple):**
- ✅ Skills discovered automatically from `./skills` (zero config)
- ✅ No installation workflow - just drop files in directory
- ✅ No registry, caching, or index code
- ✅ **Decoupled architecture**: Skills loaded via internal privileged functions
- ✅ **Independent paths**: Discovery paths completely separate from `allowed_paths`
- ✅ **Built-in load_skill() function**: Agent can access skill files from any location
- ✅ Skills can be in ANY location (not restricted by agent filesystem permissions)
- ✅ Skills with templates/files work without `allowed_paths` configuration
- ✅ Single default path: `./skills` (additional paths optional)
- ✅ Configuration file only (no env vars)
- ✅ Clear separation: skill loading (internal) vs agent file access (controlled)

**Key Architecture Principles:**

1. **Internal Skill Loading**: 
   - Skills loaded via `_read_skill_file()` and `_list_skill_directories()`
   - These are privileged internal functions, not filesystem functions
   - Bypass `allowed_paths` restrictions (by design)

2. **Agent Skill Access via load_skill() Function**:
   - Built-in function: `load_skill(name, path) -> dict` exposed to agent
   - Returns Result-like dict: `{"ok": bool, "content": str | None, "error": str | None}`
   - Better error handling than None: clear error messages
   - Agent can load skill files regardless of `allowed_paths`
   - Skills with templates, examples, configs work seamlessly
   - No need to add skill directories to `allowed_paths`
   - Path validation ensures security (no traversal outside skill directory)

3. **Separate Concerns**:
   - `discovery_paths`: Where Alphaseek finds skills (any path)
   - `allowed_paths`: Where agent can access general files (security boundary)
   - `load_skill()`: Controlled access to skill-specific files
   - Skills work from `~/.cursor/skills` with full file access via `load_skill()`

4. **Simplified Configuration**:
   - Most users never need to modify `allowed_paths` for skills
   - Skills reference their files: agent uses `load_skill()`
   - Clean separation: skill resources vs project files

---

**Document Status:** Draft  
**Software Phase:** Alpha - Breaking Changes Allowed  
**Author:** Alphaseek Development Team  
**Last Updated:** 2026-02-05  
**Review Status:** Pending Review  
**Compatibility:** None - Clean slate implementation
