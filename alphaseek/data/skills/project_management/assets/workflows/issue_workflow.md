# Issue Workflow

Standard workflow for handling issues from receipt to resolution using a **single PR model**.

## Workflow Diagram

```
USER MESSAGE
    │
    ▼
TPM ASSIGNS TO ARCH
    │
    ▼
┌───────────────────────────────────────┐
│           INTERNAL WORK               │
│  (all in same PR, team collaborates)  │
│  (internal details NOT shared)        │
├───────────────────────────────────────┤
│                                       │
│  DESIGN ──→ Arch analyzes & creates   │
│             HLD (may create PR)       │
│      │                                │
│      ▼                                │
│  IMPLEMENT ──→ Dev creates branch/PR  │
│                adds code & tests      │
│      │                                │
│      ▼                                │
│  TEST ──→ QA adds e2e tests & runs    │
│      │                                │
│      ▼                                │
│  INTERNAL REVIEW                      │
│  (Arch, Dev, QA approve internally)   │
│                                       │
└───────────────────────────────────────┘
    │
    ▼
⛔ GATE: Team approved internally?
    │
    ▼
TPM POSTS STATUS: "Ready for review" + PR link
    │
    ▼
WAIT FOR MAINTAINER APPROVAL
    │
    ▼
⛔ GATE: Maintainer approved?
    │
    ▼
MERGE PR (auto-closes linked issue)
    │
    ▼
POST FINAL SUMMARY to user
```

## User Communication

### What Users See

| When | Post to Issue |
|------|---------------|
| Work starts | "Working on this. PR: #N" |
| Ready for review | "Ready for your review. PR: #N" |
| After merge | Final summary (issue auto-closed by PR) |

### What Users Don't See

Internal phases (design, implementation, testing, internal review) are **never** exposed to users. Team coordination happens in PR comments or internal channels.

## Phase Details

### 1. RECEIVE: New Issue or User Message

- TPM reads and understands request
- TPM assigns to Arch for analysis/design
- TPM posts "Working on this" to issue (after PR exists)

### 2. DESIGN (Internal)

- Arch analyzes requirements and drafts HLD (High-Level Design)
- Arch may create initial PR with HLD document
- If questions for user → TPM asks on issue, wait for response
- Arch marks design ready for implementation

### 3. IMPLEMENT (Internal)

- Dev creates branch and PR (if not already created by Arch)
- Dev creates implementation based on HLD
- Dev writes unit tests (required)
- Dev updates documentation (required)
- Dev commits all to the PR

### 4. TEST (Internal)

- QA creates test plan aligned with HLD
- QA adds e2e/integration tests to PR
- QA executes tests
- Dev fixes issues (max 5 cycles)

### 5. INTERNAL REVIEW (Internal)

- Arch reviews design alignment
- Dev (reviewer) reviews code quality
- QA confirms test coverage
- All internal reviewers approve
- **Max 5 review rounds** before escalation

### 6. MAINTAINER REVIEW

- TPM posts "Ready for review" to issue
- Maintainer reviews complete work
- Address maintainer feedback (max 5 rounds)
- Maintainer approves

### 7. COMPLETE

- Merge PR (issue auto-closes via `Closes #N` in PR body)
- TPM summarizes work done
- TPM posts comprehensive response to user

> **Note:** Alphaseek does NOT manually close issues. Issue closure happens automatically when the PR is merged (via `Closes #N` link), or by maintainer request.

## Single PR Benefits

| Benefit | Description |
|---------|-------------|
| Less overhead | One PR to track, review, merge |
| Atomic delivery | All changes land together |
| Cleaner history | One merge commit per feature |
| Faster turnaround | No waiting between phase merges |
| Simpler for maintainer | Review once, not three times |
| Clean user experience | Users see progress, not internal details |

## Phase Ownership

| Phase | Owner | Deliverable |
|-------|-------|-------------|
| Receive & Assign | TPM | Task assignment to Arch |
| Design | Architect | HLD (may create initial PR) |
| Implementation | Developer | Branch/PR + code + unit tests |
| Testing | QA | E2E tests + results |
| Internal Review | All | Team approval |
| Maintainer Review | TPM | Coordinate feedback |
| Completion | TPM | Final summary (PR merge closes issue) |

## Maximum Iteration Rule

Prevent infinite back-and-forth:

- **Max 5 rounds** for internal review/revision
- **Max 5 cycles** for test-fix iterations
- **Max 5 rounds** for maintainer feedback
- After max rounds without progress → escalate or decide
- Track explicitly: "Round 1/5", "Round 2/5", etc.

### Deadlock Resolution

When stuck after max rounds:

- **No agreement** → Decision maker makes final call
- **External blocker** → Pause and escalate
- **Scope creep** → Propose scope reduction
