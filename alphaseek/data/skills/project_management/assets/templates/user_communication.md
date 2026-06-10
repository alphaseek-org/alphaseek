# User Communication Templates

Templates for user-facing status updates, summaries, and questions.

## Status Update

Use for progress updates during work.

```markdown
## Status Update

**Phase:** [Current phase]
**Progress:** [Brief summary]

### Completed
- [Item with PR link]

### Next Steps
- [What happens next]

### Questions (if any)
- [Question requiring user input]
```

## Completion Summary

Use when work is complete.

```markdown
## ✅ Completed

### Summary
[1-2 sentence description of what was done]

### Pull Requests
- [PR #N: Title](link) - merged
- [PR #M: Title](link) - merged

### Next Steps
- [If any follow-up needed]
```

## Question / Waiting for Input

Use when pausing for user feedback.

```markdown
## ⏸️ Waiting for Your Input

### Question
[Clear, specific question]

### Context
[Brief background if needed]

### Options (if applicable)
1. [Option A] - [brief description]
2. [Option B] - [brief description]

Work is paused until we hear from you.
```

## Progress Update (Milestone)

Use when a major milestone is reached.

```markdown
## 📋 Progress Update

### Completed
- [Phase]: [PR #N] merged

### In Progress
- [Current phase]: [status]

### Next
- [What happens next]
```

## Issue Summary (Internal)

Use when summarizing issue status for stakeholders.

```markdown
## Issue Summary (as of [timestamp])

**Status:** [Design|Implementation|Testing|Complete]
**Progress:** [brief description]

### Completed
- [item 1]
- [item 2]

### In Progress
- [current task]

### Blockers
- [if any]

### Next Steps
- [immediate action]
```

## Best Practices

1. **Be concise** - Users don't need internal details
2. **Link PRs** - Always include PR links for reference
3. **Clear questions** - If asking, be specific
4. **One comment per state change** - Don't spam updates
5. **No @-mentions** - Never mention internal team members (AI personas)
6. **Silence is professional** - Don't nag when waiting for response
