# Design Document: Tech Lead (TL) Role for PR Ownership

**Alphaseek - PR Review Workflow Enhancement** 🔥

> **Status:** Design Phase  
> **Author:** Alphaseek Team  
> **Date:** 2026-02-26  
> **Version:** 1.1
> **Target:** Gitea Bridge

## 1. Motivation

**Background:**

The current Alphaseek team system routes both Gitea issues and PRs through the TPM (Technical Programme Manager). While TPM is well-suited for driving issue lifecycle (requirements → design → implementation → testing), PR workflows have a different focus:

- **PR focus:** Code quality, review cycles, merge readiness
- **Issue focus:** Requirements, planning, milestone tracking

Current limitations:
- TPM handles both issues and PRs, leading to role overload
- No specialized role for driving PR review cycles
- TPM's issue-centric workflow doesn't map cleanly to PR review loops
- PR owners need dedicated coordination for review → address → approve cycles

**Target:**

Introduce a **Tech Lead (TL)** role that:
1. **Owns PR lifecycle** from creation to merge
2. **Drives review loops**: Assign reviewers, track comments, ensure resolution
3. **Coordinates with TPM**: Notifies TPM when PR is ready for approval/merge
4. **Provides clear handoff**: TPM drives issues → (team members create PRs) → TL drives PRs → TL notifies TPM

Success criteria:
- TL role definition follows existing role conventions (SPEC.md)
- New member "Jason" with TL role, 10+ years experience, strong communication
- Gitea bridge main loop routes:
  - Issues → TPM (unchanged)
  - PRs → TL (new behavior)
- TPM waits for TL notification when PRs are involved
- Clear separation of concerns between TPM (issue lifecycle) and TL (PR lifecycle)

## 2. Function Specification

**Role Distribution:**

| Work Item | Owner | Responsibilities |
|-----------|-------|------------------|
| **Issue** | TPM | Requirements, planning, team coordination, milestone tracking |
| **PR** | TL | Review assignment, comment tracking, merge readiness, approval |

**Workflow Change:**

```
┌─────────────────────────────────────────────────────────────────────┐
│                           ISSUE FLOW                                 │
│                                                                      │
│  Issue Created → TPM receives → TPM assigns Arch/Dev/QA            │
│       │                                                              │
│       ▼                                                              │
│  Team member creates PR ─────────────────────────────────────────┐  │
│  (Dev, Arch, or QA)                                              │  │
│       │                                                          │  │
│       ▼                                                          ▼  │
│  TPM WAITS (does not drive PR)              TL takes ownership      │
│       │                                              │               │
│       │                                              ▼               │
│       │                                     TL drives review loop:  │
│       │                                     - Identifies PR owner   │
│       │                                     - Assigns peer reviewers│
│       │                                     - Tracks comments       │
│       │                                     - Ensures resolution    │
│       │                                              │               │
│       │                                              ▼               │
│       │                                     Team approves PR        │
│       │                                              │               │
│       │                                              ▼               │
│       │                                     TL posts on PR:         │
│       │                                     "Ready for maintainer   │
│       │                                      approval"              │
│       │                                              │               │
│       │                                              ▼               │
│       │                                     Maintainer approves     │
│       │                                     & merges PR             │
│       │                                              │               │
│       │◄─────────── TL notifies TPM ────────────────┘               │
│       │             (comment on linked issue                         │
│       │              after PR merged/closed)                         │
│       ▼                                                              │
│  TPM continues issue workflow (mark done, close issue)              │
└─────────────────────────────────────────────────────────────────────┘

**Configuration:**

**Directory Structure (new files):**

```
alphaseek/data/team/
├── roles/
│   ├── tpm/SPEC.md          # existing - needs update for TL coordination
│   ├── dev/SPEC.md          # existing
│   ├── arch/SPEC.md         # existing
│   ├── qa/SPEC.md           # existing
│   └── tl/SPEC.md           # NEW - Tech Lead role
└── members/
    ├── klaus/INTRO.md       # existing (tpm)
    ├── alice/INTRO.md       # existing (dev)
    ├── bob/INTRO.md         # existing (arch)
    ├── charlie/INTRO.md     # existing (dev)
    ├── diana/INTRO.md       # existing (qa)
    └── jason/INTRO.md       # NEW - Tech Lead member
