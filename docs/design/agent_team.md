# Design Document: Agent Team Management

**Alphaseek - Team-Based Agent Orchestration** 🔥

> **Status:** Design Phase  
> **Author:** Alphaseek Team  
> **Date:** 2026-02-12  
> **Version:** 1.0

## 1. Motivation

**Background:**

Alphaseek currently operates as a single-agent system where one agent handles all tasks. In real-world scenarios, complex projects benefit from specialized team members with distinct roles and expertise. The Agent Skills system provides procedural knowledge, but lacks the ability to model team dynamics where different agents have distinct personalities, backgrounds, and responsibilities.

Current limitations:
- No way to model team structure with roles and members
- Single agent handles all tasks regardless of specialization
- No mechanism to delegate work to specialized team members
- No support for team-specific workflows and domain expertise

Users need the ability to:
- Define specialized roles with specific skills and responsibilities
- Create team members with distinct personalities and expertise
- Delegate tasks to appropriate team members
- Maintain team context across conversations
- Execute tasks locally via specialized member agents

**Target:**

Build an Agent Team management system that:
- Allows definition of **roles** specifying agent capabilities and responsibilities
- Supports **members** with personalized introductions tied to roles
- Provides **discovery** of team structure at startup
- Enables **task delegation** to specific members via local AgentExecutor instances
- Integrates team context into the main agent's system prompt
- Provides built-in functions for team interaction (`intro_member`, `assign_task`)

Success criteria:
- Roles and members discoverable from filesystem at startup
- Lightweight team index (name + description) injected into context
- Full specifications loaded on-demand via built-in functions
- Tasks executed locally via AgentExecutor
- Team management adds <100ms to startup time
- CLI commands for listing and inspecting team structure

## 2. Function Specification

**Configuration:**

**Directory Structure:**

```
project_root/
├── team/
│   ├── roles/
│   │   ├── release-manager/
│   │   │   └── SPEC.md
│   │   ├── developer/
│   │   │   └── SPEC.md
│   │   └── qa-engineer/
│   │       └── SPEC.md
│   └── members/
│       ├── k82cn/
│       │   └── INTRO.md
│       ├── alice/
│       │   └── INTRO.md
│       └── bob/
│           └── INTRO.md
└── alphaseek/
    └── ...
```

**Role Definition Format (`SPEC.md`):**

```markdown
---
name: release-manager
description: The owner of project, drives the feature/project to release
skills:
  - project_management
  - github
---

The release manager should follow project management of team to release the features/projects.

## Responsibilities

1. Track project milestones and deadlines
2. Coordinate with team members
3. Manage GitHub issues and PRs

## Expected Outputs

- Release plans
- Progress reports
- Risk assessments
```

**Member Definition Format (`INTRO.md`):**

```markdown
---
name: k82cn
description: A senior release-manager of the project
role: release-manager
---

Lots of tech background, focus on the deadline of projects.

## Background

- 10+ years in project management
- Expert in agile methodologies
- Strong technical understanding

## Communication Style

- Direct and concise
- Data-driven decisions
- Prefers async communication
```

**Configuration File:** `~/.alphaseek/config.toml`

```toml
[team]
# Enable team features
enabled = true

# Path to team directory (contains roles/ and members/ subdirectories)
path = "./team"
```

**Environment Variables:**
- `ALPHASEEK_TEAM_ENABLED`: Enable/disable team features (default: `true`)
- `ALPHASEEK_TEAM_PATH`: Path to team directory (default: `./team`)

**API:**

**Built-in Functions (exposed to agent):**

| Function | Description | Parameters | Returns |
|----------|-------------|------------|---------|
| `intro_member(name)` | Load full INTRO.md content for a member (includes role spec) | `name`: Member ID (string) | Full introduction + role spec |
| `assign_task(ssn, name, task)` | Assign task to member for execution | `ssn`: Session ID, `name`: Member ID, `task`: Task description | Task result string |

**Python API:**

