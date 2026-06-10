---
name: project_management
version: 1.2.0
description: Project management methodology for coordinating work, tracking progress, and managing workflows. Covers loop control, history summarization, task delegation, and user communication templates. Pure PM knowledge without role-specific context.
author: Alphaseek Team
license: MIT
tags: [management, coordination, planning, workflow, templates]
dependencies: []
compatibility:
  alphaseek: ">=0.1.0"
---

# Project Management Skill

**Type:** Procedural Knowledge Skill  
**Purpose:** Methodology and templates for coordinating work and managing project workflows

## Quick Reference

### Single PR Model

All work (design, implementation, testing) is delivered in **one PR**:

1. **Design** - Arch creates HLD in the PR
2. **Implementation** - Dev adds code and unit tests
3. **Testing** - QA adds e2e tests and validates
4. **Internal Review** - Team reviews and approves internally
5. **Maintainer Review** - User/maintainer gives final approval
6. **Merge** - PR merged, issue closed

### Review Flow

```
Team Work (internal)          User/Maintainer (external)
─────────────────────         ────────────────────────────
Arch: HLD ──┐
Dev: Code ──┼── Single PR ──► Internal Review ──► Maintainer Review ──► Merge
QA: Tests ──┘                 (Arch, Dev, QA)     (final approval)
```

**Key Principle:** User/maintainer reviews **once** after team has completed and internally approved all work.

### Status Indicators

| Indicator | Meaning |
|-----------|---------|
| ✅ Complete | Phase finished |
| 🔄 In Progress | Currently active |
| ⏸️ Blocked | Waiting or paused |
| ⏳ Pending | Not started |

## Core Principles

### Single PR Workflow

All deliverables go into one PR:
- **HLD** - Design document (created first)
- **Code** - Implementation with unit tests
- **Tests** - E2E/integration tests

Team collaborates internally on the PR. User/maintainer reviews only the final result.

### Maximum Iteration Rule

Prevent infinite back-and-forth:

- **Max 5 rounds** for internal review/revision
- **Max 5 cycles** for test-fix iterations
- After max rounds → escalate or decide
- Track explicitly: "Round 1/5", "Round 2/5", etc.

| Activity | Max Rounds |
|----------|------------|
| Internal team review | 5 |
| Test-fix cycles | 5 |
| Maintainer review fixes | 5 |

### Deadlock Resolution

When stuck after max rounds:
- **No agreement** → Decision maker makes final call
- **External blocker** → Pause and escalate
- **Scope creep** → Propose scope reduction

### Workflow Principles

- **Single PR** - One PR per issue, contains all deliverables
- **Internal first** - Team reviews before user sees it
- **Single source of truth** - PR is the work artifact
- **Clear ownership** - Each phase has an owner
- **Visible progress** - Status always known
- **Explicit handoffs** - Clear phase transitions

## Task Delegation

### Required Format

⚠️ **MANDATORY when assigning tasks.**

```markdown
TASK: [Clear, specific goal]
REPO: [owner/repo-name]
ISSUE: #[issue_number]
PR: #[pr_number] (if applicable)
BRANCH: [branch-name] (REQUIRED if PR exists)
CONTEXT: [Relevant background]
EXPECTED OUTPUT: [Deliverable format - usually a PR]
CONSTRAINTS: [Time, scope, dependencies]
WORKFLOW: [Include workflow requirements - team members don't have project_management skill]
```

| Field | Required | Description |
|-------|----------|-------------|
| TASK | ✅ | Clear, specific goal |
| REPO | ✅ | Repository (`owner/repo` format) |
| ISSUE | ✅ | Parent issue number |
| CONTEXT | ✅ | Background from issue |
| EXPECTED OUTPUT | ✅ | What to deliver |
| WORKFLOW | ✅ | Workflow requirements (see below) |
| PR | ⬜ | Only if task relates to existing PR |
| **BRANCH** | ⚠️ | **REQUIRED if PR exists** - the PR's head branch |
| CONSTRAINTS | ⬜ | Optional time/scope limits |

### ⚠️ BRANCH Field (CRITICAL for PR Tasks)

**When delegating tasks for an existing PR, you MUST include the BRANCH field.**

Without the branch name, assignees may create a new branch/PR instead of updating the existing one.

```markdown
# ✅ CORRECT - includes branch for PR task
PR: #15
BRANCH: feat/issue-12-shim-config-migration

# ❌ WRONG - missing branch (may cause new PR creation)
PR: #15
```

**How to get the branch name:**

Load the platform skill to retrieve the PR's head branch.

### WORKFLOW Field (CRITICAL)

⚠️ **Team members (Dev, Arch, QA) do NOT have the `project_management` skill.**

TPM **MUST** include key workflow requirements in every task assignment:

