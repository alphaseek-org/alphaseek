---
name: makefile
version: 1.0.0
description: Build automation via make CLI. Use for building projects, running tests, generating code, and other Makefile targets. Common in Kubernetes and C/C++ projects.
author: Alphaseek Team
license: MIT
tags: [make, makefile, build, automation, compile, test, generate]
dependencies: []
required_functions: ["run_cmd"]
compatibility:
  alphaseek: ">=0.1.0"
---

# Makefile Skill

**Type:** Function Skill  
**Purpose:** Execute build operations via `run_cmd` function for Makefile-based projects

## Overview

This skill uses the `run_cmd` function to execute make commands for build automation.

**Key Use Cases:**
- Building projects: `run_cmd(command=["make", "build"])`
- Running tests: `run_cmd(command=["make", "test"])`
- Generating code: `run_cmd(command=["make", "generate"])`
- Installing dependencies: `run_cmd(command=["make", "install"])`
- Cleaning build artifacts: `run_cmd(command=["make", "clean"])`

## Make Commands via `run_cmd`

### Basic Usage

```python
# Run default target
run_cmd(command=["make"])

# Run specific target
run_cmd(command=["make", "build"])

# Run in specific directory
run_cmd(command=["make", "test"], cwd="my-project")
```

### With Variables

```python
# Pass make variables
run_cmd(command=["make", "build", "VERSION=1.0.0", "DEBUG=1"])

# Multiple variables
run_cmd(command=["make", "release", "VERSION=2.0.0", "ARCH=amd64"])
```

### Parallel Builds

```python
# Use -j for parallel jobs
run_cmd(command=["make", "-j4", "build"])

# Auto-detect CPU cores
run_cmd(command=["make", "-j", "build"])
```

### Dry Run

```python
# Preview commands without executing
run_cmd(command=["make", "-n", "build"])
```

## Common Targets

| Target | Description |
|--------|-------------|
| `make` | Run default target |
| `make build` | Build the project |
| `make test` | Run tests |
| `make clean` | Remove build artifacts |
| `make install` | Install binaries |
| `make generate` | Generate code (kubebuilder) |
| `make manifests` | Generate Kubernetes manifests |
| `make docker-build` | Build Docker image |

## Kubernetes/Kubebuilder Projects

```python
# Generate code and manifests
run_cmd(command=["make", "generate"], cwd="k8s-operator")
run_cmd(command=["make", "manifests"], cwd="k8s-operator")

# Run controller tests
run_cmd(command=["make", "test"], cwd="k8s-operator")

# Build and push Docker image
run_cmd(command=["make", "docker-build", "docker-push", "IMG=myregistry/controller:v1"], cwd="k8s-operator")
```

## Error Handling

**Make not found:**
```json
{"success": false, "error": "Command not found: make. Please ensure it's installed and in PATH."}
```

**Target not found:**
```json
{"success": false, "error": "make: *** No rule to make target 'nonexistent'.", "returncode": 2}
```

**Build failure:**
```json
{"success": false, "error": "make: *** [build] Error 1", "returncode": 2}
```

## Version History

### 1.0.0 (2026-02-22)
- Initial release using `run_cmd` function
- Common targets and examples
- Kubernetes/kubebuilder workflow examples