```python
from alphaseek.team import TeamManager

# Initialize team manager
team_manager = TeamManager(
    team_path=Path("./team"),
)

# List roles (lightweight - name + description only)
roles = team_manager.list_roles()
# [{"name": "release-manager", "description": "..."}]

# List members (lightweight - name + description + role only)
members = team_manager.list_members()
# [{"name": "k82cn", "description": "...", "role": "release-manager"}]

# Load full member introduction (includes role spec)
intro = team_manager.intro_member("k82cn")

# Assign task to member (executes via AgentExecutor with member context)
# - Skills and built-in functions automatically available
# - Member's intro + role spec injected as system prompt
result = team_manager.assign_task(
    ssn="session-123",
    name="k82cn",
    task="Create release plan for v1.0",
)
```

**assign_task Implementation Detail:**
```python
def assign_task(self, ssn: str, name: str, task: str) -> str:
    """Assign task using AgentExecutor with member-specific config."""
    from alphaseek.agent import AgentExecutor
    from alphaseek.config import Config
    
    # Load member introduction (includes role spec)
    member_intro = self.intro_member(name)
    member = self._discovery.discover_members()[name]
    
    # Create modified config with member-specific system prompt
    config = Config.load()
    config.system_prompt = f"""You are {member.metadata.name}.

## Your Profile
{member_intro}

## Instructions
Complete the assigned task based on your role and expertise.
"""
    
    # Create executor (reuses existing AgentExecutor)
    # - Skills enabled: member can use available skills
    # - Functions enabled: member can use filesystem, HTTP, etc.
    executor = AgentExecutor(config, session=None)
    
    # Execute task
    response_parts = []
    for _, chunk, _ in executor.send_message(task):
        response_parts.append(chunk)
    
    executor.close()
    return "".join(response_parts)
```

**CLI:**

Following the naming convention (`--verb-noun`):

```bash
# List all discovered roles
alphaseek --list-roles

# List all team members
alphaseek --list-members

# Show specific role specification
alphaseek --show-role release-manager

# Show specific member introduction (includes role spec)
alphaseek --show-member k82cn
```

**Scope:**

**In Scope:**
- Role definition via SPEC.md with YAML frontmatter
- Member definition via INTRO.md with YAML frontmatter
- Team discovery from configured paths at startup
- Lightweight team index injection into agent context
- On-demand loading of full specifications via built-in functions
- Task assignment to members via local AgentExecutor execution
- CLI commands for team inspection
- Singleton pattern for TeamManager (like SkillManager)

**Out of Scope (Future Considerations):**
- Team hierarchy and reporting structure (v2.0)
- Member availability and scheduling (v2.0)
- Task queuing and prioritization (v2.0)
- Member performance tracking (v2.0)
- Real-time collaboration between members (v3.0)
- GUI for team management (v2.0)
- External team registry (v3.0)

**Limitations:**
- Members execute tasks independently (no inter-member communication in v1.0)
- No task result caching (each task is a fresh AgentExecutor instance)
- Maximum one role per member
- No automatic role-based task routing (explicit member selection required)
- Team member execution uses local AgentExecutor instances

**Feature Interaction:**

**Related Features:**
- **Session Management:** Team context injected into sessions
- **Agent Executor:** Reused by `assign_task` for member task execution
- **Configuration System:** Team has dedicated config section
- **Skills System:** Members can use skills during task execution (via AgentExecutor)
- **Functions System:** Members have access to built-in functions (via AgentExecutor)
- **Agent Executor:** Local member execution via AgentExecutor

**Updates Required:**

- **Config (`config.py`):** Add team configuration section
  ```python
  @dataclass
  class Config:
      # ... existing fields ...
      team_enabled: bool = True
      team_path: Path = field(default_factory=lambda: Path.cwd() / "team")
  ```

- **Agent Executor (`executor.py`):** Inject team context into system prompt
  ```python
  def _build_system_prompt(self, config, function_manager, skill_manager) -> str:
      # ... existing code ...
      
      # Add team context if enabled
      if config.team_enabled:
          team_manager = TeamManager(...)
          team_context = team_manager.get_team_context()
          enhanced_prompt += team_context
  ```

- **CLI (`cli.py`):** Add team commands
  ```python
  parser.add_argument("--list-roles", action="store_true")
  parser.add_argument("--list-members", action="store_true")
  parser.add_argument("--show-role", dest="role_name", metavar="ROLE")
  parser.add_argument("--show-member", dest="member_name", metavar="MEMBER")
  ```

