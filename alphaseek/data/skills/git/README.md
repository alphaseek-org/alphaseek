# Git Skill

Execute git operations via `run_cmd` function for version control workflows.

## Overview

This skill uses the `run_cmd` function to execute git commands. For GitHub authentication, set `GITHUB_TOKEN` environment variable or use SSH URLs.

## Prerequisites

- Git CLI installed and available in PATH
- For private repositories: `GITHUB_TOKEN` env var or SSH key configured

## Quick Start

```python
# Clone a repository
run_cmd(command=["git", "clone", "https://github.com/owner/repo.git"])

# Create a branch
run_cmd(command=["git", "checkout", "-b", "feature/my-feature"], cwd="repo")

# Make changes with write_file...

# Commit changes
run_cmd(command=["git", "add", "."], cwd="repo")
run_cmd(command=["git", "commit", "-m", "feat: add new feature"], cwd="repo")

# Push to remote
run_cmd(command=["git", "push", "-u", "origin", "feature/my-feature"], cwd="repo")

# Create PR using gh CLI (see github skill)
run_cmd(command=["gh", "pr", "create", "--title", "...", "--body", "..."], cwd="repo")
```

## Documentation

- `SKILL.md` - Complete reference with examples
- `README.md` - This file (quick reference)

## Key Features

- Uses standard `run_cmd` function for all operations
- Authentication via environment variables or SSH
- Full git CLI support - any git command works

## Function Reference

```python
run_cmd(
    command: list[str],   # Command with args (e.g., ["git", "status"])
    cwd: str = None,      # Working directory relative to workspace
    timeout: int = 300,   # Timeout in seconds
    env: dict = None      # Additional environment variables
) -> dict
```

**Returns:**
```json
{"success": true, "stdout": "...", "stderr": "...", "returncode": 0}
```

## Common Commands

| Operation | Command |
|-----------|---------|
| Clone | `run_cmd(command=["git", "clone", "url"])` |
| Status | `run_cmd(command=["git", "status"], cwd="repo")` |
| Branch | `run_cmd(command=["git", "checkout", "-b", "name"], cwd="repo")` |
| Commit | `run_cmd(command=["git", "commit", "-am", "msg"], cwd="repo")` |
| Push | `run_cmd(command=["git", "push", "origin", "branch"], cwd="repo")` |
| Pull | `run_cmd(command=["git", "pull"], cwd="repo")` |
| Default Branch | `run_cmd(command=["git", "symbolic-ref", "refs/remotes/origin/HEAD", "--short"], cwd="repo")` |

## Resources

- **Git Documentation:** https://git-scm.com/doc
- **Git Book:** https://git-scm.com/book
- **GitHub CLI:** https://cli.github.com/

## Version

2.1.0 (2026-03-05)
