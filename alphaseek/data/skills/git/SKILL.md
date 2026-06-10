---
name: git
version: 2.1.0
description: Git version control operations via run_cmd function. Use for cloning repositories, pushing changes, creating branches, committing code, and managing git workflows.
author: Alphaseek Team
license: MIT
tags: [git, version-control, cli, repository, branch, commit, push, clone]
dependencies: []
required_functions: ["run_cmd"]
compatibility:
  alphaseek: ">=0.1.0"
---

# Git Skill

**Type:** Function Skill  
**Purpose:** Execute git operations via `run_cmd` function for version control workflows

## Overview

This skill uses the `run_cmd` function to execute git commands. For GitHub authentication, set `GITHUB_TOKEN` environment variable or configure it in your shell.

**Key Use Cases:**
- Cloning repositories (public and private)
- Pushing changes to remote repositories
- Creating and switching branches
- Committing changes
- Managing remote repositories
- Viewing history and diffs

## The `run_cmd` Function

### Function Signature

```python
run_cmd(command: list[str], cwd: str = None, timeout: int = 300, env: dict = None) -> dict
```

### Parameters

| Parameter | Type | Required | Description |
|-----------|------|----------|-------------|
| `command` | list[str] | Yes | Command with arguments (e.g., ["git", "status"]) |
| `cwd` | str | No | Working directory relative to workspace |
| `timeout` | int | No | Timeout in seconds (default: 300) |
| `env` | dict | No | Additional environment variables |

### Return Value

```json
{
  "success": true,
  "stdout": "command output",
  "stderr": "error output",
  "returncode": 0
}
```

On failure:
```json
{
  "success": false,
  "error": "error message",
  "stdout": "...",
  "stderr": "...",
  "returncode": 1
}
```

### Authentication

For GitHub operations requiring authentication, use one of:
1. Set `GITHUB_TOKEN` environment variable
2. Pass token via `env` parameter: `env={"GITHUB_TOKEN": "..."}`
3. Use SSH URLs: `git@github.com:owner/repo.git`

## Git Commands via `run_cmd`

### Clone Repository

```python
# Clone public repository
run_cmd(command=["git", "clone", "https://github.com/owner/repo.git"])

# Clone to specific directory
run_cmd(command=["git", "clone", "https://github.com/owner/repo.git", "my-repo"])

# Clone private repository with token
run_cmd(command=["git", "clone", "https://github.com/owner/private-repo.git"], 
        env={"GITHUB_TOKEN": "..."})
```

### Check Status

```python
# Status in workspace root
run_cmd(command=["git", "status"])

# Status in specific repo directory
run_cmd(command=["git", "status"], cwd="repo-name")
```

### Branch Operations

```python
# Create and switch to new branch
run_cmd(command=["git", "checkout", "-b", "feature/new-feature"], cwd="repo")

# List branches
run_cmd(command=["git", "branch", "-a"], cwd="repo")

# Switch branch
run_cmd(command=["git", "checkout", "main"], cwd="repo")

# Delete branch
run_cmd(command=["git", "branch", "-d", "feature/old-feature"], cwd="repo")
```

### Stage and Commit

```python
# Stage all changes
run_cmd(command=["git", "add", "."], cwd="repo")

# Stage specific files
run_cmd(command=["git", "add", "src/file.py", "tests/test_file.py"], cwd="repo")

# Commit with message
run_cmd(command=["git", "commit", "-m", "feat: add new feature"], cwd="repo")

# Stage and commit in one command
run_cmd(command=["git", "commit", "-am", "fix: resolve bug"], cwd="repo")
```

### Push Changes

```python
# Push to origin
run_cmd(command=["git", "push", "origin", "main"], cwd="repo")

# Push and set upstream
run_cmd(command=["git", "push", "-u", "origin", "feature/new-feature"], cwd="repo")

# Force push (use with caution)
run_cmd(command=["git", "push", "--force", "origin", "feature-branch"], cwd="repo")
```

### Pull and Fetch

```python
# Pull latest changes
run_cmd(command=["git", "pull"], cwd="repo")

# Pull with rebase
run_cmd(command=["git", "pull", "--rebase"], cwd="repo")

# Fetch all remotes
run_cmd(command=["git", "fetch", "--all"], cwd="repo")
```

### View History

```python
# View log
run_cmd(command=["git", "log", "--oneline", "-10"], cwd="repo")

# View log with graph
run_cmd(command=["git", "log", "--oneline", "--graph", "-20"], cwd="repo")

# View diff
run_cmd(command=["git", "diff"], cwd="repo")

# View staged diff
run_cmd(command=["git", "diff", "--staged"], cwd="repo")
```

### Remote Management

```python
# List remotes
run_cmd(command=["git", "remote", "-v"], cwd="repo")

# Add remote
run_cmd(command=["git", "remote", "add", "upstream", "https://github.com/original/repo.git"], cwd="repo")

# Remove remote
run_cmd(command=["git", "remote", "remove", "upstream"], cwd="repo")
```