**Compatibility:**
- **Backward Compatibility:** Team features are optional; existing setups continue to work
- **Forward Compatibility:** Team metadata ignored by older Alphaseek versions
- **Flame Compatibility:** Flame remains available to tools and storage, not team-member execution

**Breaking Changes:**
- None in v1.0 (team features are additive)

## 3. Implementation Detail

**Architecture:**

```
┌─────────────────────────────────────────────────────────────────┐
│                        Alphaseek CLI                              │
│  ┌───────────────┐  ┌───────────────┐  ┌────────────────────┐  │
│  │   Session     │  │     Team      │  │    Interactive     │  │
│  │   Commands    │  │   Commands    │  │       Chat         │  │
│  └───────┬───────┘  └───────┬───────┘  └─────────┬──────────┘  │
└──────────┼──────────────────┼────────────────────┼──────────────┘
           │                  │                    │
           ▼                  ▼                    ▼
┌─────────────────────────────────────────────────────────────────┐
│                        Core Layer                                │
│  ┌───────────────┐  ┌───────────────┐  ┌────────────────────┐  │
│  │    Session    │  │     Team      │  │       Agent        │  │
│  │    Manager    │  │    Manager    ├──►     Executor       │  │
│  └───────────────┘  └───────┬───────┘  └─────────┬──────────┘  │
│                             │                    │               │
└─────────────────────────────┼────────────────────┼───────────────┘
                              │                    │
                              ▼                    ▼
┌─────────────────────────────────────────────────────────────────┐
│                      Discovery Layer                             │
│  ┌───────────────┐  ┌───────────────────────────────────────┐  │
│  │    Team       │  │              Flame Runtime             │  │
│  │  Discovery    │  │  ┌─────────┐  ┌────────────────────┐  │  │
│  │               │  │  │ Runner  │  │   Task Executor    │  │  │
│  │ roles/  ─────►│  │  └────┬────┘  └─────────┬──────────┘  │  │
│  │ members/ ────►│  │       │                 │              │  │
│  └───────────────┘  │       ▼                 ▼              │  │
│                     │  ┌────────────────────────────────────┐│  │
│                     │  │        Local AgentExecutor         ││  │
│                     │  │  (Member agent + LLM provider)     ││  │
│                     │  └────────────────────────────────────┘│  │
│                     └───────────────────────────────────────┘│  │
└─────────────────────────────────────────────────────────────────┘
```

**Components:**

**1. TeamManager (`alphaseek/team/manager.py`)**
- Responsibilities:
  - Manage team discovery and caching (singleton pattern)
  - Provide lightweight team index for context injection
  - Load full role specifications on-demand
  - Load full member introductions on-demand
  - Execute task assignments via local AgentExecutor
  - Generate team context for system prompt
- Dependencies: TeamDiscovery, AgentExecutor, Config

**2. TeamDiscovery (`alphaseek/team/discovery.py`)**
- Responsibilities:
  - Scan team/roles/ and team/members/ directories
  - Parse YAML frontmatter from SPEC.md and INTRO.md
  - Build and cache role/member indices
  - Resolve member-to-role references
  - Handle discovery path priorities
- Dependencies: pathlib, PyYAML

**3. Team Models (`alphaseek/team/models.py`)**
- Responsibilities:
  - Define RoleMetadata and MemberMetadata dataclasses
  - Define Role and Member entities
  - Provide serialization/deserialization
  - Handle frontmatter parsing
- Dependencies: dataclasses, pathlib

**4. Team Functions (`alphaseek/functions/team.py`)**
- Responsibilities:
  - Register team functions with FunctionManager
  - Wrap TeamManager methods as callable functions
  - Handle function parameter validation
  - Format function responses
- Dependencies: TeamManager, FunctionManager

**5. Task Executor (reuses `alphaseek/agent/executor.py`)**
- Responsibilities:
  - Reuse existing `AgentExecutor` for task execution
  - Build member-specific system prompt with intro context
  - Leverage existing skills and function support
  - Handle AgentExecutor lifecycle
