# PR Comment Templates

Templates for comments on pull requests.

## Requesting Review

Use when assigning reviewers to a PR.

```markdown
## Review Requested

Reviewers assigned:
- Architecture review: (architect role)
- Code review: (developer role)

Please review and provide feedback.
```

## After Team Review Complete

Use when all team reviews are done and PR is ready for maintainer.

```markdown
## Team Review Complete

**Status:** All review comments addressed
**Reviewers:** (roles that reviewed)

@maintainer - Team review is complete. Ready for your review and merge.
```

## On Linked Issue (After Merge)

Use when posting on the linked issue after PR merge.

```markdown
## PR #{number} Merged

The PR has been approved and merged.

Proceeding with next phase.
```

## Review Round Update

Use during review cycles.

```markdown
## Review Round {X}/5

**Status:** [Waiting for fixes / Re-review requested]

### Outstanding Comments
- [Comment 1 summary]
- [Comment 2 summary]

### Next Steps
- [What needs to happen]
```

## Re-Review Request

Use after review comments have been addressed to request the original reviewer(s) to verify the changes.

```markdown
## Re-Review Requested

**Previous Reviewer:** [Role - e.g., Architect, Developer, QA, or Maintainer]
**Review Round:** {X}/5
**Comments Addressed:** Yes

### Changes Made
- [Summary of change 1]
- [Summary of change 2]

**Commit:** `[commit-sha]` (changes addressing feedback)

@[reviewer] - The requested changes have been made. Please re-review when convenient.
```

### When to Use

- After addressing internal review comments (from Arch, Dev, or QA)
- After addressing maintainer review comments
- When pushing fixes to an existing PR

### Key Points

- Always specify which review round this is (e.g., "Round 2/5")
- Reference the specific commit containing the fixes
- Summarize what was changed to help the reviewer
- Use role names for internal reviewers, @-mention for maintainer

## Escalation Notice

Use when escalating after max review rounds.

```markdown
## ⚠️ Escalation

This PR has reached the maximum review rounds (2/2) without resolution.

**Blocking Issues:**
- [Issue 1]
- [Issue 2]

**Escalating to:** [Architect / User]

Please advise on how to proceed.
```

## PR Ready for Merge

Use when maintainer has approved but hasn't merged.

```markdown
## Ready for Merge

✅ Maintainer approved
✅ All checks passed
✅ No conflicts

This PR is ready to be merged.
```
