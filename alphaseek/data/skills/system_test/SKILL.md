---
name: system_test
version: 1.0.0
description: End-to-end testing methodology. Covers test planning, test case design, test execution, defect management, and test reporting. Pure testing knowledge without role-specific context.
author: Alphaseek Team
license: MIT
tags: [testing, e2e, validation, quality]
dependencies: []
compatibility:
  alphaseek: ">=0.1.0"
---

# System Test Skill

**Type:** Procedural Knowledge Skill  
**Purpose:** Testing methodology for end-to-end system validation

## Test Planning

### When to Create Test Plan

- New feature requiring validation
- Significant changes to existing functionality
- After design documents are approved

### Planning Process

1. **Review requirements** - Understand use cases, acceptance criteria, integration points
2. **Map scenarios** - Each use case → test scenarios (happy path, edge cases, errors)
3. **Define test data** - What data is needed, how to prepare it
4. **Estimate effort** - Time per scenario, dependencies
5. **Document plan** - Use test plan template
6. **Self-review** - Use checklist before submission

### Test Plan Template

Load from `assets/templates/test_plan.md`

### Self-Review Checklist

Load from `assets/templates/test_plan_review_format.md`

## Test Case Design

### Principles

| Principle | Description |
|-----------|-------------|
| Atomic | One scenario per test case |
| Clear | Unambiguous steps and expected results |
| Reproducible | Same result every execution |
| Independent | No dependency on other tests |
| Traceable | Links to requirement/use case |

### Coverage Categories

| Category | Description | Priority |
|----------|-------------|----------|
| Happy Path | Normal flow, valid inputs | High |
| Edge Cases | Boundaries, empty, max values | High |
| Error Handling | Invalid input, failure scenarios | High |
| Integration | Component interactions, API contracts | Medium |
| Regression | Existing functionality unchanged | Medium |
| Non-functional | Performance, security (if specified) | Per requirements |

### Test Case Template

Load from `assets/templates/test_case.md`

## Test Execution

### Execution Workflow

1. **Prepare environment** - Verify setup, document configuration
2. **Prepare test data** - Load or create required data
3. **Execute systematically** - Follow priority order (High → Low)
4. **Record immediately** - Document results as tests complete
5. **Capture evidence** - Screenshot/log failures
6. **Report defects** - File immediately when found

### Execution Best Practices

**Do:**
- Start with clean environment
- Document environment details (versions, config)
- Follow test steps exactly as written
- Capture screenshots/logs for failures
- Record actual results immediately

**Don't:**
- Reuse state from previous tests
- Skip failing tests
- Batch defect reporting
- Improvise or skip steps
- Assume without verifying

## Defect Management

### Severity Classification

| Severity | Definition | Examples |
|----------|------------|----------|
| Critical | System unusable, data loss, security breach | Crash, data corruption, auth bypass |
| High | Major feature broken, no workaround | Core workflow fails, data not saved |
| Medium | Feature partially broken, workaround exists | Minor function fails, UI issue with workaround |
| Low | Cosmetic, minor inconvenience | Typo, alignment, minor UI polish |

### Defect Report Format

```markdown
## Defect: [Descriptive Title]

**Severity:** [Critical/High/Medium/Low]
**Test Case:** [TC-XXX]
**Build/Version:** [version]

**Environment:**
- OS: [details]
- Browser/Client: [details]
- Configuration: [relevant settings]

**Steps to Reproduce:**
1. [Specific step]
2. [Specific step]
3. [Specific step]

**Expected Result:**
[What should happen]

**Actual Result:**
[What actually happened]

**Evidence:**
[Screenshot, error log, stack trace]

**Notes:**
[Frequency, workaround if any]
```

### Defect Verification

When a fix is provided:

1. Get latest build/code
2. Re-execute the original test case
3. Verify the specific issue is resolved
4. Run related regression tests
5. Update defect status (Verified or Reopen)

## Test Reporting

### Test Report Purpose

- Summarize test execution results
- Communicate quality status
- Support release decisions
- Document known issues

### Report Content

1. **Scope** - What was tested
2. **Results** - Pass/fail metrics
3. **Defects** - Open issues by severity
4. **Risks** - Known issues, concerns
5. **Recommendation** - Release readiness assessment

### Release Recommendation Criteria

| Status | Criteria |
|--------|----------|
| ✅ Ready | High-priority tests pass, no critical/high defects open |
| ⚠️ Conditional | Minor issues exist, documented and accepted |
| ❌ Not Ready | Critical/high defects open, major functionality broken |

### Test Report Template

Load from `assets/templates/test_report.md`

## Test Cycle Management

### Cycle Limits

- Recommend max 5 test-fix cycles per phase
- Track cycle count explicitly: "Cycle 1/5", "Cycle 2/5", etc.
- Escalate if cycles exhausted with open critical/high defects

### Regression Testing

When to run regression:

- After defect fixes
- Before release sign-off
- After code merges
- After environment changes

## Available Templates

| Template | Path | Purpose |
|----------|------|---------|
| Test Plan | `assets/templates/test_plan.md` | Test strategy and scope |
| Test Case | `assets/templates/test_case.md` | Individual test format |
| Test Report | `assets/templates/test_report.md` | Execution summary |
| Self-Review | `assets/templates/test_plan_review_format.md` | Pre-submission checklist |

## Anti-Patterns

| Anti-Pattern | Problem | Better Approach |
|--------------|---------|-----------------|
| Rubber stamping | Misses defects | Test thoroughly per plan |
| Scope creep | Delays, untested areas | Stick to documented scope |
| Silent pass | No evidence | Document all results |
| Skipping regression | Introduces bugs | Always retest after fixes |
| Vague defects | Can't reproduce | Clear steps + evidence |
| Hoarding defects | Delays fixes | Report immediately |
| Dirty environment | Inconsistent results | Clean state per test |

## PR Creation Rules

See `project_management` skill for PR creation rules including:
- Issue linking requirements
- Duplicate PR prevention
- Single PR model guidelines
