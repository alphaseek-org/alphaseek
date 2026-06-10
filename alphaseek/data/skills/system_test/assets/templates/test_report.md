# Test Report Template

Use this template to summarize test execution results.

```markdown
# Test Report: [Feature Name]

**Test Plan:** [Link to test plan]
**HLD Reference:** [Link to HLD]
**Report Date:** [YYYY-MM-DD]
**Test Cycle:** [1/2 or 2/2]
**Author:** QA

## Executive Summary

**Overall Status:** [Pass/Fail/Blocked]
**Recommendation:** [Ready for Release/Needs Fixes/Blocked]

[1-2 sentence summary of test results]

## Test Execution Summary

| Metric | Count |
|--------|-------|
| Total Test Cases | [N] |
| Passed | [N] |
| Failed | [N] |
| Blocked | [N] |
| Not Run | [N] |
| **Pass Rate** | [X%] |

## Use Case Coverage

| Use Case | Total | Pass | Fail | Status |
|----------|-------|------|------|--------|
| UC1: [name] | [N] | [N] | [N] | ✅/❌ |
| UC2: [name] | [N] | [N] | [N] | ✅/❌ |
| UC3: [name] | [N] | [N] | [N] | ✅/❌ |

## Defect Summary

| Severity | Open | Fixed | Total |
|----------|------|-------|-------|
| Critical | [N] | [N] | [N] |
| High | [N] | [N] | [N] |
| Medium | [N] | [N] | [N] |
| Low | [N] | [N] | [N] |

### Open Defects

| ID | Title | Severity | Status |
|----|-------|----------|--------|
| [DEF-001] | [title] | [sev] | [status] |

### Fixed Defects (This Cycle)

| ID | Title | Severity | Verified |
|----|-------|----------|----------|
| [DEF-002] | [title] | [sev] | ✅/❌ |

## Test Environment

- **Environment:** [dev/staging]
- **Build/Version:** [version info]
- **Browser/Client:** [versions tested]
- **Test Data:** [source/status]

## Risks & Issues

| Risk/Issue | Impact | Status |
|------------|--------|--------|
| [description] | High/Med/Low | [open/mitigated] |

## Recommendations

### Ready for Release
- [Condition 1 met]
- [Condition 2 met]

### Before Release (if applicable)
- [Action needed]
- [Defect to fix]

## Exit Criteria Checklist

- [ ] All high-priority test cases executed
- [ ] No critical severity defects open
- [ ] No high severity defects open (or accepted)
- [ ] All use cases validated
- [ ] Regression tests passed

## Appendix

### Test Case Details

[Link to detailed test case results or include summary table]

### Evidence

[Links to screenshots, logs, or other test artifacts]
```

## When to Generate Report

- After completing a test cycle
- Before release decisions
- When escalating to TPM
- At phase transitions

## Report Tips

- Be objective - facts over opinions
- Highlight blockers clearly
- Include evidence for failures
- Make recommendation explicit
