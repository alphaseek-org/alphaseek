---
name: backend_engineering
version: 1.0.0
description: Backend development practices for implementing features, handling large tasks, and communicating progress. Covers code organization, implementation workflows, and developer communication protocols.
author: Alphaseek Team
license: MIT
tags: [development, backend, implementation, coding]
dependencies: []
compatibility:
  alphaseek: ">=0.1.0"
---

# Backend Engineering Skill

**Type:** Procedural Knowledge Skill  
**Purpose:** Best practices for backend development and implementation workflows

## Large Implementation Protocol

End-users cannot see internal work. For large tasks, communicate progress via GitHub issue comments.

### Task Size Assessment

| Size | Criteria | Communication Required |
|------|----------|------------------------|
| **Small** | Single file, <30 lines, obvious fix | None |
| **Medium** | 2-3 files, clear scope, <1 hour | Recommended |
| **Large** | 4+ files, new features, >1 hour | **Required** |
| **Complex** | Architecture changes, new subsystems | **Required + Sub-issues** |

### Implementation Workflow

```
1. RECEIVE task assignment
   └─> Understand requirements and scope

2. ASSESS task size
   └─> Small/Medium → proceed directly
   └─> Large/Complex → post implementation plan first

3. COMMUNICATE (for large tasks)
   └─> Post implementation plan to GitHub issue
   └─> Update progress for tasks >2 hours
   └─> Post completion summary before PR

4. IMPLEMENT
   └─> Write clean, maintainable code
   └─> Follow existing codebase patterns
   └─> Write unit tests (required)
   └─> Update documentation as needed

5. COMPLETE
   └─> Post completion summary
   └─> Create PR with context
   └─> Return result to TPM
```

## Communication Templates

**IMPORTANT:** When posting to GitHub issues, NEVER use @-mentions for internal team members (alice, charlie, diana, etc.). These are AI personas, not real GitHub users. Use role descriptions instead (e.g., "the developer", "QA", "the architect").

### Implementation Plan

Post BEFORE starting large tasks using `github_post_comment()`:

```markdown
## Implementation Plan

**Task:** [Brief description]
**Scope:** [X files, Y components]

### Steps
1. [ ] [First step - specific file/component]
2. [ ] [Second step]
3. [ ] [Third step]

### Approach
[Brief technical approach - 2-3 sentences]

---
*Starting implementation...*
```

### Progress Update

Post for tasks taking >2 hours:

```markdown
## Progress Update

**Status:** [X/Y steps complete]

### Completed
- [x] Step 1: [Description]
- [x] Step 2: [Description]

### In Progress
- [ ] Step 3: [Current work]

### Blockers
- [If any]
```

### Completion Summary

Post before creating PR:

```markdown
## Implementation Complete

### Changes
- `path/file1.py`: [What changed]
- `path/file2.py`: [What changed]

### Tests Added
- `test_xyz.py`: [Coverage]

### Ready for Review
PR #[number]: [link]
```

## Code Quality Standards

### Before Committing

- [ ] Code follows existing codebase patterns
- [ ] No type errors (`as any`, `@ts-ignore` forbidden)
- [ ] Unit tests written and passing
- [ ] Documentation updated if needed
- [ ] Self-review completed

### PR Checklist

- [ ] Clear PR title and description
- [ ] Links to parent issue (use `Closes #N`)
- [ ] Tests pass in CI
- [ ] No unrelated changes included

## Anti-Patterns

| Avoid | Do Instead |
|-------|------------|
| Start coding silently on large tasks | Post plan first |
| Work for hours without updates | Post progress every 2+ hours |
| Create PR without context | Post completion summary |
| Leave users guessing | Communicate proactively |
| Dump implementation details | Keep updates concise |
| Mix unrelated changes in PR | One concern per PR |
| Ignore merge conflicts | Resolve ALL conflicts before continuing |
| Read conflicted files without editing | Edit to remove markers, then commit |
| **New PR for review fixes** | **Push fixes to the same PR branch** |

## PR Creation Rules

See `project_management` skill for PR creation rules including:
- Issue linking requirements
- Duplicate PR prevention
- Single PR model guidelines

## Merge Conflict Resolution

When `git merge` fails with conflicts, the task is **NOT complete** until all conflicts are resolved.

### Conflict Resolution Workflow

```
git merge <branch>
    │
    ▼
CONFLICT detected? ──→ NO ──→ Continue normal workflow
    │
    └─ YES ──→ TASK NOT COMPLETE
                │
                ▼
           1. READ conflicted files
              - Identify all files with conflicts
              - Understand both versions of the code
                │
                ▼
           2. EDIT files to resolve
              - Remove ALL conflict markers: <<<<<<<, =======, >>>>>>>
              - Merge both changes appropriately (don't just delete one)
              - Ensure code compiles/runs
                │
                ▼
           3. VERIFY resolution
              - grep for "<<<<<<" returns nothing
              - Code builds successfully
              - Tests pass
                │
                ▼
           4. STAGE resolved files
              git add <resolved-file>
                │
                ▼
           5. COMMIT the merge
              git commit -m "Merge <branch>: resolve conflicts in <files>"
                │
                ▼
           MERGE COMPLETE
```

### Conflict Markers

Conflicted files contain:
```
<<<<<<< HEAD
// Your current branch code (what YOU have)
=======
// Incoming branch code (what THEY have)
>>>>>>> main
```

**Resolution requirements:**
1. Understand what BOTH versions do
2. Decide how to combine them (usually merge both, not pick one)
3. Remove ALL markers (`<<<<<<<`, `=======`, `>>>>>>>`)
4. Ensure resulting code is correct and complete

### Example Resolution

**Before (conflicted):**
```go
func process() error {
<<<<<<< HEAD
    log.Info("Starting process")
    return doWork()
=======
    if err := doWork(); err != nil {
        return fmt.Errorf("process failed: %w", err)
    }
    return nil
>>>>>>> main
}
```

**After (resolved - merged both):**
```go
func process() error {
    log.Info("Starting process")
    if err := doWork(); err != nil {
        return fmt.Errorf("process failed: %w", err)
    }
    return nil
}
```

### Completion Gate

**Task is NOT complete if:**
- Conflict markers exist in any file
- `git status` shows "Unmerged paths"
- Merge commit not created

**Load the `git` skill** for detailed git commands and additional conflict scenarios.

## Available Templates

| Template | Path | Purpose |
|----------|------|---------|
| Implementation Plan | `assets/templates/implementation_plan.md` | Plan posting |
| Progress Update | `assets/templates/progress_update.md` | Status updates |
| Completion Summary | `assets/templates/completion_summary.md` | PR preparation |

## Version History

### 1.1.0 (2026-02-22)
- Added merge conflict resolution workflow
- Added conflict resolution example and completion gate
- Added anti-patterns for conflict handling

### 1.0.0 (Initial)
- Large implementation protocol
- Communication templates
- Code quality standards