```

**TL Role Definition (`tl/SPEC.md`):**

```yaml
---
name: tl
description: Tech Lead - owns PR lifecycle, drives review loops, coordinates merge readiness
skills:
  - git
  - communication
---
```

**Jason Member Definition (`jason/INTRO.md`):**

```yaml
---
name: jason
description: Senior Tech Lead with 10+ years experience, excellent communication skills
role: tl
---
```

**Scope:**

**In Scope:**
- TL role SPEC.md definition following existing patterns
- Jason member INTRO.md with TL role assignment
- Gitea bridge main loop modification to route PRs to TL
- TPM spec update: do not assign PR reviewers, wait for TL notification
- `IssueTeamAssignment` model extension to include TL
- Team assignment logic to select TL member
- Gitea prompt template update (`issue_status.j2`)

**Out of Scope (Future Considerations):**
- Multiple TLs per team (v2.0)
- TL-specific skills (e.g., `code_review` skill) - use existing skills for now
- TL dashboard/metrics (v2.0)
- Automated reviewer assignment algorithms (v2.0)
- GitHub bridge (focus on Gitea first)

**Limitations:**
- Single TL per issue team assignment
- TL must be explicitly assigned (no automatic role inference)
- TPM-TL handoff relies on comment-based notification

**Feature Interaction:**

**Related Features:**
- **Team Manager (`alphaseek/team/manager.py`):** Needs TL selection in `assign_issue_team()`
- **Gitea Bridge (`alphaseek/bridges/gitea/bridge.py`):** Main loop routing logic
- **Gitea Prompt Template (`alphaseek/bridges/gitea/prompts/issue_status.j2`):** Role instruction routing
- **TPM Role (`alphaseek/data/team/roles/tpm/SPEC.md`):** Needs update for TL coordination
- **IssueTeamAssignment (`alphaseek/team/models.py`):** Needs `tl` field

**Updates Required:**

1. **`alphaseek/team/models.py`:**
   ```python
   @dataclass
   class IssueTeamAssignment:
       tpm: str
       tl: str  # NEW
       architect: str
       dev_coder: str
       dev_reviewer: str
       qa: str
   ```

2. **`alphaseek/team/manager.py`:**
   - Add TL selection logic in `assign_issue_team()`
   - Update `get_issue_team_context()` to include TL

3. **`alphaseek/bridges/gitea/bridge.py`:**
   - Pass `is_pr` flag to prompt template
   - Template handles routing to TL vs TPM

4. **`alphaseek/bridges/gitea/prompts/issue_status.j2`:**
   - Add conditional: if PR → "Follow TL role spec", else → "Follow TPM role spec"
   - Update team section to show TL

5. **TPM Role Spec (`tpm/SPEC.md`):**
   - Add "With TL" interaction section
   - Document: "Do NOT assign PR reviewers - TL owns PR lifecycle"
   - Document: "Wait for TL notification when PR is created"

**Compatibility:**
- **Backward Compatibility:** Existing workflows continue if TL not assigned (falls back to TPM)
- **Forward Compatibility:** TL field in IssueTeamAssignment is optional initially

**Breaking Changes:**
- None. TL is additive; existing TPM workflows continue to work.

## 3. Implementation Detail

**Architecture:**

```
┌─────────────────────────────────────────────────────────────────────┐
│                        Gitea Bridge                                  │
│                                                                      │
│  ┌────────────────────────────────────────────────────────────────┐ │
│  │                    _build_issue_prompt()                        │ │
│  │                                                                  │ │
│  │   is_pr = self._is_pull_request(issue)                         │ │
│  │   render_template("issue_status.j2", is_pr=is_pr, ...)         │ │
│  └────────────────────────────────────────────────────────────────┘ │
│                                                                      │
│  ┌────────────────────────────────────────────────────────────────┐ │
│  │                    issue_status.j2 (template)                   │ │
│  │                                                                  │ │
│  │   {% if is_pr %}                                                │ │
│  │       Follow your TL role spec for PR review workflow.          │ │
│  │   {% else %}                                                    │ │
│  │       Follow your TPM role spec for workflow...                 │ │
│  │   {% endif %}                                                   │ │
│  └────────────────────────────────────────────────────────────────┘ │
│                                                                      │
└─────────────────────────────────────────────────────────────────────┘
                              │
                              ▼
