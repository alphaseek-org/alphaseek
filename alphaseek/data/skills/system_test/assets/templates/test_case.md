# Test Case Template

Use this template for individual test cases.

```markdown
# Test Case: TC-[XXX]

**Title:** [Brief descriptive title]
**Test Plan:** [Link to test plan]
**Use Case:** [UC reference from HLD]
**Priority:** [High/Medium/Low]
**Type:** [Functional/Edge Case/Negative/Integration/Performance]

## Preconditions

- [System state required before test]
- [User permissions needed]
- [Test data required]

## Test Steps

| Step | Action | Expected Result |
|------|--------|-----------------|
| 1 | [What to do] | [What should happen] |
| 2 | [What to do] | [What should happen] |
| 3 | [What to do] | [What should happen] |

## Test Data

| Input | Value | Notes |
|-------|-------|-------|
| [field] | [value] | [any notes] |

## Expected Result

[Clear description of the expected outcome when all steps complete successfully]

## Actual Result

**Status:** [Pass/Fail/Blocked/Not Run]
**Date Executed:** [YYYY-MM-DD]
**Executed By:** QA

[Description of actual result if different from expected]

## Evidence

[Screenshots, logs, or other evidence - especially for failures]

## Notes

[Any additional observations or context]
```

## Test Case Types

### Functional (Happy Path)
Tests normal user workflows with valid inputs.

### Edge Case
Tests boundary conditions:
- Empty inputs
- Maximum values
- Minimum values
- Special characters

### Negative
Tests error handling:
- Invalid inputs
- Unauthorized access
- Missing required fields
- Timeout scenarios

### Integration
Tests component interactions:
- API calls between services
- Database operations
- External service integrations

## Best Practices

- One scenario per test case
- Steps should be specific and reproducible
- Expected results must be verifiable
- Include cleanup steps if needed
- Link to defect reports on failure
