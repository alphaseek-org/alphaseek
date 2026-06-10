---
name: comments_addressing
version: 1.0.0
description: Methodology for systematically addressing PR review comments. Ensures ALL comments are enumerated, tracked, and verified before reporting completion. Use when assigned to address review feedback on a PR.
author: Alphaseek Team
license: MIT
tags: [review, comments, pr, tracking, verification, methodology]
dependencies: []
compatibility:
  alphaseek: ">=0.1.0"
---

# Comments Addressing Skill

**Type:** Procedural Knowledge Skill  
**Purpose:** Systematic methodology to ensure ALL PR review comments are addressed

## Core Problem

When addressing PR review comments, comments often get missed because:
- No enumeration of all comments before starting
- No tracking mechanism for each comment
- No verification that ALL were addressed

This skill provides a **mandatory workflow** to prevent missed comments.

## The Golden Rule

> **Never report "comments addressed" without verifying EVERY comment.**

## Workflow Overview

```
RECEIVE TASK: "Address review comments on PR #X"
       │
       ▼
┌──────────────────────────────────────┐
│  STEP 1: ENUMERATE                   │
│  List ALL review comments from PR    │
│  Create numbered checklist           │
└──────────────────────────────────────┘
       │
       ▼
┌──────────────────────────────────────┐
│  STEP 2: TRACK                       │
│  For EACH comment:                   │
│  - Understand what's requested       │
│  - Mark status: pending/in-progress  │
└──────────────────────────────────────┘
       │
       ▼
┌──────────────────────────────────────┐
│  STEP 3: ADDRESS                     │
│  Handle comments ONE BY ONE          │
│  - Make the change                   │
│  - Update checklist status           │
└──────────────────────────────────────┘
       │
       ▼
┌──────────────────────────────────────┐
│  STEP 4: VERIFY                      │
│  Before reporting completion:        │
│  - Review checklist                  │
│  - Confirm ALL marked complete       │
│  - Double-check nothing missed       │
└──────────────────────────────────────┘
       │
       ▼
REPORT COMPLETION (with checklist)
```

## Step 1: Enumerate All Comments

**BEFORE making any changes**, fetch and list ALL review comments.

Load the appropriate platform skill (e.g., `github`, `gitea`) to fetch comments from the PR.

### Create Enumerated Checklist

After fetching, create a numbered list:

```markdown
## Review Comments Checklist - PR #123

| # | Reviewer | Location | Comment Summary | Status |
|---|----------|----------|-----------------|--------|
| 1 | @maintainer | `src/auth.py:42` | "Add input validation" | ⏳ Pending |
| 2 | @maintainer | `src/auth.py:85` | "Handle edge case for empty token" | ⏳ Pending |
| 3 | @maintainer | General | "Add unit tests for new function" | ⏳ Pending |
| 4 | @reviewer2 | `docs/README.md:15` | "Fix typo in example" | ⏳ Pending |

**Total: 4 comments to address**
```

### Comment Types to Include

| Type | Include? |
|------|----------|
| Review comments (line-specific) | ✅ Yes |
| Review body (overall feedback) | ✅ Yes |
| Conversation comments | ✅ Yes |
| Resolved threads | ⚠️ Check — may need re-verification |
| Bot comments | ❌ No — skip automated comments |

## Step 2: Track Each Comment

For each enumerated comment, understand and categorize:

### Understanding the Request

For each comment, identify:
1. **What** - What change is requested?
2. **Where** - Which file/line?
3. **Why** - What problem does it solve?
4. **How** - What's the expected fix?

### Status Values

| Status | Meaning |
|--------|---------|
| ⏳ Pending | Not started |
| 🔄 In Progress | Currently working on |
| ✅ Addressed | Change made |
| 💬 Clarification Needed | Unclear, need to ask |
| ⏭️ Deferred | Will address separately (with reason) |

### Tracking Format

Update your checklist as you work:

```markdown
| # | Comment Summary | Status | Resolution |
|---|-----------------|--------|------------|
| 1 | "Add input validation" | ✅ Addressed | Added in commit `abc123` |
| 2 | "Handle empty token" | 🔄 In Progress | — |
| 3 | "Add unit tests" | ⏳ Pending | — |
| 4 | "Fix typo" | ✅ Addressed | Fixed in commit `abc123` |
```

