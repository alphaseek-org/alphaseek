# Test Plan Template

Use this template when creating a test plan for a feature.

```markdown
# Test Plan: [Feature Name]

**Issue:** [Link to top-level issue, e.g., owner/repo#123]
**HLD Reference:** [Link to HLD or PR#]
**Author:** QA
**Date:** [YYYY-MM-DD]
**Status:** [Draft/Under Review/Approved]

## 1. Scope

### In Scope
- [Feature/functionality to be tested]
- [Components included]

### Out of Scope
- [What will NOT be tested]
- [Deferred items]

## 2. Test Strategy

### Test Types
- [ ] Functional Testing
- [ ] Integration Testing
- [ ] Regression Testing
- [ ] Performance Testing (if applicable)
- [ ] Security Testing (if applicable)

### Test Environment
- **Environment:** [dev/staging/prod-like]
- **Browser/Client:** [versions]
- **Dependencies:** [external services, mocks]

## 3. Use Case Coverage

| Use Case | Test Scenarios | Priority |
|----------|----------------|----------|
| UC1: [name] | [count] scenarios | High |
| UC2: [name] | [count] scenarios | Medium |
| UC3: [name] | [count] scenarios | Low |

## 4. Test Scenarios

### UC1: [Use Case Name]

| ID | Scenario | Type | Priority |
|----|----------|------|----------|
| TC-001 | [Happy path description] | Functional | High |
| TC-002 | [Edge case description] | Edge Case | Medium |
| TC-003 | [Error case description] | Negative | Medium |

### UC2: [Use Case Name]

| ID | Scenario | Type | Priority |
|----|----------|------|----------|
| TC-004 | [Scenario description] | Functional | High |

## 5. Test Data Requirements

| Data Type | Description | Source |
|-----------|-------------|--------|
| [type] | [what's needed] | [where to get it] |

## 6. Dependencies & Risks

### Dependencies
- [External service availability]
- [Test data preparation]
- [Environment setup]

### Risks
| Risk | Impact | Mitigation |
|------|--------|------------|
| [risk] | High/Med/Low | [how to address] |

## 7. Schedule

| Phase | Start | End | Status |
|-------|-------|-----|--------|
| Test Plan Review | [date] | [date] | [status] |
| Test Case Creation | [date] | [date] | [status] |
| Test Execution | [date] | [date] | [status] |
| Defect Resolution | [date] | [date] | [status] |

## 8. Exit Criteria

- [ ] All high-priority test cases executed
- [ ] No critical or high severity defects open
- [ ] All use cases from HLD validated
- [ ] Test report submitted
```

## Guidelines

- Keep test plan aligned with HLD scope
- Get Arch approval before execution
- Update status as testing progresses
- Link to individual test cases
