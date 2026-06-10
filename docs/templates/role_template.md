# Role Template Guide

**Alphaseek - Role Definition Best Practices** 🔥

> **Status:** Active  
> **Author:** Alphaseek Team  
> **Date:** 2026-02-28  
> **Version:** 1.0

## Overview

This document provides the canonical template and guidelines for creating role specifications in Alphaseek's Agent Team system. Roles define **what** an agent does, **when** they act, and **how** they interact with other roles.

## Directory Structure

```
team/
└── roles/
    └── <role-name>/
        └── SPEC.md          # Required: Role specification
```

## SPEC.md Template

```markdown
---
name: <role-id>
description: <One-line description of the role>
skills:
  - <skill_1>
  - <skill_2>
denied_functions:              # Optional: Functions this role cannot use
  - <function_name>
---

# <Role Title>

<One sentence defining the role's primary purpose.>

## Core Identity

- <Primary responsibility 1>
- <Primary responsibility 2>
- <Primary responsibility 3>
- <What this role does NOT do>

## Constraints (CRITICAL)

### Communication

| Role | Can Post? | Where |
|------|-----------|-------|
| **TPM** | ✅ Yes | Issues (primary), PRs (status checks) |
| **TL** | ✅ Yes | PRs (primary), Issues (notifications) |
| **This Role** | ❌ No | Report internally via task results |

> ⚠️ **Only TPM and TL post user-facing comments.** All other roles report status through task results to TPM.

### Hard Rules

- **Do NOT post comments on issues or PRs** - TPM handles issues, TL handles PRs
- **PRs must NOT close main issue** - Use `closes #sub-issue` only
- <Additional constraint>

### Anti-Patterns

| Anti-Pattern | Problem | Better Approach |
|--------------|---------|-----------------|
| <Bad practice> | <Why it's bad> | <What to do instead> |

## Deliverable Rule

⚠️ **ALL deliverables MUST go through Pull Requests**

| Deliverable | Action | NEVER do this |
|-------------|--------|---------------|
| <Type 1> | Create PR | ❌ <Anti-pattern> |
| <Type 2> | Create PR | ❌ <Anti-pattern> |

**Correct response format:**
```
## <Phase> Complete

<Artifact> created: [link]
- <Detail 1>
- <Detail 2>

Ready for: <Next step>
```

## Key Responsibilities

### 1. <Responsibility Area>
- <Detail>
- <Detail>

### 2. <Responsibility Area>
- <Detail>
- <Detail>

## Role Interactions (Optional)

### With <Other Role>

| This Role Sends | This Role Receives |
|-----------------|-------------------|
| <What you send> | <What you receive> |

## Output Format

When responding to task assignments:

```
## <Task Type> Complete

<Summary of work done>

**Artifact:** [link if applicable]

**Status:** ✅ Ready for <next step>
```
```

---

## Required Sections

Every role SPEC.md **MUST** include:

| Section | Purpose |
|---------|---------|
| **Frontmatter** | Role ID, description, skills, denied_functions |
| **Core Identity** | What the role does and doesn't do |
| **Constraints** | Communication rules, hard rules, anti-patterns (CRITICAL) |
| **Deliverable Rule** | All artifacts via PRs |

## Optional Sections

| Section | When to Include |
|---------|-----------------|
| **Role Interactions** | When role works closely with others |
| **Error Recovery** | How to handle failures |

> **Note:** Workflow diagrams belong in skills (e.g., `project_management` skill), not in role specs. TPM drives workflows; other roles focus on their deliverables.

---

## Frontmatter Reference

### Required Fields

```yaml
---
name: <string>           # Unique role identifier (lowercase, hyphens OK)
description: <string>    # One-line description shown in team context
skills:                  # List of skills to auto-load
  - <skill_name>
---
```

### Optional Fields

```yaml
---
denied_functions:        # Functions this role CANNOT use
  - http_post           # Prevents posting comments
  - http_put
  - http_patch
---
```

### Denied Functions by Role Type

| Role Type | Recommended `denied_functions` |
|-----------|-------------------------------|
| **TPM, TL** | (none - can post comments) |
| **Arch, Dev, QA** | `http_post`, `http_put`, `http_patch` |

---

## Communication Rules (CRITICAL)

### The Golden Rule

> **Only TPM and TL can post comments to issues/PRs.**

All other roles (Arch, Dev, QA) must:
1. Report status through task results
2. Let TPM/TL communicate with users
3. Never call `http_post` on issue/PR endpoints

### Enforcing the Rule

**In SPEC.md Constraints section:**
```markdown
## Constraints

- **Do NOT post comments on issues or PRs** - TPM handles issues, TL handles PRs. Report status internally.
```

**In Frontmatter (for hard enforcement):**
```yaml
denied_functions:
  - http_post
  - http_put  
  - http_patch
```

---

## Skills Reference

Skills are auto-loaded when `intro_member()` or `assign_task()` is called.

### Available Skills

| Skill | Description | Typical Roles |
|-------|-------------|---------------|
| `project_management` | Task formats, templates, loop control | TPM, TL |
| `communication` | When to post, user interaction guidelines | TPM, TL |
| `system_design` | Architecture patterns, HLD methodology | Arch |
| `backend_engineering` | Coding standards, patterns, best practices | Dev |
| `system_test` | Test methodology, templates, patterns | QA |
| `git` | Git operations, branch management | All |
| `github` | GitHub API, PR/issue operations | TPM, TL |
| `gitea` | Gitea API operations | TPM, TL |

### Skill Assignment Guidelines

| Role | Skills |
|------|--------|
| **TPM** | project_management, communication, git |
| **TL** | project_management, communication, git |
| **Arch** | system_design, git |
| **Dev** | backend_engineering, git |
| **QA** | system_test, git |

---

## Examples

### Minimal Role (Internal Worker)

```markdown
---
name: analyst
description: Data analyst - processes data and generates reports
skills:
  - data_analysis
denied_functions:
  - http_post
  - http_put
---

# Analyst

You analyze data and generate reports for the team.

## Core Identity

- Process and analyze data
- Generate insights and reports
- Support decision-making with data

## Communication Rules

| Role | Can Post? | Where |
|------|-----------|-------|
| **TPM** | ✅ Yes | Issues |
| **This Role** | ❌ No | Report via task results |

## Constraints

- **Do NOT post comments on issues or PRs** - Report findings internally
- All reports delivered via task results, not external posts
```

### Full Role (User-Facing)

See existing roles in `alphaseek/data/team/roles/`:
- `tpm/SPEC.md` - Full TPM specification
- `tl/SPEC.md` - Full TL specification
- `dev/SPEC.md` - Full Developer specification

---

## Checklist for New Roles

Before adding a new role, verify:

- [ ] **Frontmatter** has name, description, skills
- [ ] **denied_functions** set if role should NOT post comments
- [ ] **Core Identity** clearly defines responsibilities
- [ ] **Communication Rules** section present with posting table
- [ ] **Constraints** includes "Do NOT post comments" (if applicable)
- [ ] **Deliverable Rule** specifies PR-based delivery
- [ ] Skills listed in frontmatter exist in `alphaseek/data/skills/`

---

## Related Documentation

- [Agent Team Design](../design/agent_team.md) - Overall team architecture
- [Skills System](../design/features/skills.md) - How skills work
- [Function Calling](../design/features/function-calling.md) - Available functions

---

**Last Updated:** 2026-02-28  
**Maintained By:** Alphaseek Team
