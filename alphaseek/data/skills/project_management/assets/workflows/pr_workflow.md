# PR Workflow

Standard workflow for handling pull requests with **internal team review** before maintainer approval.

## Single PR Model

Each issue gets **one PR** containing:
- HLD (design document)
- Implementation code + unit tests
- E2E/integration tests

Team reviews internally first. Maintainer reviews once at the end.

## Workflow Diagram

```
PR CREATED (by TPM or team member)
    │
    ▼
INTERNAL WORK PHASE
    │
    ├─ Arch adds HLD
    ├─ Dev adds implementation + unit tests
    └─ QA adds e2e tests
    │
    ▼
INTERNAL REVIEW LOOP ◄─────────────┐
    │                               │
    ├─ Arch reviews design          │
    ├─ Dev reviews code             │
    ├─ QA reviews tests             │
    │                               │
    ├─ Changes requested? ──────────┤
    │       │                       │
    │       ▼                       │
    │   Address feedback            │
    │   (max 5 rounds)              │
    │       │                       │
    │       ▼                       │
    │   Request re-review from      │
    │   original reviewer(s)        │
    │       │                       │
    │       ▼                       │
    │   Re-review ──────────────────┘
    │
    ▼
⛔ GATE: All internal reviewers approved?
    │
    ▼
NOTIFY MAINTAINER
    │ "PR ready for your review"
    ▼
MAINTAINER REVIEW LOOP ◄───────────┐
    │                               │
    ├─ Changes requested? ──────────┤
    │       │                       │
    │       ▼                       │
    │   Team addresses feedback     │
    │   (max 5 rounds)              │
    │       │                       │
    │       ▼                       │
    │   Request re-review from      │
    │   maintainer                  │
    │       │                       │
    │       ▼                       │
    │   Re-review ──────────────────┘
    │
    ▼
⛔ GATE: Maintainer approved?
    │
    ▼
MERGE PR
    │
    ▼
UPDATE LINKED ISSUE
    │
    ▼
DONE
```

## Review Loop Control

### Internal Review

| Round | Action |
|-------|--------|
| 1-4 | Normal review cycle |
| 5 | Final review attempt |
| 6+ | Escalate to decision maker |

**Max 5 internal review rounds before escalation.**

### Maintainer Review

| Round | Action |
|-------|--------|
| 1-4 | Address feedback |
| 5 | Final attempt |
| 6+ | Escalate / discuss with maintainer |

**Max 5 maintainer feedback rounds.**

## Re-Review Process (CRITICAL)

After addressing review comments, **always request re-review** from the original reviewer(s).

### Why Re-Review Matters

- Reviewer needs to verify their feedback was addressed correctly
- Prevents misunderstandings from lingering
- Closes the feedback loop professionally
- Required for both internal and maintainer reviews

### Re-Review Flow

```
Comments Addressed
       │
       ▼
Push changes to PR branch
       │
       ▼
Report completion to TPM
       │
       ▼
TPM requests re-review from
original reviewer(s)
       │
       ▼
Reviewer verifies changes
```

### Re-Review Request Template

See `pr_comments.md` for the "Re-Review Request" template.

## Key Checkpoints

1. **Internal Completeness** - All deliverables (HLD, code, tests) present before internal review
2. **Internal Approval** - All team reviewers approve before notifying maintainer
3. **Single Maintainer Review** - Maintainer reviews complete work once
4. **Issue Update** - Always update linked issue after merge

## Internal Reviewer Responsibilities

| Reviewer | Focus Areas |
|----------|-------------|
| Architect | Design alignment, architecture decisions, HLD quality |
| Developer | Code quality, patterns, unit test coverage |
| QA | Test coverage, test quality, e2e scenarios |

## Maintainer Notification Template

When internal review is complete:

```markdown
## Ready for Review

This PR implements #[issue_number].

**Contents:**
- HLD: [brief description]
- Implementation: [what was built]
- Tests: [test coverage summary]

**Internal Review:** ✅ Complete (Arch, Dev, QA approved)

Ready for your review when convenient.
```

## Anti-Patterns

| Anti-Pattern | Problem | Better Approach |
|--------------|---------|-----------------|
| Notifying maintainer early | Incomplete work, wasted review time | Complete all work + internal review first |
| Skipping internal review | Quality issues reach maintainer | Always do internal review |
| Multiple PRs per issue | Fragmented review, merge conflicts | One PR with all deliverables |
| Nagging maintainer | Annoying, unprofessional | One notification, then wait |