┌─────────────────────────────────────────────────────────────────────┐
│                        Team Manager                                  │
│                                                                      │
│  assign_issue_team():                                               │
│    - Select TPM member                                              │
│    - Select TL member (NEW)                                         │
│    - Select Architect, Devs, QA                                     │
│                                                                      │
│  get_issue_team_context():                                          │
│    - Include TL in team context                                     │
│    - Document TL responsibilities                                   │
└─────────────────────────────────────────────────────────────────────┘
```

**Components:**

**1. TL Role Spec (`alphaseek/data/team/roles/tl/SPEC.md`)**

Key sections:
- **Core Identity:** Owns PR lifecycle, drives review loops
- **Deliverable Rule:** Coordinates reviewers, ensures comments addressed
- **Key Responsibilities:**
  1. Identify PR owner (whoever created the PR)
  2. Assign peer reviewers from the team
  3. Track review comments and ensure resolution
  4. When team approves: Post comment on PR asking maintainer for approval
  5. After PR merged/closed: Post comment on linked issue notifying TPM to move forward
- **Role Interactions:**
  - With Maintainer: Requests final approval on PR after team review complete
  - With TPM: Notifies via issue comment after PR merged/closed
  - With Dev/Arch/QA: Assigns review tasks, tracks progress
- **Workflow:** PR created → Assign reviewers → Review loop → Team approves → Request maintainer approval → PR merged → Notify TPM on issue
- **Anti-Patterns:** Don't close issues (TPM's job), don't merge PRs (maintainer's job)

**2. Jason Member (`alphaseek/data/team/members/jason/INTRO.md`)**

Key sections:
- **Background:** 10+ years tech lead experience
- **Expertise:** Code review, team coordination, PR management
- **Communication Style:** Clear, actionable feedback, consensus-building

**3. IssueTeamAssignment Update (`alphaseek/team/models.py`)**

```python
@dataclass
class IssueTeamAssignment:
    tpm: str
    tl: str  # NEW - Tech Lead for PR ownership
    architect: str
    dev_coder: str
    dev_reviewer: str
    qa: str
    
    def to_dict(self) -> dict[str, Any]:
        return {
            "tpm": self.tpm,
            "tl": self.tl,  # NEW
            "architect": self.architect,
            "dev_coder": self.dev_coder,
            "dev_reviewer": self.dev_reviewer,
            "qa": self.qa,
        }
    
    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> IssueTeamAssignment:
        return cls(
            tpm=data["tpm"],
            tl=data.get("tl", data["tpm"]),  # Fallback to TPM for backward compat
            architect=data["architect"],
            dev_coder=data["dev_coder"],
            dev_reviewer=data["dev_reviewer"],
            qa=data["qa"],
        )
```

**4. Team Manager Update (`alphaseek/team/manager.py`)**

```python
def assign_issue_team(self, models: list[str] | None = None, 
                      config: TeamAssignmentConfig | None = None) -> IssueTeamAssignment:
    # ... existing selection logic for TPM ...
    
    # Select TL (NEW)
    tl_count = config.get_role_count("tl") or config.get_role_count("tech_lead") or 1
    tl_candidates = select_members_for_role("tl", tl_count, assigned)
    if not tl_candidates:
        tl_candidates = select_members_for_role("tech_lead", tl_count, assigned)
    if not tl_candidates:
        # Fallback to TPM if no TL available
        tl_candidates = [tpm]
        logger.warning(f"[TEAM-MANAGER] No TL role found, using TPM {tpm}")
    tl = tl_candidates[0] if tl_candidates else tpm
    assigned.update(tl_candidates)
    
    return IssueTeamAssignment(
        tpm=tpm,
        tl=tl,  # NEW
        architect=architect,
        dev_coder=dev_coder,
        dev_reviewer=dev_reviewer,
        qa=qa,
    )