- Dependencies: AgentExecutor, Config, TeamManager
- Note: No new executor module needed - `assign_task` creates an `AgentExecutor` 
  with a custom system prompt that includes the member's introduction and role spec

**Data Structures:**

**RoleMetadata:**
```python
@dataclass
class RoleMetadata:
    name: str           # "release-manager"
    description: str    # "The owner of project..."
    skills: list[str]   # ["project_management", "github"]
```

**MemberMetadata:**
```python
@dataclass
class MemberMetadata:
    name: str           # "k82cn"
    description: str    # "A senior release-manager..."
    role: str           # "release-manager" (reference)
```

**Role:**
```python
@dataclass
class Role:
    id: str                 # Directory name
    path: Path              # Path to role directory
    metadata: RoleMetadata  # Parsed frontmatter
    
    def get_spec(self) -> str:
        """Load full SPEC.md content."""
```

**Member:**
```python
@dataclass
class Member:
    id: str                     # Directory name
    path: Path                  # Path to member directory
    metadata: MemberMetadata    # Parsed frontmatter
    role: Role | None           # Resolved role reference
    
    def get_intro(self) -> str:
        """Load full INTRO.md content."""
```

**Algorithms:**

**Team Discovery Algorithm:**
```python
def discover_team(team_path: Path) -> tuple[dict[str, Role], dict[str, Member]]:
    """
    Discover roles and members from team directory.
    
    1. Scan team_path/roles/ for directories containing SPEC.md
    2. Parse YAML frontmatter from each SPEC.md
    3. Build roles dictionary keyed by directory name
    4. Scan team_path/members/ for directories containing INTRO.md
    5. Parse YAML frontmatter from each INTRO.md
    6. Resolve role references for each member
    7. Build members dictionary keyed by directory name
    
    Returns:
        Tuple of (roles_dict, members_dict)
    """
```

**Context Generation Algorithm:**
```python
def get_team_context(roles: dict, members: dict) -> str:
    """
    Generate lightweight team context for system prompt.
    
    Only includes name + description (not full specs).
    Full content loaded on-demand via functions.
    
    Output format:
    ## Agent Team
    
    You have access to a team of specialized agents.
    
    ### Available Roles
    - **release-manager**: The owner of project...
    
    ### Team Members
    - **k82cn** (release-manager): A senior release-manager...
    
    Use `intro_member(name)` to get full member profile (includes role spec).
    Use `assign_task(ssn, name, task)` to delegate work.
    """
```

**Task Assignment Algorithm:**
```python
def assign_task(ssn: str, name: str, task: str) -> str:
    """
    Assign task to member for local execution.
    
    Reuses AgentExecutor with member-specific configuration.
    
    1. Load member's full introduction (includes role spec)
    2. Create a modified Config with member-specific system prompt
    3. Create AgentExecutor with modified config
       - Skills enabled (uses existing skill support)
       - Functions enabled (uses existing function support)
       - System prompt includes member intro + role spec
    4. Send task as message via executor.send_message()
    5. Return response from executor
    6. Close executor
    
    Benefits of reusing AgentExecutor:
    - Skills automatically available to member agents
    - Built-in functions (filesystem, HTTP, etc.) available
    - Consistent execution model with main agent
    - No code duplication for Flame integration
    """
```

**System Considerations:**

**Performance:**
- **Discovery:** Target <50ms for scanning team/roles/ and team/members/
  - Cache discovery results (singleton pattern)
  - Parse frontmatter lazily or in parallel
- **Context Generation:** Target <10ms for building team context
  - Only include lightweight metadata
  - Full specs loaded on-demand
- **Task Execution:** Depends on Flame infrastructure
  - Reuse Runner instance across tasks
  - Non-blocking async option available

**Scalability:**
- **Number of Roles:** Support up to 100 roles
  - Efficient directory scanning
  - Indexed by role ID
- **Number of Members:** Support up to 500 members
  - Paginated list for CLI
  - LRU cache for loaded introductions
- **Concurrent Tasks:** Depends on Flame executor capacity
  - Each task creates separate service instance
  - Stateless execution allows parallelism

**Reliability:**
- **Graceful Degradation:** Continue if team directory not found
  - Log warning but don't fail startup
  - Team functions return error messages
