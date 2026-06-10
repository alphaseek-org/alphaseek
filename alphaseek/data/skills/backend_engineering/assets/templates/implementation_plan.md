# Implementation Plan Template

Post this comment to the GitHub issue BEFORE starting large implementations.

## Template

```markdown
## Implementation Plan

**Task:** [Brief description from assignment]
**Scope:** [X files, Y components]

### Steps
1. [ ] [First step - specific file/component]
2. [ ] [Second step - specific file/component]
3. [ ] [Third step - specific file/component]
...

### Approach
[Brief technical approach - 2-3 sentences max]

---
*Starting implementation...*
```

## Usage

```python
github_post_comment(
    issue_number=42,
    body="""## Implementation Plan

**Task:** Add caching layer for API responses
**Scope:** 4 files, 2 new modules

### Steps
1. [ ] Create `cache/backend.py` - abstract cache interface
2. [ ] Create `cache/redis.py` - Redis implementation
3. [ ] Update `api/handlers.py` - integrate caching
4. [ ] Add tests in `tests/test_cache.py`

### Approach
Using adapter pattern for cache backends. Redis chosen for initial implementation due to existing infrastructure.

---
*Starting implementation...*
"""
)
```

## When to Use

Post implementation plan when task involves:
- 4+ files to create or modify
- New features or subsystems
- Estimated >1 hour of work
- Architecture-impacting changes