```

**5. Gitea Bridge Update (`alphaseek/bridges/gitea/bridge.py`)**

```python
def _build_issue_prompt(self, issue, issue_state, all_messages, session) -> str:
    team = issue_state.team_assignment
    is_pr = self._is_pull_request(issue)
    
    # ... existing code ...
    
    return render_template(
        "issue_status.j2",
        # ... existing params ...
        is_pr=is_pr,  # NEW - pass to template for role routing
    )
```

**6. Gitea Prompt Template Update (`alphaseek/bridges/gitea/prompts/issue_status.j2`)**

Current (line 77):
```jinja2
Follow your TPM role spec for workflow and communication rules.
```

Updated:
```jinja2
{% if team %}
### Your Team
- TL (Tech Lead): {{ team.tl }}
- Architect: {{ team.architect }}
- Developer (coding): {{ team.dev_coder }}
- Developer (review): {{ team.dev_reviewer }}
- QA: {{ team.qa }}

### Task
Review the issue state and decide your next action. Use `assign_task(ssn="{{ session_id }}", name="<member>", task="<task>")` to delegate work.

**IMPORTANT**:
- If state shows "NO CHANGE", do NOT post another comment. Wait silently.
- If state shows "UNADDRESSED CODE REVIEW THREAD(S)", respond to those specific code comments.
- If state shows "UNADDRESSED USER COMMENT(S)", review and respond to those comments.
- If there are **STALE sub-issues or PRs** (⚠️ marked), follow up with the assigned team member.
{{ pr_enforcement }}

{% if is_pr %}
Follow your TL role spec for PR review workflow and communication rules.
{% else %}
Follow your TPM role spec for workflow and communication rules.
{% endif %}
{% else %}
...
{% endif %}
```

**Data Structures:**

```python
# Updated IssueTeamAssignment
@dataclass
class IssueTeamAssignment:
    tpm: str           # Issue lifecycle owner
    tl: str            # PR lifecycle owner (NEW)
    architect: str     # Design decisions
    dev_coder: str     # Implementation
    dev_reviewer: str  # Code review
    qa: str            # Testing