- **Validation:** Validate frontmatter on discovery
  - Skip invalid entries with warning
  - Require minimum fields (name, description)
- **Flame Errors:** Handle Flame errors gracefully
  - Wrap FlameError in TeamManagerError
  - Return meaningful error messages to agent

**Security:**
- **Path Validation:** Prevent path traversal in role/member IDs
  - Sanitize IDs before constructing paths
  - Resolve symlinks before validation
- **Remote Execution:** Tasks sandboxed to Flame executor
  - Use existing security model from AgentExecutor
  - No access to local filesystem from remote tasks
- **API Key Protection:** API keys loaded on executor, not serialized

**Observability:**
- **Logging:**
  - Team discovery logged at INFO level
  - Role/member loading logged at DEBUG level
  - Task assignment logged at INFO level
- **Metrics:**
  - Number of discovered roles/members
  - Task execution count and duration
  - Discovery scan time

**Dependencies:**

**External Dependencies:**
- `PyYAML>=6.0`: Parse YAML frontmatter
- `flamepy>=0.3.0`: Remote task execution (existing)

**Internal Dependencies:**
- `alphaseek.config`: Configuration management
- `alphaseek.functions.manager`: Function registration
- `alphaseek.agent.executor`: Agent execution patterns
- `alphaseek.providers`: LLM provider access

## 4. Use Cases

**Basic Use Cases:**

### Example 1: Discovering Team at Startup

**Description:** Alphaseek discovers team structure from filesystem when initialized.

**Workflow:**
1. User has defined roles and members in their project:
   ```
   project/
   └── team/
       ├── roles/
       │   ├── release-manager/
       │   │   └── SPEC.md
       │   └── developer/
       │       └── SPEC.md
       └── members/
           ├── k82cn/
           │   └── INTRO.md
           └── alice/
               └── INTRO.md
   ```

2. Start Alphaseek:
   ```bash
   $ alphaseek
   
   🔥 Alphaseek Agent
   Team: 2 roles, 2 members discovered
   
   You: Who is on my team?
   
   Agent: Based on the discovered team structure, you have:
   
   **Roles:**
   - release-manager: The owner of project, drives features to release
   - developer: Implements features and fixes bugs
   
   **Members:**
   - k82cn (release-manager): A senior release-manager, tech background
   - alice (developer): Full-stack developer, Python expert
   ```

**Expected Outcome:**
- Team discovered automatically from filesystem
- Lightweight index injected into agent context
- Agent can describe team without loading full specs

### Example 2: Loading Member Introduction On-Demand

**Description:** Agent loads full member introduction (including role spec) when needed.

**Workflow:**
1. User asks about a team member:
   ```
   You: Tell me more about k82cn and their responsibilities.
   
   Agent: Let me load the full profile for that team member.
   [Calls intro_member("k82cn")]
   
   k82cn is a senior release-manager with the following profile:
   
   **Background:**
   - 10+ years in project management
   - Expert in agile methodologies
   - Strong technical understanding
   
   **Communication Style:**
   - Direct and concise
   - Data-driven decisions
   
   **Role Responsibilities (release-manager):**
   1. Track project milestones and deadlines
   2. Coordinate with team members
   3. Manage GitHub issues and PRs
   ```

**Expected Outcome:**
- Full INTRO.md content loaded on-demand
- Role SPEC.md automatically included
- Agent provides comprehensive member information
- Disk I/O only when needed

### Example 3: Delegating Task to Team Member

**Description:** User assigns a task to a specific team member for execution.

**Workflow:**
1. User requests task delegation:
   ```
   You: Ask k82cn to create a release plan for version 2.0
   
   Agent: I'll assign this task to k82cn, our release manager.
   [Calls assign_task("session-123", "k82cn", "Create release plan for v2.0")]
   
   k82cn's response:
   
   ## Release Plan for Version 2.0
   
   **Timeline:**
   - Code freeze: Feb 20
   - QA testing: Feb 20-25
   - Release: Feb 28
   
   **Key Features:**
   1. Agent Team support
   2. Enhanced skills system
   3. Performance improvements
   
   **Risks:**
   - Flame integration testing needed
   - Documentation updates pending
   ```

