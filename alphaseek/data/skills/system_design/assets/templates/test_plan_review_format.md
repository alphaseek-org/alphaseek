# Test Plan Review Format (Architect Perspective)

Use this format when reviewing QA's test plan from a system design perspective.
Focus on design alignment and coverage completeness against HLD.

```markdown
## Test Plan Design Review

**Test Plan:** [Link to test plan]
**HLD Reference:** [Link to HLD]
**Reviewer:** Arch
**Date:** [YYYY-MM-DD]

### Coverage Assessment

| Use Case | HLD Section | Test Coverage | Gap Analysis |
|----------|-------------|---------------|--------------|
| UC1: [name] | Section X.X | [Covered/Partial/Missing] | [what's missing] |
| UC2: [name] | Section X.X | [Covered/Partial/Missing] | [what's missing] |
| UC3: [name] | Section X.X | [Covered/Partial/Missing] | [what's missing] |

### Design Alignment Check

- [ ] Test scenarios match HLD acceptance criteria
- [ ] Edge cases from design are included
- [ ] Error handling scenarios align with HLD
- [ ] Integration points per architecture are tested
- [ ] Non-functional requirements addressed

### Architecture Concerns

| Concern | Impact | Recommendation |
|---------|--------|----------------|
| [concern] | High/Med/Low | [what to add/change] |

### Missing Scenarios

Based on HLD, the following scenarios should be added:

1. [Scenario from HLD Section X.X]
2. [Scenario from HLD Section Y.Y]

### Approval

**Status:** [Approved/Needs Revision/Blocked]

**Conditions (if any):**
- [Condition before approval]

**Comments:**
[Additional notes for QA]
```

## Review Focus Areas

As Architect, verify:

1. **Completeness** - All HLD use cases have corresponding tests
2. **Correctness** - Test expectations match design specifications
3. **Coverage** - Edge cases and error paths from design are tested
4. **Integration** - Component boundaries per architecture are validated
5. **Non-functional** - Performance/security requirements are addressed

## Common Gaps to Look For

- Missing negative test cases for error handling
- Incomplete boundary condition coverage
- Integration tests not covering all component interfaces
- Non-functional requirements not validated
