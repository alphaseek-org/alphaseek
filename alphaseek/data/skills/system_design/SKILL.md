---
name: system_design
version: 1.0.0
description: System design methodology for creating High-Level Design (HLD), reviewing Low-Level Design (LLD), and making technical decisions. Pure design knowledge without role-specific context.
author: Alphaseek Team
license: MIT
tags: [architecture, design, hld, lld, documentation]
dependencies: []
compatibility:
  alphaseek: ">=0.1.0"
---

# System Design Skill

**Type:** Procedural Knowledge Skill  
**Purpose:** Methodology for system design and technical decision-making

## Requirements Analysis

### Extracting from User Requests

From feature requests or issues, extract:

- **Motivation:** Why is this needed? What problem does it solve?
- **Background:** What's the current state? What context is relevant?
- **Use Cases:** What scenarios should work? Who are the users?
- **Constraints:** What limitations exist? (time, tech, resources)
- **Risks:** What could go wrong? What are the unknowns?

### Analysis Output Format

```markdown
## Requirements Analysis: [Feature Name]

### Motivation
[Why this is needed]

### Background
[Current state and context]

### Use Cases
- UC1: [Primary use case]
- UC2: [Secondary use case]
- UC3: [Edge case]

### Constraints
- [Constraint 1]
- [Constraint 2]

### Risks
| Risk | Impact | Mitigation |
|------|--------|------------|
| [risk] | High/Med/Low | [approach] |
```

## High-Level Design (HLD)

### When to Create HLD

- New features with multiple components
- Significant changes to existing architecture
- Features requiring cross-team alignment
- Complex integrations

### HLD Template (MANDATORY)

> ⚠️ **ALWAYS use the HLD template when creating design documents.**
> 
> **Do NOT create design documents from scratch or use ad-hoc formats.** The template ensures consistency, completeness, and includes Mermaid diagram guidelines.

**Template location:** `assets/templates/hld_template.md`

**Aliases:** This template may also be referred to as "design doc", "design document", or "design document template" - they all refer to the same HLD template.

### HLD Content

1. **Overview** - What the feature does
2. **Motivation** - Why it's needed (from user perspective)
3. **Background** - Current state, relevant context
4. **Use Cases** - Scenarios with actors and outcomes
5. **Proposed Solution** - Architecture, data flow, interfaces
6. **Alternatives Considered** - Options evaluated and why rejected
7. **Risks & Mitigations** - What could go wrong and how to address
8. **Success Metrics** - How to measure success
9. **Out of Scope** - What this design doesn't cover

### HLD Quality Checklist

- [ ] Motivation clearly stated
- [ ] All use cases enumerated
- [ ] Architecture diagram or description included
- [ ] Data flow documented
- [ ] API/interface contracts specified
- [ ] Alternatives evaluated with rationale
- [ ] Risks identified with mitigations
- [ ] Success metrics defined
- [ ] Scope boundaries clear

## Low-Level Design (LLD) Review

### Review Checklist

When reviewing implementation designs:

- [ ] Aligns with HLD architecture
- [ ] Follows existing code patterns
- [ ] Handles edge cases from HLD
- [ ] Meets non-functional requirements
- [ ] API contracts match HLD specification
- [ ] Error handling is appropriate
- [ ] Security considerations addressed

### Review Comment Format

Load from `assets/templates/review_comment_format.md`

### Comment Types

| Type | Usage | Action Required |
|------|-------|-----------------|
| ALIGN | Positive - matches design | None |
| CONCERN | Issue but non-blocking | Should address |
| BLOCK | Must fix before approval | Required |

## Code Review (Design Perspective)

### Alignment Verification

- Implementation matches HLD decisions
- No undocumented scope changes
- Architectural patterns followed
- Error handling matches design
- Interface contracts honored

### Review Focus

Focus on **design alignment**, not code style:

- Does this implement what the HLD specified?
- Are there deviations that need documentation?
- Are architectural patterns consistent?
- Is the design being compromised?

## Test Plan Review

### Coverage Verification

When reviewing test plans against design:

- [ ] All use cases have test scenarios
- [ ] Edge cases from design are covered
- [ ] Failure modes are tested
- [ ] Integration points are validated
- [ ] Non-functional requirements addressed

### Test Plan Review Template

Load from `assets/templates/test_plan_review_format.md`

## Technical Decision Making

### Decision Process

1. **Gather Context** - Understand all perspectives
2. **Assess Impact** - Short-term vs long-term implications
3. **Apply Criteria** - Use consistent evaluation framework
4. **Document Decision** - Record rationale for future reference

### Decision Criteria (Priority Order)

1. **Correctness** over speed
2. **Maintainability** over cleverness
3. **User impact** over engineering preference
4. **Design alignment** over local optimization

### Decision Documentation Template

Load from `assets/templates/technical_decision_format.md`

## Scope Management

### Evaluating Scope Changes

When changes are proposed:

1. **Assess Fit** - Does it align with original motivation?
2. **Estimate Impact** - Additional effort required
3. **Recommend:**
   - **Accept** - Minor and aligned with design
   - **Defer** - Significant, create follow-up issue
   - **Reject** - Out of scope, doesn't fit motivation

### Scope Change Format

```markdown
## Scope Change Request

**Request:** [What's being asked]
**Motivation Alignment:** [How it fits original motivation]
**Impact:** [Effort, risk, timeline]
**Recommendation:** [Accept/Defer/Reject]
**Rationale:** [Why]
```

## Tech Debt Assessment

### Evaluating Shortcuts

When shortcuts are proposed:

- **Evaluate cost** - Long-term maintenance burden
- **Document** - Record the debt if accepted
- **Plan resolution** - When/how to address
- **Track** - Don't let it accumulate silently

### Tech Debt Record Format

```markdown
## Tech Debt: [Title]

**Type:** [Shortcut/Workaround/Legacy]
**Location:** [File/component]
**Description:** [What and why]
**Impact:** [Maintenance burden]
**Resolution Plan:** [How to fix]
**Priority:** [When to address]
```

## Available Templates

| Template | Path | Purpose |
|----------|------|---------|
| HLD Template | `assets/templates/hld_template.md` | High-Level Design structure |
| Review Comment Format | `assets/templates/review_comment_format.md` | LLD/code review comments |
| Test Plan Review | `assets/templates/test_plan_review_format.md` | Test coverage review |
| Technical Decision | `assets/templates/technical_decision_format.md` | Decision documentation |

## Anti-Patterns

| Anti-Pattern | Problem | Better Approach |
|--------------|---------|-----------------|
| Over-engineering | Complexity for hypothetical needs | Design for current requirements |
| Analysis paralysis | Never committing to decision | Time-box analysis, decide |
| Unclear HLD | Blocks implementation | Specific, unambiguous specs |
| Missing context | Team lacks understanding | Always include motivation/background |
| Scope creep | Unbounded growth | Strict scope discipline |
| Undocumented decisions | Lost rationale | Always document why |

## PR Creation Rules

See `project_management` skill for PR creation rules including:
- Issue linking requirements
- Duplicate PR prevention
- Single PR model guidelines
