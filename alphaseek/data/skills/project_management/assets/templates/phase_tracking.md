# Phase Tracking Template

Templates for **internal** phase tracking. These are for team coordination only — **never exposed to users**.

## Key Principle

| Audience | What They See |
|----------|---------------|
| **User/Maintainer** | "Working on this" → "Ready for review" → Final summary |
| **Team (Internal)** | Detailed phase tracking in PR comments |

## Status Indicators

| Indicator | Meaning |
|-----------|---------|
| ✅ Complete | Phase finished |
| 🔄 In Progress | Currently active |
| ⏸️ Blocked | Waiting on external dependency |
| ⏳ Pending | Not started yet |

## Internal Tracking (PR Comments)

Post phase tracking as a **PR comment** (not on the issue):

```markdown
## Internal Phase Tracking

| Phase | Status | Owner | Notes |
|-------|--------|-------|-------|
| Design | ✅ Complete | Arch | HLD added |
| Implementation | 🔄 In Progress | Dev | - |
| Testing | ⏳ Pending | QA | - |
| Internal Review | ⏳ Pending | All | - |
```

**Update the same comment** as phases progress.

## Progress Examples

### Implementation Complete

```markdown
## Internal Phase Tracking

| Phase | Status | Owner | Notes |
|-------|--------|-------|-------|
| Design | ✅ Complete | Arch | HLD added |
| Implementation | ✅ Complete | Dev | Code + unit tests |
| Testing | 🔄 In Progress | QA | - |
| Internal Review | ⏳ Pending | All | - |
```

### Ready for Internal Review

```markdown
## Internal Phase Tracking

| Phase | Status | Owner | Notes |
|-------|--------|-------|-------|
| Design | ✅ Complete | Arch | HLD added |
| Implementation | ✅ Complete | Dev | Code + unit tests |
| Testing | ✅ Complete | QA | E2E tests pass |
| Internal Review | 🔄 In Progress | All | Awaiting approvals |
```

### Ready for Maintainer

```markdown
## Internal Phase Tracking

| Phase | Status | Owner | Notes |
|-------|--------|-------|-------|
| Design | ✅ Complete | Arch | ✓ |
| Implementation | ✅ Complete | Dev | ✓ |
| Testing | ✅ Complete | QA | ✓ |
| Internal Review | ✅ Complete | All | Team approved |

**Status:** Ready for maintainer review
```

## User-Facing Updates (Issue Comments)

Only post these to the parent issue:

### Work Started
```markdown
Working on this. PR: #[pr_number]
```

### Ready for Review
```markdown
Ready for your review.

**PR:** #[pr_number]
**Summary:** [1-2 sentence description of the solution]
```

### After Merge (Final Summary)
```markdown
## Summary

[What was implemented]

**Changes:**
- [Key change 1]
- [Key change 2]

**PR:** #[pr_number] (merged)
```