## Step 3: Address One by One

### The Minimal Change Principle

> **Address ONLY what the comment asks. Nothing more, nothing less.**

When addressing comments:
- **Focus solely on the feedback** — Do not refactor, improve, or "fix" unrelated code
- **Resist scope creep** — Even if you notice other issues, don't fix them now
- **Smallest possible change** — The fewer lines changed, the easier to review

**Why this matters:**
- Reviewers expect to see only their feedback addressed
- Unrelated changes confuse the review and may introduce new issues
- Keeps the PR focused and mergeable

### Process Each Comment Sequentially

```
FOR each comment in checklist:
    1. Read the full comment context
    2. Understand what's being asked
    3. Make the MINIMAL change to address it
    4. Verify the change addresses the feedback (nothing more)
    5. Update checklist: Status → ✅ Addressed
    6. Note the resolution (commit SHA or brief description)
```

### Addressing Guidelines

| Guideline | Why |
|-----------|-----|
| **One comment at a time** | Prevents context switching errors |
| **Minimal changes ONLY** | Address exactly what was asked, no more |
| **No drive-by fixes** | Unrelated improvements belong in separate PRs |
| **Note your resolution** | Creates audit trail |
| **Commit logically** | Group related fixes, separate unrelated ones |

### When You Can't Address a Comment

If a comment cannot be addressed:

1. **Mark status** as `💬 Clarification Needed` or `⏭️ Deferred`
2. **Document reason** in the Resolution column
3. **Report to TPM** with specific question or deferral justification
4. **Do NOT skip silently**

## Step 4: Verify Completion

**BEFORE reporting "done"**, perform verification:

### Verification Checklist

```markdown
## Pre-Completion Verification

- [ ] All comments enumerated (none missed)?
- [ ] Every comment has a status?
- [ ] All ✅ Addressed or have documented reason?
- [ ] Changes pushed to PR branch?
- [ ] No unintended changes included?
```

### Final Review

1. **Re-read each comment** one more time
2. **Verify each resolution** actually addresses the feedback
3. **Check for stragglers** - any comments you might have missed?
4. **Count verification**: `Addressed (N) + Deferred (M) = Total enumerated`

### Only Then Report Completion

## Completion Report Format

When reporting to TPM that comments are addressed:

```markdown
## Review Comments Addressed - PR #123

### Summary
- **Total comments:** 4
- **Addressed:** 3
- **Deferred:** 1 (with reason)

### Resolution Details

| # | Comment | Status | Resolution |
|---|---------|--------|------------|
| 1 | Add input validation | ✅ | Added `validate_input()` in commit `abc123` |
| 2 | Handle empty token | ✅ | Added null check in commit `abc123` |
| 3 | Add unit tests | ✅ | Added 3 tests in commit `def456` |
| 4 | Refactor to use factory pattern | ⏭️ Deferred | Out of scope - created issue #45 |

### Commits
- `abc123` - fix: add input validation and null checks
- `def456` - test: add unit tests for auth module

### Verification
- [x] All comments enumerated
- [x] All statuses updated  
- [x] Changes pushed to branch

**Ready for re-review.**
```

## Anti-Patterns

| Anti-Pattern | Problem | Correct Approach |
|--------------|---------|------------------|
| Starting without enumeration | Miss comments | ALWAYS enumerate first |
| "I think I got them all" | Uncertainty = missed comments | Verify with checklist |
| Addressing from memory | Miss details | Reference original comment |
| Bulk "addressed all" status | No audit trail | Individual status per comment |
| Skipping unclear comments | Unresolved feedback | Mark as needing clarification |
| Reporting done without verification | Missed comments discovered in re-review | Complete verification checklist |
| **Drive-by fixes** | Unrelated changes confuse review | Address ONLY what was requested |
| **Refactoring while addressing** | Scope creep, new bugs | Minimal changes only |
| **"While I'm here" improvements** | Muddies the PR, blocks merge | Save for separate PR |

## Version History

### 1.0.0 (2026-03-17)
- Initial release
- Core 4-step workflow: Enumerate → Track → Address → Verify
- Minimal change principle
- Completion report format
- Anti-patterns documentation
