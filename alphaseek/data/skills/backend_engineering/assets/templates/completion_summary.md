# Completion Summary Template

Post this comment when implementation is complete, before creating the PR.

## Template

```markdown
## Implementation Complete

### Changes
- `path/to/file1.py`: [What changed]
- `path/to/file2.py`: [What changed]

### Tests Added
- `test_xyz.py`: [What's tested]

### Ready for Review
PR #[number]: [link]
```

## Usage

```python
github_post_comment(
    issue_number=42,
    body="""## Implementation Complete

### Changes
- `cache/backend.py`: New abstract cache interface
- `cache/redis.py`: Redis implementation with connection pooling
- `api/handlers.py`: Integrated caching for GET endpoints
- `config.py`: Added cache configuration options

### Tests Added
- `tests/test_cache.py`: Unit tests for cache interface and Redis impl

### Ready for Review
PR #156: https://github.com/owner/repo/pull/156
"""
)
```

## When to Use

- After all implementation steps are complete
- Before or immediately after creating the PR
- To give reviewers context about changes
