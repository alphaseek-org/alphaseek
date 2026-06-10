# Test Plan Self-Review Checklist (QA Perspective)

Use this checklist before submitting test plan to Arch for review.
Ensures test plan is complete and ready for design alignment review.

## Pre-Submission Checklist

### Coverage Self-Assessment

| Use Case | HLD Reference | Test Scenarios | Self-Check |
|----------|---------------|----------------|------------|
| UC1: [name] | Section X.X | [count] | ✅/❌ |
| UC2: [name] | Section X.X | [count] | ✅/❌ |
| UC3: [name] | Section X.X | [count] | ✅/❌ |

### Completeness Check

Before submitting to Arch, verify:

- [ ] Every use case from HLD has at least one test scenario
- [ ] Happy path covered for each use case
- [ ] At least one edge case per use case
- [ ] Error handling scenarios included
- [ ] Integration points identified and tested
- [ ] Test data requirements documented
- [ ] Environment dependencies listed

### Quality Check

- [ ] Test steps are clear and reproducible
- [ ] Expected results are specific and verifiable
- [ ] Preconditions are documented
- [ ] No duplicate test scenarios
- [ ] Priority assigned to each test case

### Documentation Check

- [ ] Test plan links to correct HLD
- [ ] Schedule is realistic
- [ ] Risks and dependencies identified
- [ ] Exit criteria defined

## Common Review Feedback to Avoid

Arch commonly requests:
- More edge case coverage (boundary conditions)
- Negative test scenarios for error paths
- Integration tests for component interfaces
- Non-functional requirement validation

Address these proactively before submission.

## Ready for Review?

If all boxes checked → Submit test plan PR and request Arch review
If gaps found → Address them first, then re-run checklist
