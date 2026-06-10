# Makefile Skill

Build automation via `run_cmd` function for Makefile-based projects.

## Overview

This skill uses the `run_cmd` function to execute make commands.

## Prerequisites

- Make installed and available in PATH (part of build-essential on Ubuntu/Debian)

## Quick Start

```python
# Build project
run_cmd(command=["make", "build"], cwd="project")

# Run tests
run_cmd(command=["make", "test"], cwd="project")

# Build with variables
run_cmd(command=["make", "build", "VERSION=1.0.0"])

# Parallel build
run_cmd(command=["make", "-j4", "build"])
```

## Common Commands

| Operation | Command |
|-----------|---------|
| Default | `run_cmd(command=["make"])` |
| Build | `run_cmd(command=["make", "build"])` |
| Test | `run_cmd(command=["make", "test"])` |
| Clean | `run_cmd(command=["make", "clean"])` |
| Dry run | `run_cmd(command=["make", "-n", "target"])` |

## Version

1.0.0 (2026-02-22)