```markdown
WORKFLOW:
- Single PR model: All work for this issue goes into ONE PR
- PR title/description: Focus on the ISSUE being solved, NOT individual tasks
  - Title format: `<type>(scope): <issue summary>` (Conventional Commits)
  - Types: feat, fix, docs, refactor, test, chore, perf, ci
  - Breaking changes: append `!` before colon
  - Example: `feat(auth): add OAuth2 support` (NOT `feat(auth): add HLD for OAuth2`)
- PR body must include `Closes #[issue_number]` to auto-close issue on merge
- Do NOT create sub-issues — the PR is the tracking artifact
```

**Assignee must:**
1. Clone REPO before any file operations (distributed system - no shared filesystem)
2. Check for AGENTS.md in repo root for repo-specific guidance

> **Full template with examples:** `assets/templates/task_assignment.md`

### Delegation Principles

- **Specific** - Clear goal, not vague direction
- **Contextual** - Include relevant background
- **Bounded** - Define constraints and scope
- **Trackable** - Expected output is verifiable
- **Locatable** - Include repo; working dir if available

## Phase Tracking

Track progress via PR status. **Do NOT create sub-issues** — the single PR is the tracking artifact.

### User-Facing Status (External)

Users see only two states:

| Status | Meaning |
|--------|---------|
| 🔄 In Progress | Team is working on solution |
| ✅ Ready for Review | PR ready for maintainer review |

**Do NOT expose internal phases** (design, implementation, testing, internal review) to users.

### Internal Tracking (Team Only)

Team tracks phases internally via PR comments or team channels — never on the parent issue.

> **Internal tracking templates:** `assets/templates/phase_tracking.md`

## Communication Guidelines

### Internal Team Members Rule

⚠️ **NEVER use @-mentions for internal team members in user-facing comments.**

Internal team members are AI personas, NOT real issue tracker users:
- ✅ Use role names: "Dev", "QA", "Arch"
- ❌ Never use: `@alice`, `@charlie`, `@diana`

### Status Update Principles

- Brief and factual
- Focus on progress and blockers
- Include next steps
- Link to details (don't paste everything)
- **One message per state change** - no nagging
- **Silence is professional** when waiting for response

> **User communication templates:** `assets/templates/user_communication.md`

## Escalation Framework

### Escalation Triggers

- Max rounds reached without resolution
- External dependency blocking progress
- Critical issue discovered
- Scope dispute requiring decision

### Escalation Format

```markdown
## Escalation: [Brief title]

**Issue:** [What's blocked]
**Impact:** [Consequence of delay]
**Attempts:** [What was tried]
**Request:** [What's needed]
**Options:** [If applicable]
```

## Scope Management

### Scope Change Handling

1. **Identify** - Recognize scope creep early
2. **Assess** - Evaluate impact on timeline/effort
3. **Decide** - Accept, defer, or reject
4. **Document** - Record decision and rationale

### Scope Boundaries

- **In scope** - Explicitly agreed deliverables
- **Out of scope** - Explicitly excluded items
- **Deferred** - Future work, not this iteration

## Available Resources

### Workflows

| Workflow | Path | Purpose |
|----------|------|---------|
| Issue Workflow | `assets/workflows/issue_workflow.md` | Standard issue lifecycle with phase tracking |
| PR Workflow | `assets/workflows/pr_workflow.md` | PR review and merge process |

### Templates

| Template | Path | Purpose |
|----------|------|---------|
| Task Assignment | `assets/templates/task_assignment.md` | Task delegation format with examples |
| Phase Tracking | `assets/templates/phase_tracking.md` | Progress tracking on issues |
| User Communication | `assets/templates/user_communication.md` | Status updates and completion summaries |
| PR Comments | `assets/templates/pr_comments.md` | Review requests and merge notifications |

## Anti-Patterns

| Anti-Pattern | Problem | Better Approach |
|--------------|---------|-----------------|
| Infinite loops | No progress, wasted effort | Enforce max rounds |
| Scope creep | Unbounded growth | Strict scope discipline |
| Silent blockers | Hidden delays | Surface blockers early |
| Status vacuum | Unknown progress | Regular status updates |
| Raw dumps | Information overload | Summarize appropriately |
| Missing handoffs | Unclear ownership | Explicit transitions |
| Skipping gates | Wasted effort on rejected work | Verify before proceeding |
| @-mentioning AI personas | Pings wrong users | Use role names |
| PR without issue link | No traceability, duplicate work risk | Always link PR to issue |
| Duplicate PR | Wasted effort, conflicts | Check for existing PRs before creating |
| Creating sub-issues | Fragments tracking | Use single PR model |

## PR Creation Rules (CRITICAL)

**Before creating any PR:**

1. **Link to issue** - Every PR MUST reference the parent issue
   - Use `Closes #N` in PR body (where N is the **issue number**, not PR number)
   - This auto-closes the issue when PR is merged

2. **Check for duplicates** - Verify no existing PR addresses the same issue
   - Search open PRs for the issue number
   - Check if another team member is already working on it
   - If duplicate exists, coordinate or close yours

3. **Single PR per issue** - All deliverables (HLD, code, tests) go into ONE PR
   - Do NOT create separate PRs for design, implementation, and testing
   - Do NOT create sub-issues for phase tracking

4. **Updating existing PRs** - When addressing review comments:
   - Push to the existing PR branch (do NOT create a new PR)
   - The PR updates automatically when you push to its branch
