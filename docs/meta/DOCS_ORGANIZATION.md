# Documentation Organization

**Alphaseek Documentation Structure**

---

## Overview

Alphaseek's documentation is organized into three main categories:
1. **User-facing documentation** (root directory)
2. **Technical/design documentation** (`docs/design/`)
3. **Bug fix documentation** (`docs/bugs/`)

---

## Root Directory Documentation

User-facing and general project documentation stays in the root:

| File | Purpose | Audience |
|------|---------|----------|
| **`README.md`** | Main project documentation, getting started guide | Users, Contributors |
| **`QUICKSTART.md`** | 5-minute setup guide | New Users |
| **`CHANGELOG.md`** | Version history and notable changes | Users, Contributors |
| **`AGENTS.md`** | AI agent guidance (follows [agents.md](https://agents.md/) standard) | AI Coding Agents |
| **`LICENSE`** | Software license | Legal |

### Why Root?

- Immediately visible on GitHub
- Standard locations (README, LICENSE, CHANGELOG)
- `AGENTS.md` follows ecosystem standard for AI agents

---

## Technical Documentation (`docs/design/`)

Design decisions, architecture, and technical implementation details:

| File | Purpose |
|------|---------|
| **`agent.md`** | Original design specification (~1000 lines) |
| **`PROJECT_STRUCTURE.md`** | Project organization and file structure |
| **`IMPLEMENTATION_SUMMARY.md`** | Technical implementation overview |
| **`PROVIDER_IMPLEMENTATION.md`** | Multi-provider system design |
| **`CHANGES_SUMMARY.md`** | Summary of changes and implementation |
| **`DEEPSEEK_ADDED.md`** | DeepSeek provider implementation notes |
| **`UNIFIED_COMMAND.md`** | Unified CLI interface documentation |

### When to Add Here

- Architectural decisions
- Implementation details
- System design documentation
- Feature implementation summaries
- Provider/backend additions

---

## Templates (`docs/templates/`)

Reusable templates for documentation:

| File | Purpose |
|------|---------|
| **`design.md`** | Template for design documents |

### When to Use

Use templates when creating new documentation to ensure consistency.

---

## Bug Fix Documentation (`docs/bugs/`)

Detailed bug fix reports, root cause analysis, and verification:

| File | Purpose |
|------|---------|
| **`README.md`** | Bug fix documentation guidelines and index |
| **`BUGFIX_CONFIG_SAVE.md`** | Setup option 2 fix (example) |
| **`BUGFIX_*.md`** | Individual bug fix documentation |

### When to Add Here

When fixing a bug:
1. Create `docs/bugs/BUGFIX_<SHORT_NAME>.md`
2. Document:
   - Problem description
   - Root cause analysis
   - Solution implemented
   - Files changed
   - Verification/testing
3. Add high-level entry to `CHANGELOG.md`
4. Reference the detailed doc in changelog

### Bug Fix Template

```markdown
# Bug Fix: <Title>

## Issue
Description of the bug and its impact.

## Root Cause
Technical explanation of what caused the bug.

## Fix
Detailed solution implemented.

## Verification
How the fix was tested.

## Files Changed
- `path/to/file.py` - Description

## Date
YYYY-MM-DD
```

---

## Test Documentation (`tests/`)

Test-related documentation:

| File | Purpose |
|------|---------|
| **`tests/README.md`** | Testing guide, how to run tests |
| **`test_*.py`** | Test files with docstrings |

---

## Documentation Workflow

### For New Features

```bash
# 1. Implement feature
# 2. Update user-facing docs
vim README.md          # Add usage examples
vim QUICKSTART.md      # If affects setup

# 3. Add technical documentation
vim docs/design/FEATURE_NAME.md  # Design & implementation

# 4. Update changelog
vim CHANGELOG.md       # Under [Unreleased] > ### Added
```

### For Bug Fixes

```bash
# 1. Fix the bug
# 2. Add/update tests

# 3. Document the fix
vim docs/bugs/BUGFIX_<NAME>.md  # Detailed analysis

# 4. Update changelog
vim CHANGELOG.md       # Under [Unreleased] > ### Fixed
                      # Reference docs/bugs/ document
```

### For Documentation Updates

```bash
# User-facing: Update in place
vim README.md
vim QUICKSTART.md

# Technical: Add to docs/design/
vim docs/design/NEW_DOC.md

# Bug-related: Add to docs/bugs/
vim docs/bugs/BUGFIX_NEW.md
```

---

## Best Practices

### Keep Root Clean

✅ **Do**: Keep only essential user-facing files in root
❌ **Don't**: Add implementation summaries, bug reports, or technical docs to root

### Organize by Audience

- **Users** → Root (README, QUICKSTART)
- **Contributors** → `docs/design/`
- **Bug Analysis** → `docs/bugs/`
- **AI Agents** → AGENTS.md (root, per standard)

### Use Descriptive Names

✅ **Good**:
- `docs/bugs/BUGFIX_CONFIG_SAVE.md`
- `docs/design/PROVIDER_IMPLEMENTATION.md`

❌ **Bad**:
- `bug1.md`
- `notes.md`
- `TODO.md`

### Link Between Docs

```markdown
# In CHANGELOG.md
- Fixed config save bug. See `docs/bugs/BUGFIX_CONFIG_SAVE.md` for details.

# In README.md
For technical details, see `docs/design/IMPLEMENTATION_SUMMARY.md`.

# In AGENTS.md
When fixing bugs, document in `docs/bugs/`. See template in `docs/bugs/README.md`.
```

---

## Documentation Index

### By Audience

**New Users**:
1. README.md
2. QUICKSTART.md
3. examples/

**Existing Users**:
1. CHANGELOG.md
2. README.md (reference)

**Contributors**:
1. AGENTS.md
2. docs/design/
3. tests/README.md

**AI Agents**:
1. AGENTS.md (primary)
2. docs/ (reference)

### By Type

**Getting Started**:
- README.md
- QUICKSTART.md

**Development**:
- AGENTS.md
- docs/design/
- tests/README.md

**Troubleshooting**:
- README.md (Troubleshooting section)
- docs/bugs/
- CHANGELOG.md

**Reference**:
- docs/design/ (architecture)
- AGENTS.md (standards)

---

## Maintenance

### Regular Tasks

- [ ] Keep README.md up-to-date with new features
- [ ] Update CHANGELOG.md for each release
- [ ] Add bug fix docs for all significant bugs
- [ ] Review and update technical docs quarterly
- [ ] Check all links are valid

### When to Refactor

Consider reorganizing when:
- Root has > 10 documentation files
- Unclear where new docs should go
- Documentation is hard to find
- Multiple docs cover same topic

---

## Examples

### Example 1: New Provider Added

```bash
# 1. Code implementation
vim alphaseek/providers/anthropic.py

# 2. Update user docs
vim README.md  # Add to provider list
vim QUICKSTART.md  # Add setup example

# 3. Technical documentation
vim docs/design/ANTHROPIC_ADDED.md  # Implementation details

# 4. Update changelog
vim CHANGELOG.md  # Add under ### Added
```

### Example 2: Bug Fixed

```bash
# 1. Fix bug and add test
vim alphaseek/session.py
vim tests/test_session.py

# 2. Document bug fix
vim docs/bugs/BUGFIX_SESSION_LEAK.md

# 3. Update changelog with link
vim CHANGELOG.md
# Add: "Fixed session memory leak. See docs/bugs/BUGFIX_SESSION_LEAK.md"
```

---

## Summary

| Location | Content | Example |
|----------|---------|---------|
| **Root** | User docs, standards | README.md, AGENTS.md |
| **docs/design/** | Technical docs | IMPLEMENTATION_SUMMARY.md |
| **docs/bugs/** | Bug fix reports | BUGFIX_CONFIG_SAVE.md |
| **docs/templates/** | Documentation templates | design.md |
| **tests/** | Test guides | tests/README.md |
| **examples/** | Code examples | basic_usage.py |

---

**Last Updated**: 2026-02-01  
**Maintained By**: Contributors  
**Questions?**: See AGENTS.md or open an issue