```

**System Considerations:**

**Performance:**
- TL selection adds negligible overhead (single member lookup)
- No additional API calls required

**Reliability:**
- Graceful fallback to TPM if no TL available
- Existing workflows continue to work
- Backward compatible: old state without `tl` field will use TPM as fallback

**Security:**
- No new security considerations
- TL has same access level as other team members

**Observability:**
- Log TL selection in team assignment
- Track PR-specific metrics (review cycles, time to merge)

## 4. Use Cases

### Example 1: Issue with PR Creation

**Workflow:**

1. User creates issue #42: "Add feature X"
2. Gitea bridge routes issue to TPM (Klaus)
3. TPM coordinates: Arch designs, Dev implements, QA prepares tests
4. Team member (Dev/Arch/QA) creates PR #43 referencing issue #42
5. Gitea bridge detects PR #43, routes to TL (Jason)
6. TL assigns peer reviewers, tracks comments, ensures resolution
7. Team approves PR. TL posts on PR #43:
   ```
   ## Team Review Complete
   
   **Status:** All review comments addressed
   **Reviewers:** alice (approved), bob (approved)
   
   @maintainer - Ready for your approval and merge.
   ```
8. Maintainer approves and merges PR #43
9. TL posts on issue #42 (linked issue):
   ```
   ## PR #43 Merged
   
   PR has been approved and merged.
   @TPM please proceed with issue closure.
   ```
10. TPM sees notification, closes issue #42

### Example 2: Direct PR (No Issue)

**Workflow:**

1. User creates PR #50: "Fix typo in README"
2. Gitea bridge detects PR, routes to TL (Jason)
3. TL assigns reviewer, tracks feedback
4. Team approves. TL posts on PR #50:
   ```
   @maintainer - Ready for your approval and merge.
   ```
   5. Maintainer merges PR #50
   6. TL posts summary (no linked issue, so just on PR):
   ```
   PR complete. Merged successfully.
   ```

### Example 3: TPM-TL Coordination

**Workflow (TPM perspective):**

1. TPM receives issue #60
2. TPM assigns Arch for design, Dev for implementation
3. Team member (Arch/Dev/QA) creates PR #61
4. **TPM does NOT assign reviewers** (TL's job)
5. TPM waits for TL notification
6. TL notifies: "PR #61 ready for merge"
7. TPM continues issue workflow

**Workflow (TL perspective):**

1. Gitea bridge routes PR #61 to TL
2. TL identifies PR owner (whoever created the PR - could be dev, arch, or qa)
3. TL assigns reviewers (dev_reviewer, arch if needed)
4. TL drives review loop:
   - Post: "Review requested from @reviewer"
   - Track: Wait for review comments
   - Post: "Please address feedback @owner"
   - Track: Wait for fixes
   - Post: "Re-review requested @reviewer"
5. Team approves. TL posts on PR #61:
   ```
   @maintainer - Team review complete. Ready for your approval.
   ```
6. Maintainer approves and merges PR #61
7. TL posts on issue #60 (linked issue):
   ```
   PR #61 merged. @TPM please proceed with next steps.
   ```

## 5. Implementation Checklist

| # | Task | File | Priority |
|---|------|------|----------|
| 1 | Create TL role SPEC.md | `alphaseek/data/team/roles/tl/SPEC.md` | High |
| 2 | Create Jason member INTRO.md | `alphaseek/data/team/members/jason/INTRO.md` | High |
| 3 | Add `tl` field to IssueTeamAssignment | `alphaseek/team/models.py` | High |
| 4 | Add TL selection in assign_issue_team() | `alphaseek/team/manager.py` | High |
| 5 | Update get_issue_team_context() for TL | `alphaseek/team/manager.py` | High |
| 6 | Pass `is_pr` to template | `alphaseek/bridges/gitea/bridge.py` | Medium |
| 7 | Update issue_status.j2 for TL routing | `alphaseek/bridges/gitea/prompts/issue_status.j2` | Medium |
| 8 | Update TPM spec for TL coordination | `alphaseek/data/team/roles/tpm/SPEC.md` | Medium |
| 9 | Add tests for TL selection | `tests/test_team_manager.py` | Low |

## 6. References

**Related Documents:**
- [Agent Team Design](./agent_team.md) - Team management system
- [GitHub Bridge Design](./github_bridge.md) - Issue/PR handling (for reference)
- [TPM Role Spec](../alphaseek/data/team/roles/tpm/SPEC.md) - TPM responsibilities

**Implementation Files (Gitea-focused):**
- `alphaseek/data/team/roles/tl/SPEC.md` - TL role definition (to create)
- `alphaseek/data/team/members/jason/INTRO.md` - Jason member (to create)
- `alphaseek/team/models.py` - IssueTeamAssignment (to update)
- `alphaseek/team/manager.py` - Team assignment (to update)
- `alphaseek/bridges/gitea/bridge.py` - Gitea bridge (to update)
- `alphaseek/bridges/gitea/prompts/issue_status.j2` - Prompt template (to update)
- `alphaseek/data/team/roles/tpm/SPEC.md` - TPM spec (to update)

**Test Files (to update):**
- `tests/test_team_manager.py` - Add TL selection tests

---

**Document Version:** 1.1  
**Last Updated:** 2026-02-26  
**Author:** Alphaseek Team  
**Status:** Design Phase