**Expected Outcome:**
- Task executed remotely via Flame
- Member's personality/expertise reflected in response
- Result returned to main agent for presentation

### Example 4: CLI Team Inspection

**Description:** User inspects team structure via CLI commands.

**Workflow:**
```bash
# List all roles
$ alphaseek --list-roles

Discovered roles (2):

  • release-manager: The owner of project, drives features to release
  • developer: Implements features and fixes bugs

# List all members
$ alphaseek --list-members

Team members (2):

  • k82cn (release-manager): A senior release-manager, tech background
  • alice (developer): Full-stack developer, Python expert

# Show specific role
$ alphaseek --show-role release-manager

---
name: release-manager
description: The owner of project, drives features to release
skills:
  - project_management
  - github
---

The release manager should follow project management of team...
[... full SPEC.md content ...]

# Show specific member (includes role spec)
$ alphaseek --show-member k82cn

---
name: k82cn
description: A senior release-manager of the project
role: release-manager
---

Lots of tech background, focus on the deadline of projects...
[... full INTRO.md content ...]

---
## Role: release-manager
---

The release manager should follow project management of team...
[... full SPEC.md content ...]
```

**Expected Outcome:**
- Team structure visible from CLI
- Full specifications accessible for review
- Easy debugging of team configuration

**Advanced Use Cases:**

### Example 5: Multi-Member Task Coordination

**Description:** Main agent coordinates work across multiple team members.

**Workflow:**
```
You: We need to release v2.0. Have k82cn create the release plan,
     then ask alice to review the technical implementation.

Agent: I'll coordinate this across the team.

[Calls assign_task(..., "k82cn", "Create release plan for v2.0")]

k82cn's release plan ready:
- Code freeze: Feb 20
- Release: Feb 28

[Calls assign_task(..., "alice", "Review technical implementation for v2.0 release")]

alice's technical review:
- All unit tests passing
- Integration tests need attention
- Documentation 80% complete

Based on both team members' input:
- k82cn has set the release timeline
- alice identified integration tests as a risk
- Recommend: Address test gaps before Feb 20 code freeze
```

**Expected Outcome:**
- Multiple members contribute to single request
- Main agent synthesizes team outputs
- Coordinated workflow across specialists

## 5. References

**Related Documents:**
- [Agent Design Document](./agent.md) - Core agent architecture
- [Skills Design Document](./skills.md) - Skills system (similar patterns)
- [Flame Runtime Design](./flame-runtime.md) - Flame-backed tools and storage
- [Project Structure](./PROJECT_STRUCTURE.md) - Overall architecture

**External References:**
- **Flamepy Documentation:** https://github.com/xflops/flame
  - AgentExecutor reference
  - Remote execution patterns
- **YAML Frontmatter:** https://jekyllrb.com/docs/front-matter/
  - Frontmatter specification

**Implementation References:**

**Code Locations (to be created):**
- `alphaseek/team/` - Team management module
- `alphaseek/team/models.py` - Role and Member data models
- `alphaseek/team/discovery.py` - Team discovery from filesystem
- `alphaseek/team/manager.py` - Main TeamManager class
- `alphaseek/functions/team.py` - Team function registration

**Existing Code to Reuse:**
- `alphaseek/agent/executor.py` - AgentExecutor for task execution (reused by assign_task)
- `alphaseek/skills/manager.py` - Skills available to member agents during task execution
- `alphaseek/functions/manager.py` - Built-in functions available to member agents

**Existing Code References:**
- `alphaseek/skills/manager.py` - Singleton pattern reference
- `alphaseek/skills/discovery.py` - Discovery pattern reference
- `alphaseek/agent/executor.py` - AgentExecutor usage reference
- `alphaseek/cli.py` - CLI command patterns

**Test Files (to be created):**
- `tests/test_team_discovery.py` - Discovery tests
- `tests/test_team_manager.py` - Manager tests
- `tests/test_team_functions.py` - Function registration tests
- `tests/fixtures/team/` - Sample roles and members for testing

---

**Document Version:** 1.0  
**Last Updated:** 2026-02-12  
**Author:** Alphaseek Team  
**Status:** Design Phase
