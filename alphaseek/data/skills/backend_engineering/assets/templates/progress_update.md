# Progress Update Template

Post this comment for tasks taking >2 hours to keep end-users informed.

## Template

```markdown
## Progress Update

**Status:** [X/Y steps complete]

### Completed
- [x] Step 1: [Brief description]
- [x] Step 2: [Brief description]

### In Progress
- [ ] Step 3: [What's being worked on]

### Blockers (if any)
- [Description of blocker]

---
*Continuing...*
```

## Usage

```python
github_post_comment(
    issue_number=42,
    body="""## Progress Update

**Status:** 2/4 steps complete

### Completed
- [x] Created `cache/backend.py` - abstract interface defined
- [x] Created `cache/redis.py` - Redis implementation working

### In Progress
- [ ] Integrating caching into `api/handlers.py`

### Blockers
- None currently

---
*Continuing...*
"""
)
```

## When to Use

- Tasks spanning multiple work sessions
- Tasks taking >2 hours
- When significant milestones are reached
- When blockers are encountered
