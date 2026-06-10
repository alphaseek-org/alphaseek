# Design Document: Agent Skills Management

**Alphaseek - Extensible Agent with Skills Support** 🔥

> **Note**: This is a design specification document. The current implementation uses a **discovery-based approach** where skills are automatically loaded from configured paths. The `--install-skill`, `--uninstall-skill`, and related installation commands described below are **not implemented**. Skills are managed by placing them in discovery paths (`./skills/` or paths configured in `config.toml`).
>
> **Current CLI commands:**
> - `alphaseek --list-skills` - List discovered skills
> - `alphaseek --show-skill <id>` - Show skill details
> - `alphaseek --list-skills --skills-enabled-only` - List enabled skills only

## 1. Motivation

**Background:**
Agent Skills (https://agentskills.io/) is an open standard for packaging procedural knowledge, domain expertise, and capabilities into reusable folders that agents can discover and use. The format was originally developed by Anthropic and has been adopted by leading AI development tools including Cursor, Claude Code, GitHub, and many others.

Currently, Alphaseek lacks a systematic way to:
- Package and share domain-specific knowledge across sessions
- Extend agent capabilities without modifying core code
- Leverage the growing ecosystem of community-contributed skills
- Enable team-specific or project-specific workflows as portable packages
- Provide consistent, auditable multi-step procedures

Users need the ability to:
- Discover and install skills from various sources (local, Git, registries)
- Enable/disable skills on a per-session or global basis
- Create custom skills for their specific workflows
- Share skills across teams and projects
- Version and update skills independently from Alphaseek core

**Target:**
Build a comprehensive skills management system that:
- Implements the Agent Skills specification (https://agentskills.io/specification)
- Allows discovery, installation, and management of skills
- Integrates skills seamlessly into the agent's context
- Provides CLI commands for skills lifecycle management
- Enables session-specific and global skill configurations
- Supports skill versioning and updates
- Maintains backward compatibility with the open standard

Success criteria:
- Full compliance with Agent Skills specification v1.0+
- Skills can be installed from local paths, Git repos, and registries
- Skills are properly scoped (global vs. session-specific)
- Skill loading adds <50ms to agent initialization
- Skills work consistently across different LLM providers
- Documentation enables users to create custom skills easily
- Interoperability with other skills-compatible tools

## 2. Function Specification

**Configuration:**

**Environment Variables:**
- `ALPHASEEK_SKILLS_DIR`: Base directory for installed skills (default: `~/.alphaseek/skills`)
- `ALPHASEEK_SKILLS_CACHE_DIR`: Cache for downloaded skills (default: `~/.alphaseek/cache/skills`)
- `ALPHASEEK_SKILLS_REGISTRY`: Default skills registry URL (default: `https://registry.agentskills.io`)
- `ALPHASEEK_SKILLS_ENABLED`: Comma-separated list of globally enabled skills
- `ALPHASEEK_SKILLS_AUTO_UPDATE`: Enable automatic skill updates (default: `false`)
- `ALPHASEEK_SKILLS_MAX_SIZE`: Maximum skill package size in MB (default: `100`)

**Configuration File:** `~/.alphaseek/config.toml`

```toml
[skills]
# Base directory for skills
directory = "~/.alphaseek/skills"

# Enable skills system globally
enabled = true

# Auto-discover skills from these locations
discovery_paths = [
    "~/.alphaseek/skills",
    "~/.cursor/skills",  # Interoperability with Cursor
    "./skills"           # Project-local skills
]

# Default skills registry
registry = "https://registry.agentskills.io"

# Globally enabled skills (applied to all sessions unless overridden)
global_skills = [
    "core/code-review",
    "core/testing",
    "team/deploy-workflow"
]

# Auto-update skills on startup
auto_update = false

# Maximum skill size (MB)
max_skill_size = 100

# Skill loading timeout (seconds)
load_timeout = 30

[skills.validation]
# Validate skill signatures
require_signature = false

# Allow only trusted sources
trusted_sources = [
    "https://github.com/anthropics/skills",
    "https://github.com/agentskills/skills"
]
```

**Session-Specific Skills Configuration:**
Each session can override global skills configuration in session metadata:

```json
{
  "session_id": "abc-123",
  "title": "Python Refactoring Session",
  "skills": {
    "enabled": true,
    "active_skills": [
      "core/code-review",
      "python/refactoring",
      "python/testing"
    ],
    "disabled_skills": [
      "team/deploy-workflow"
    ]
  }
}
```

**CLI:**

**Skills Management Commands:**

```bash
# List all installed skills
alphaseek skills list
alphaseek skills ls

# Show detailed info about a skill
alphaseek skills info <skill-name>
alphaseek skills show <skill-name>

# Search for skills in registries
alphaseek skills search <query>
alphaseek skills find <query>

# Install a skill
alphaseek skills install <skill-source>
  # From registry
  alphaseek skills install core/code-review
  # From Git URL
  alphaseek skills install https://github.com/user/my-skill.git
  # From local path
  alphaseek skills install ./local-skill
  # From Git with specific version
  alphaseek skills install core/testing@v1.2.0

# Update skills
alphaseek skills update                    # Update all
alphaseek skills update <skill-name>       # Update specific skill
alphaseek skills update --check           # Check for updates

# Uninstall a skill
alphaseek skills uninstall <skill-name>
alphaseek skills remove <skill-name>

# Enable/disable skills globally
alphaseek skills enable <skill-name>
alphaseek skills disable <skill-name>

# Validate skill format
alphaseek skills validate <skill-path>

# Create new skill from template
alphaseek skills create <skill-name>
alphaseek skills new <skill-name> --template=basic

# Export/import skills for sharing
alphaseek skills export <skill-name> --output=skill.zip
alphaseek skills import skill.zip

# Clean skill cache
alphaseek skills clean-cache
```

**Session Commands with Skills:**

```bash
# Start new session with specific skills
alphaseek --new --skills python/refactoring,core/testing

# Resume session with modified skills
alphaseek --session <id> --enable-skill python/debugging

# List skills active in current session
alphaseek --session <id> --list-skills

# Disable skill in current session
alphaseek --session <id> --disable-skill team/deploy
```

**API:**

**Python API for Skills Management:**

```python
from alphaseek.skills import SkillManager, Skill

# Initialize skill manager
manager = SkillManager(config)

# List installed skills
skills = manager.list_skills()
for skill in skills:
    print(f"{skill.name} v{skill.version} - {skill.description}")

# Install skill
manager.install_skill("core/code-review")

# Load skill for session
skill = manager.load_skill("python/refactoring")
print(skill.get_instructions())  # Get SKILL.md content

# Enable skill for session
session.enable_skill("python/testing")

# Get active skills for session
active_skills = session.get_active_skills()

# Search skills
results = manager.search_skills("python testing")
```

**Skill Data Model:**

```python
from dataclasses import dataclass
from pathlib import Path
from typing import Optional, List, Dict

@dataclass
class SkillMetadata:
    """Metadata parsed from SKILL.md frontmatter."""
    name: str
    version: str
    description: str
    author: Optional[str] = None
    license: Optional[str] = None
    repository: Optional[str] = None
    tags: List[str] = None
    dependencies: List[str] = None
    compatibility: Dict[str, str] = None  # e.g., {"alphaseek": ">=0.1.0"}

@dataclass
class Skill:
    """Represents an installed skill."""
    id: str  # Unique identifier (e.g., "python/refactoring")
    path: Path  # Path to skill directory
    metadata: SkillMetadata
    enabled: bool = True
    last_updated: Optional[str] = None
    
    def get_instructions(self) -> str:
        """Load SKILL.md content."""
        return (self.path / "SKILL.md").read_text()
    
    def get_resources(self) -> List[Path]:
        """List all resource files in skill."""
        return list(self.path.glob("**/*"))
    
    def validate(self) -> bool:
        """Validate skill structure and SKILL.md format."""
        pass

class SkillRegistry:
    """Interface to skills registry."""
    
    def search(self, query: str) -> List[SkillMetadata]:
        """Search for skills by name, tags, description."""
        pass
    
    def get_skill_info(self, skill_id: str) -> SkillMetadata:
        """Get detailed info about a skill."""
        pass
    
    def download_skill(self, skill_id: str, version: Optional[str] = None) -> Path:
        """Download skill package from registry."""
        pass
```

**Scope:**

**In Scope:**
- Full implementation of Agent Skills specification v1.0
- CLI commands for skill lifecycle management (install, update, uninstall, list, etc.)
- Discovery of skills from multiple sources (local, Git, registries)
- Session-specific and global skill configuration
- Skill validation and format checking
- Skills cache management
- Integration with agent context (loading skill instructions into prompts)
- Basic skill creation templates
- Version management and updates
- Export/import for skill sharing
- Interoperability with Cursor and other skills-compatible tools

**Out of Scope (Future Considerations):**
- Skill marketplace with ratings and reviews (v2.0)
- Skill composition and chaining (v2.0)
- Skill execution sandboxing (v2.0)
- GUI for skills management (v2.0)
- Real-time skill collaboration features (v3.0)
- Skill performance analytics and usage tracking (v2.0)
- Automated skill generation from examples (v3.0)
- Skills with compiled binary components (security risk)

**Limitations:**
- Skills are text-based instructions only (no code execution in v1.0)
- Maximum skill size limited to prevent memory issues
- No automatic skill dependency resolution in v1.0
- Skill updates require manual confirmation by default
- Limited validation of skill content quality
- No built-in skill versioning conflict resolution

**Feature Interaction:**

**Related Features:**
- **Session Management:** Skills are associated with sessions
- **Agent Manager:** Skills provide additional context to agent prompts
- **Configuration System:** Skills have global and session-specific configs
- **Storage Backend:** Skill metadata stored alongside session data
- **CLI:** New command group for skills management

**Updates Required:**
- **Session Model (`models.py`):** Add `skills` field to `SessionMetadata`
  ```python
  @dataclass
  class SessionMetadata:
      # ... existing fields ...
      active_skills: List[str] = field(default_factory=list)
      disabled_skills: List[str] = field(default_factory=list)
  ```

- **Agent Manager (`agent.py`):** Load and inject skill instructions
  ```python
  class AgentManager:
      def __init__(self, config: Config, skill_manager: SkillManager):
          self.skill_manager = skill_manager
          # ...
      
      def _build_system_prompt(self, session: Session) -> str:
          """Build system prompt including active skills."""
          base_prompt = self._get_base_prompt()
          
          # Load active skills
          skills_context = []
          for skill_id in session.metadata.active_skills:
              skill = self.skill_manager.load_skill(skill_id)
              skills_context.append(skill.get_instructions())
          
          return f"{base_prompt}\n\n{''.join(skills_context)}"
  ```

- **CLI (`cli.py`):** Add new command group
  ```python
  @click.group()
  def skills():
      """Manage Agent Skills."""
      pass
  
  @skills.command()
  def list():
      """List installed skills."""
      pass
  ```

- **Config (`config.py`):** Add skills configuration section
  ```python
  @dataclass
  class SkillsConfig:
      enabled: bool = True
      directory: Path = Path.home() / ".alphaseek" / "skills"
      discovery_paths: List[Path] = field(default_factory=list)
      global_skills: List[str] = field(default_factory=list)
      auto_update: bool = False
  
  @dataclass
  class Config:
      # ... existing fields ...
      skills: SkillsConfig = field(default_factory=SkillsConfig)
  ```

**Integration Points:**
- **Session creation:** Initialize with configured global skills
- **Session resumption:** Load session-specific skills from metadata
- **Agent prompt generation:** Inject skill instructions into system prompt
- **CLI commands:** New `skills` command group alongside existing commands
- **Configuration:** New `[skills]` section in config.toml

**Compatibility:**
- **Backward Compatibility:** Sessions without skills metadata continue to work
- **Forward Compatibility:** Skill metadata ignored by older Alphaseek versions
- **Cross-tool Compatibility:** Skills follow open standard, work with Cursor, Claude Code, etc.
- **Migration Path:** Existing sessions automatically gain empty skills list

**Breaking Changes:**
- None in v1.0 (skills are additive feature)
- Future: If skill format changes, may need skill migration utility

## 3. Implementation Detail

**Architecture:**

```
┌─────────────────────────────────────────────────────────────┐
│                        Alphaseek CLI                         │
│  ┌─────────────┐  ┌──────────────┐  ┌──────────────────┐  │
│  │   Session   │  │    Skills    │  │   Interactive    │  │
│  │  Commands   │  │  Management  │  │      Chat        │  │
│  └──────┬──────┘  └──────┬───────┘  └────────┬─────────┘  │
└─────────┼─────────────────┼───────────────────┼────────────┘
          │                 │                   │
          ▼                 ▼                   ▼
┌─────────────────────────────────────────────────────────────┐
│                     Core Layer                              │
│  ┌──────────────┐  ┌──────────────┐  ┌──────────────────┐  │
│  │   Session    │  │    Skill     │  │      Agent       │  │
│  │   Manager    │◄─┤   Manager    ├─►│     Manager      │  │
│  └──────┬───────┘  └──────┬───────┘  └────────┬─────────┘  │
│         │                 │                    │            │
└─────────┼─────────────────┼────────────────────┼────────────┘
          │                 │                    │
          ▼                 ▼                    ▼
┌─────────────────────────────────────────────────────────────┐
│                    Storage Layer                            │
│  ┌──────────────┐  ┌──────────────┐  ┌──────────────────┐  │
│  │   Session    │  │    Skills    │  │      LLM         │  │
│  │   Storage    │  │   Storage    │  │    Providers     │  │
│  └──────────────┘  └──────────────┘  └──────────────────┘  │
└─────────────────────────────────────────────────────────────┘

Skill Discovery Flow:
1. User installs skill (CLI or API)
2. SkillManager downloads/copies to skills directory
3. SkillManager validates SKILL.md format
4. Skill registered in skills index
5. User enables skill (globally or per-session)
6. AgentManager loads skill instructions when building prompts
7. Skill content injected into agent system prompt
```

**Components:**

**1. SkillManager (`alphaseek/skills/manager.py`)**
- Responsibilities:
  - Install/uninstall skills from various sources
  - Validate skill format and metadata
  - Track installed skills and versions
  - Load skill content for agent usage
  - Update skills from sources
- Dependencies: Config, SkillRegistry, SkillValidator

**2. SkillRegistry (`alphaseek/skills/registry.py`)**
- Responsibilities:
  - Search skills in configured registries
  - Download skills from remote sources
  - Fetch skill metadata and versions
  - Cache downloaded skills
- Dependencies: httpx for HTTP requests

**3. SkillValidator (`alphaseek/skills/validator.py`)**
- Responsibilities:
  - Validate SKILL.md format per specification
  - Check skill directory structure
  - Verify metadata completeness
  - Security checks (file size, paths)
- Dependencies: None (pure validation)

**4. SkillLoader (`alphaseek/skills/loader.py`)**
- Responsibilities:
  - Load skill content from disk
  - Parse SKILL.md frontmatter and content
  - Extract skill metadata
  - Handle skill templates
- Dependencies: pathlib, frontmatter library

**5. SkillDiscovery (`alphaseek/skills/discovery.py`)**
- Responsibilities:
  - Auto-discover skills from configured paths
  - Watch for new skills in discovery paths
  - Handle duplicate skill names
  - Priority resolution (local > global)
- Dependencies: pathlib, watchdog (optional)

**6. CLI Integration (`alphaseek/cli.py` - new command group)**
- Responsibilities:
  - Expose skills commands to CLI
  - Handle user interactions for skills
  - Pretty-print skill information
  - Confirmation prompts for install/uninstall
- Dependencies: click, rich (for formatting)

**Data Structures:**

**Skills Index (`~/.alphaseek/skills/index.json`):**
```json
{
  "version": "1.0",
  "skills": [
    {
      "id": "python/refactoring",
      "name": "Python Refactoring",
      "version": "1.2.0",
      "path": "/home/user/.alphaseek/skills/python-refactoring",
      "source": "https://github.com/agentskills/python-refactoring.git",
      "installed_at": "2026-01-15T10:30:00Z",
      "last_updated": "2026-01-20T14:22:00Z",
      "enabled": true,
      "tags": ["python", "refactoring", "code-quality"]
    }
  ]
}
```

**Skill Directory Structure:**
```
~/.alphaseek/skills/
├── index.json                 # Skills index
├── python-refactoring/        # Skill directory (required name: lowercase with hyphens)
│   ├── SKILL.md              # Main skill file (required)
│   ├── examples/             # Example files (optional)
│   │   └── example.py
│   ├── templates/            # Template files (optional)
│   │   └── refactor.py
│   └── resources/            # Additional resources (optional)
│       └── patterns.json
└── core-testing/
    └── SKILL.md
```

**SKILL.md Format (following Agent Skills specification):**
```markdown
---
name: Python Refactoring
version: 1.2.0
description: Expert guidance for refactoring Python code
author: Team Name
license: MIT
repository: https://github.com/agentskills/python-refactoring
tags: [python, refactoring, code-quality]
dependencies: []
compatibility:
  alphaseek: ">=0.1.0"
---

# Python Refactoring Skill

This skill provides expert guidance for refactoring Python code following best practices.

## When to Use This Skill

Use this skill when:
- Improving code structure and readability
- Reducing code duplication
- Applying design patterns
- Modernizing legacy Python code

## Refactoring Guidelines

[... detailed instructions for agent ...]

## Examples

[... example refactorings ...]

## References

- PEP 8: https://peps.python.org/pep-0008/
- Refactoring: Improving the Design of Existing Code
```

**Algorithms:**

**Skill Discovery Algorithm:**
```python
def discover_skills(discovery_paths: List[Path]) -> List[Skill]:
    """
    Discover skills from configured paths with priority handling.
    
    Priority order: local project > user home > global
    Later paths override earlier ones for same skill ID.
    """
    discovered = {}
    
    for base_path in discovery_paths:
        if not base_path.exists():
            continue
            
        # Find all SKILL.md files
        for skill_file in base_path.rglob("SKILL.md"):
            skill_dir = skill_file.parent
            
            # Load and validate skill
            try:
                skill = SkillLoader.load(skill_dir)
                
                # Higher priority paths override
                discovered[skill.id] = skill
                
            except ValidationError as e:
                logger.warning(f"Invalid skill at {skill_dir}: {e}")
                continue
    
    return list(discovered.values())
```

**Skill Loading and Injection Algorithm:**
```python
def build_prompt_with_skills(
    base_prompt: str,
    active_skills: List[str],
    skill_manager: SkillManager
) -> str:
    """
    Build agent prompt with injected skill instructions.
    
    Optimization: Cache loaded skills to avoid disk I/O.
    """
    if not active_skills:
        return base_prompt
    
    skill_sections = []
    
    for skill_id in active_skills:
        # Load from cache or disk
        skill = skill_manager.get_skill(skill_id)
        if skill and skill.enabled:
            instructions = skill.get_instructions()
            
            # Wrap in XML tags for clear separation
            section = f"""
<skill id="{skill.id}" version="{skill.metadata.version}">
{instructions}
</skill>
"""
            skill_sections.append(section)
    
    # Inject skills between base prompt and conversation
    skills_context = "\n".join(skill_sections)
    
    return f"""{base_prompt}

<available_skills>
You have access to the following skills. Use them when relevant to the task.

{skills_context}
</available_skills>
"""
```

**System Considerations:**

**Performance:**
- **Skill Loading:** Target <50ms for loading all active skills
  - Cache parsed SKILL.md content in memory
  - Lazy load skill resources only when needed
  - Use memory-mapped files for large skill resources
- **Skill Search:** Target <200ms for searching local index
  - Maintain in-memory index of skill metadata
  - Full-text search on name, description, tags
  - LRU cache for frequent searches
- **Skill Installation:** Target <5s for typical skill from Git
  - Parallel downloads for multiple skills
  - Progress indicators for user feedback
  - Resume interrupted downloads

**Scalability:**
- **Number of Skills:** Support up to 1000 installed skills
  - Efficient indexing with SQLite for larger collections
  - Paginated list commands
- **Skill Size:** Limit individual skills to 100MB
  - Configurable limit in config
  - Validation during installation
- **Active Skills per Session:** Recommend max 10 active skills
  - Warn if total skill content exceeds token limit
  - Auto-prioritize by usage frequency

**Reliability:**
- **Atomic Installation:** Use temporary directory + atomic rename
  - Prevents partial skill installations
  - Rollback on validation failure
- **Graceful Degradation:** Continue if skill loading fails
  - Log error but don't crash agent
  - Skip invalid skills with warning
- **Validation:** Strict validation before installation
  - Format checking (SKILL.md required)
  - Security checks (no suspicious files)
  - Metadata completeness

**Resource Usage:**
- **Memory:** Estimate 1-5MB per active skill in memory
  - Cache up to 50 most recent skills
  - LRU eviction policy
- **Disk:** Skills directory typical size 100-500MB
  - Configurable max total size
  - Cleanup old/unused skills
- **Network:** Minimize registry API calls
  - Cache search results for 1 hour
  - Batch update checks

**Security:**
- **Input Validation:**
  - Sanitize skill IDs (no path traversal)
  - Validate Git URLs before cloning
  - Check file sizes before download
- **Sandboxing:**
  - Skills contain only instructions (no code execution in v1.0)
  - Future: Container-based execution for skills with scripts
- **Trust Model:**
  - Optional skill signature verification
  - Configurable trusted sources
  - User confirmation for untrusted sources
- **Data Protection:**
  - Skills cannot access sensitive data by default
  - Skill instructions visible to user
  - No automatic skill updates without consent

**Observability:**
- **Logging:**
  - Skill installation/updates logged
  - Skill loading errors logged
  - Skill usage tracked per session
- **Metrics:**
  - Number of installed/active skills
  - Skill loading time
  - Skill installation success rate
- **User Visibility:**
  - List active skills in session info
  - Show skill version in verbose mode
  - Display skill source and last update

**Operational:**
- **Deployment:** Skills are user-managed, not part of Alphaseek package
- **Updates:** User-initiated or scheduled (if enabled)
- **Backup:** Skills included in session exports
- **Recovery:** Reinstall skills from known sources
- **Migration:** Skills portable across Alphaseek installations

**Dependencies:**

**External Dependencies:**
- `python-frontmatter>=1.0.0`: Parse YAML frontmatter in SKILL.md
- `httpx>=0.24.0`: HTTP client for registry API and downloads
- `gitpython` (optional): Clone skills from Git repositories
- `jsonschema>=4.0.0`: Validate skill metadata against schema
- `watchdog` (optional): Watch skill directories for changes

**Internal Dependencies:**
- `alphaseek.config`: Configuration management
- `alphaseek.models`: Session and skill data models
- `alphaseek.storage`: Storage backend for skills index
- `alphaseek.agent`: Agent manager for prompt injection

**Version Requirements:**
- Python 3.13+
- python-frontmatter >= 1.0.0
- httpx >= 0.24.0
- gitpython >= 3.1 (optional)
- jsonschema >= 4.0.0
- watchdog >= 4.0 (optional)

## 4. Use Cases

**Basic Use Cases:**

### Example 1: Installing and Using a Code Review Skill

**Description:** User wants to improve code review quality using an expert skill.

**Workflow:**
1. Search for code review skills:
   ```bash
   $ alphaseek skills search "code review"
   
   Found 3 skills:
   
   1. core/code-review (v2.1.0)
      Expert code review guidance following industry best practices
      Tags: code-review, quality, best-practices
   
   2. security/code-review (v1.0.0)
      Security-focused code review checklist
      Tags: security, code-review
   ```

2. Install the skill:
   ```bash
   $ alphaseek skills install core/code-review
   
   Installing core/code-review...
   ✓ Downloaded from registry (2.3MB)
   ✓ Validated skill format
   ✓ Installed to ~/.alphaseek/skills/core-code-review
   
   Skill 'core/code-review' v2.1.0 installed successfully!
   ```

3. Start new session with the skill:
   ```bash
   $ alphaseek --new --skills core/code-review
   
   Starting new session with skills: core/code-review
   
   🔥 Alphaseek Agent [Session: abc-123]
   Skills: code-review v2.1.0
   
   You: Review this Python function for potential issues
   [... user pastes code ...]
   
   Agent: I'll review your code following systematic code review practices.
   [... agent applies code review skill guidance ...]
   ```

4. Enable skill in existing session:
   ```bash
   $ alphaseek --session abc-123 --enable-skill core/code-review
   
   ✓ Enabled skill 'core/code-review' for session abc-123
   ```

**Expected Outcome:**
- Skill installed and validated
- Agent has access to expert code review instructions
- Code reviews are more thorough and consistent
- User can reuse skill across multiple sessions

### Example 2: Creating a Team-Specific Deployment Skill

**Description:** Team wants to codify their deployment workflow as a reusable skill.

**Workflow:**
1. Create new skill from template:
   ```bash
   $ alphaseek skills create team/deploy-workflow
   
   Creating new skill: team/deploy-workflow
   ✓ Created skill directory: ./skills/team-deploy-workflow
   ✓ Generated SKILL.md template
   
   Edit ./skills/team-deploy-workflow/SKILL.md to customize your skill.
   ```

2. Edit SKILL.md to document deployment workflow:
   ```markdown
   ---
   name: Team Deployment Workflow
   version: 1.0.0
   description: Our team's standardized deployment process
   author: Platform Team
   tags: [deployment, workflow, team]
   ---
   
   # Team Deployment Workflow
   
   This skill guides the agent through our standardized deployment process.
   
   ## Pre-deployment Checklist
   - [ ] All tests passing
   - [ ] Code review approved
   - [ ] Release notes updated
   - [ ] Database migrations prepared
   
   ## Deployment Steps
   1. Create release branch from main
   2. Run deployment scripts in order: ...
   3. Monitor metrics for 10 minutes
   4. Rollback procedure if needed: ...
   
   [... detailed team-specific instructions ...]
   ```

3. Install the skill locally:
   ```bash
   $ alphaseek skills install ./skills/team-deploy-workflow
   
   Installing from local path...
   ✓ Validated skill format
   ✓ Installed to ~/.alphaseek/skills/team-deploy-workflow
   ```

4. Enable globally for all deployment sessions:
   ```bash
   $ alphaseek skills enable team/deploy-workflow
   
   ✓ Enabled 'team/deploy-workflow' globally
   ```

5. Share with team via Git:
   ```bash
   $ cd skills/team-deploy-workflow
   $ git init
   $ git add .
   $ git commit -m "Add team deployment skill"
   $ git push origin main
   
   # Team members can now install:
   $ alphaseek skills install https://github.com/team/deploy-workflow.git
   ```

**Expected Outcome:**
- Custom skill created with team workflow
- Skill available for all deployment sessions
- Team members can install from shared Git repo
- Deployment process consistent across team

### Example 3: Updating Skills and Managing Versions

**Description:** User wants to keep skills up-to-date and manage different versions.

**Workflow:**
1. Check for updates:
   ```bash
   $ alphaseek skills update --check
   
   Checking for updates...
   
   Updates available:
   - core/code-review: 2.1.0 → 2.3.0
   - python/refactoring: 1.2.0 → 1.4.1
   
   Run 'alphaseek skills update' to install updates.
   ```

2. Update all skills:
   ```bash
   $ alphaseek skills update
   
   Updating skills...
   
   ✓ core/code-review: 2.1.0 → 2.3.0 (3.2MB downloaded)
     - Added: Security review section
     - Fixed: Performance recommendations
   
   ✓ python/refactoring: 1.2.0 → 1.4.1 (1.8MB downloaded)
     - Added: Python 3.13 patterns
     - Updated: Type hinting guidelines
   
   2 skills updated successfully!
   ```

3. View skill versions and info:
   ```bash
   $ alphaseek skills info core/code-review
   
   Skill: core/code-review
   Version: 2.3.0
   Description: Expert code review guidance following industry best practices
   Author: Agent Skills Community
   License: MIT
   Repository: https://github.com/agentskills/core-code-review
   Installed: 2026-01-28 14:22:00
   Last Updated: 2026-02-01 09:15:00
   Status: Enabled (globally)
   Tags: code-review, quality, best-practices
   
   Changelog (2.3.0):
   - Added security review section with OWASP guidelines
   - Improved performance review recommendations
   - Added examples for common code smells
   ```

4. Rollback to previous version (future feature):
   ```bash
   $ alphaseek skills install core/code-review@2.1.0
   
   ✓ Installed core/code-review v2.1.0 (downgrade from 2.3.0)
   ```

**Expected Outcome:**
- Skills kept up-to-date with latest improvements
- User informed of changes in updates
- Version information easily accessible
- Ability to pin or rollback versions if needed

**Advanced Use Cases:**

### Example 4: Session-Specific Skill Configuration

**Description:** Different skills for different types of work sessions.

**Workflow:**
```bash
# Python development session with refactoring + testing skills
$ alphaseek --new --title "Python Refactor" --skills python/refactoring,python/testing

# Security audit session with security-focused skills
$ alphaseek --new --title "Security Audit" --skills security/code-review,security/threat-model

# Deployment session with deployment + monitoring skills
$ alphaseek --new --title "Prod Deploy" --skills team/deploy-workflow,monitoring/alerts
```

**Expected Outcome:**
- Each session has contextually appropriate skills
- Skills don't interfere with unrelated sessions
- Focused agent expertise per session type

### Example 5: Discovering Skills from Multiple Sources

**Description:** User wants to leverage skills from different sources (official, team, personal).

**Configuration:**
```toml
[skills]
discovery_paths = [
    "~/.alphaseek/skills",           # Personal skills
    "~/.cursor/skills",             # Shared with Cursor
    "~/projects/team-skills",       # Team-shared Git repo
    "./skills"                      # Project-specific skills
]
```

**Workflow:**
```bash
$ alphaseek skills list

Installed skills (12):

Personal:
  ✓ my/custom-workflow (v1.0.0)
    Source: local
  
Team:
  ✓ team/deploy-workflow (v2.1.0)
    Source: ~/projects/team-skills
  ✓ team/code-standards (v1.5.0)
    Source: ~/projects/team-skills

Official:
  ✓ core/code-review (v2.3.0)
    Source: https://github.com/agentskills/core-code-review
  ✓ python/refactoring (v1.4.1)
    Source: registry

Project:
  ✓ project/api-patterns (v1.0.0)
    Source: ./skills
```

**Expected Outcome:**
- Skills discovered from all configured sources
- Clear indication of skill source and priority
- Easy sharing of skills across tools and projects

## 5. References

**Related Documents:**
- [Agent Design Document](./agent.md) - Core agent architecture
- [Configuration Design](./UNIFIED_COMMAND.md) - Configuration system
- [Session Management](./IMPLEMENTATION_SUMMARY.md) - Session persistence
- [Project Structure](./PROJECT_STRUCTURE.md) - Overall architecture

**External References:**
- **Agent Skills Specification:** https://agentskills.io/specification
  - Official format specification for SKILL.md files
  - Compatibility guidelines
- **Agent Skills Overview:** https://agentskills.io/home
  - Introduction to Agent Skills concept
  - Ecosystem and adoption
- **Agent Skills GitHub:** https://github.com/agentskills/agentskills
  - Reference implementation
  - Validation library
  - Example skills repository
- **Anthropic Skills Examples:** https://github.com/anthropics/skills
  - Official example skills from Anthropic
  - Best practices and patterns
- **Skills Integration Guide:** https://agentskills.io/integrate-skills
  - Guide for integrating skills into agents
  - API and implementation patterns

**Implementation References:**
- **Code Locations:**
  - `alphaseek/skills/` - Skills management module (to be created)
  - `alphaseek/skills/manager.py` - Main SkillManager class
  - `alphaseek/skills/registry.py` - Skills registry interface
  - `alphaseek/skills/validator.py` - Skill validation logic
  - `alphaseek/skills/loader.py` - Skill loading and parsing
  - `alphaseek/cli.py` - CLI commands for skills
  - `alphaseek/models.py` - Skill data models
  - `alphaseek/agent.py` - Integration with agent prompts

- **Test Files:**
  - `tests/test_skills.py` - Skills management tests
  - `tests/test_skill_validation.py` - Validation tests
  - `tests/test_skill_loading.py` - Loading and parsing tests
  - `tests/fixtures/skills/` - Sample skills for testing

- **Example Implementations:**
  - Look at Cursor's skills implementation (if available)
  - Reference Anthropic's Claude Code skills integration
  - Study other Agent Skills-compatible tools

**Standards and Best Practices:**
- **YAML Frontmatter:** Use python-frontmatter library for parsing
- **Semantic Versioning:** Follow semver for skill versions
- **Git Conventions:** Standard Git tags for skill versions (v1.0.0)
- **Directory Naming:** Lowercase with hyphens (python-refactoring)
- **Skill IDs:** Category/name format (python/refactoring)

---

**Document Version:** 1.0  
**Last Updated:** 2026-02-01  
**Author:** Alphaseek Team  
**Status:** Design Phase