### Default Branch Detection

```python
# Get the default branch name (requires remote to be fetched)
# Method 1: Via symbolic-ref (fastest, works if origin/HEAD is set)
run_cmd(command=["git", "symbolic-ref", "refs/remotes/origin/HEAD", "--short"], cwd="repo")
# Returns: "origin/main" or "origin/master"

# Method 2: Via remote show (slower, queries remote server)
run_cmd(command=["git", "remote", "show", "origin"], cwd="repo")
# Parse output for "HEAD branch: main"

# Method 3: Via rev-parse (if you need the local default)
run_cmd(command=["git", "rev-parse", "--abbrev-ref", "origin/HEAD"], cwd="repo")
# Returns: "origin/main" or "origin/master"

# Set origin/HEAD if not set (run after clone or fetch)
run_cmd(command=["git", "remote", "set-head", "origin", "--auto"], cwd="repo")

# Common pattern: Get default branch name without "origin/" prefix
# Run symbolic-ref then strip "origin/" prefix from result
result = run_cmd(command=["git", "symbolic-ref", "refs/remotes/origin/HEAD", "--short"], cwd="repo")
# If result["stdout"] is "origin/main", extract "main"
```

### Stash Operations

```python
# Stash changes
run_cmd(command=["git", "stash"], cwd="repo")

# Stash with message
run_cmd(command=["git", "stash", "push", "-m", "work in progress"], cwd="repo")

# List stashes
run_cmd(command=["git", "stash", "list"], cwd="repo")

# Apply stash
run_cmd(command=["git", "stash", "pop"], cwd="repo")
```

### Reset and Revert

```python
# Soft reset (keep changes staged)
run_cmd(command=["git", "reset", "--soft", "HEAD~1"], cwd="repo")

# Hard reset (discard changes)
run_cmd(command=["git", "reset", "--hard", "HEAD~1"], cwd="repo")

# Revert a commit
run_cmd(command=["git", "revert", "abc123"], cwd="repo")
```

## Common Workflows

### Feature Branch Workflow

```python
# 1. Clone repository
run_cmd(command=["git", "clone", "https://github.com/owner/repo.git"])

# 2. Create feature branch
run_cmd(command=["git", "checkout", "-b", "feature/my-feature"], cwd="repo")

# 3. Make changes using write_file...

# 4. Stage and commit
run_cmd(command=["git", "add", "."], cwd="repo")
run_cmd(command=["git", "commit", "-m", "feat: implement feature"], cwd="repo")

# 5. Push to remote
run_cmd(command=["git", "push", "-u", "origin", "feature/my-feature"], cwd="repo")

# 6. Create PR using gh CLI (see github skill)
run_cmd(command=["gh", "pr", "create", "--title", "...", "--body", "..."], cwd="repo")
```

### Sync Fork Workflow

```python
# 1. Add upstream remote
run_cmd(command=["git", "remote", "add", "upstream", "https://github.com/original/repo.git"], cwd="repo")

# 2. Fetch upstream
run_cmd(command=["git", "fetch", "upstream"], cwd="repo")

# 3. Merge upstream into main
run_cmd(command=["git", "checkout", "main"], cwd="repo")
run_cmd(command=["git", "merge", "upstream/main"], cwd="repo")

# 4. Push to fork
run_cmd(command=["git", "push", "origin", "main"], cwd="repo")
```

## Error Handling

### Common Errors

**Git not found:**
```json
{"success": false, "error": "Command not found: git. Please ensure it's installed and in PATH."}
```

**Directory not found:**
```json
{"success": false, "error": "Working directory not found: repo-name"}
```

**Push rejected (non-fast-forward):**
```json
{"success": false, "error": "Updates were rejected because the tip of your current branch is behind", "returncode": 1}
```
Solution: Pull first with `run_cmd(command=["git", "pull", "--rebase"], cwd="repo")`

**Authentication failed:**
```json
{"success": false, "error": "Authentication failed", "returncode": 128}
```
Solution: Use SSH URL or set GITHUB_TOKEN environment variable

## Security Notes

- Working directory is constrained to the configured workspace
- Use SSH keys or environment variables for authentication
- Never hardcode tokens in commands

## Version History

### 2.1.0 (2026-03-05)
- Added default branch detection commands
- Added `git symbolic-ref`, `git remote show`, and `git remote set-head` examples

### 2.0.0 (2026-02-22)
- **Breaking change:** Migrated from `run_git` to `run_cmd` function
- Now uses standard `run_cmd(command=["git", ...])` syntax
- Authentication handled via environment variables or SSH
- GitHub operations now use `gh` CLI (see github skill)

### 1.1.0 (2026-02-16)
- Updated to use `run_git` function instead of direct CLI
- Added automatic authentication handling
- Added comprehensive examples using function calls

### 1.0.0 (2026-02-16)
- Initial release with CLI command reference
