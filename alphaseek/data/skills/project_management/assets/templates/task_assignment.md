# Task Assignment Format

Use this format when delegating tasks to team members.

## Template

```markdown
TASK: [clear, specific goal]
REPO: [owner/repo-name]
ISSUE: #[issue_number]
PR: #[pr_number] (if applicable)
CONTEXT: [relevant background from issue]
EXPECTED OUTPUT: [deliverable format - usually a PR]
CONSTRAINTS: [time, scope, dependencies]
```

## Field Descriptions

| Field | Required | Description |
|-------|----------|-------------|
| TASK | ✅ | Clear, specific goal for the assignee |
| REPO | ✅ | Repository in `owner/repo` format |
| ISSUE | ✅ | Parent issue number |
| PR | ⬜ | PR number if task relates to existing PR |
| CONTEXT | ✅ | Relevant background from issue/discussion |
| EXPECTED OUTPUT | ✅ | What the assignee should deliver |
| CONSTRAINTS | ⬜ | Time limits, scope boundaries, dependencies |

## ⚠️ Distributed Execution (CRITICAL)

Tasks run on **remote machines with NO shared filesystem**.

**Assignee MUST:**
1. **Clone the repo first** - always clone `REPO` before any file operations
2. **Check for AGENTS.md** - read repo-specific guidance if it exists
3. **Never assume files exist** - each task starts fresh
4. **Deliver via PR** - PRs are the only persistent artifact across machines

```bash
# Always start by cloning
git clone https://github.com/{REPO}.git
cd {repo-name}

# Check for repo-specific guidance
cat AGENTS.md  # if exists, follow its instructions

# Verify before any file operations
pwd
ls -la
```

**NEVER** assume files exist locally.
**NEVER** perform file operations (read_file, write_file, read_dir) before cloning.
**ALWAYS** clone the repo first.
**ALWAYS** check for AGENTS.md after cloning.

## Example: New Feature

```markdown
TASK: Implement OAuth2 authentication flow
REPO: xflops-io/alphaseek
ISSUE: #42
CONTEXT: User requested SSO support. HLD approved in PR #45. Use PKCE flow.
EXPECTED OUTPUT: PR with implementation, unit tests, and updated docs
CONSTRAINTS: Follow HLD design, no new dependencies without approval
```

## Example: External Repo

```markdown
TASK: Add integration example to upstream docs
REPO: openai/openai-python
ISSUE: #42
CONTEXT: Need to add Alphaseek integration example to OpenAI SDK docs
EXPECTED OUTPUT: PR to upstream repo with example code
CONSTRAINTS: Follow their contribution guidelines
```

## Example: PR Review Fix

```markdown
TASK: Address code review comments on auth implementation
REPO: xflops-io/alphaseek
ISSUE: #42
PR: #47
BRANCH: feat/issue-42-oauth-auth
CONTEXT: Reviewer requested error handling improvements and test coverage
EXPECTED OUTPUT: Push fixes to existing PR #47
CONSTRAINTS: Do not change public API

⚠️ IMPORTANT: Checkout branch `feat/issue-42-oauth-auth` and push to it.
Do NOT create a new branch or new PR.
```

## Example: Adding Changes to Existing PR (CRITICAL)

When adding changes to an **existing open PR**, you MUST include the branch name:

```markdown
TASK: Add e2e tests for Python and Rust SDKs
REPO: xflops/flame
ISSUE: #12
PR: #15
BRANCH: feat/issue-12-shim-config-migration
CONTEXT: Maintainer requested e2e tests be added to the existing PR
EXPECTED OUTPUT: Push new commit(s) to existing PR #15

⚠️ WORKFLOW FOR EXISTING PR:
1. Clone the repository
2. Fetch all branches: `git fetch origin`
3. Checkout the EXISTING branch: `git checkout feat/issue-12-shim-config-migration`
4. Make changes (add e2e tests)
5. Commit: `git commit -m "[e2e] Add tests for Python and Rust SDKs"`
6. Push to SAME branch: `git push origin feat/issue-12-shim-config-migration`

DO NOT create a new branch.
DO NOT create a new PR.
Pushing to the existing branch automatically updates PR #15.
```

### How to Get the Branch Name

If the branch name is not provided, load the platform skill to retrieve the PR's head branch.

## Example: Bug Fix

```markdown
TASK: Fix token refresh race condition
REPO: xflops-io/alphaseek
ISSUE: #58
CONTEXT: Users report intermittent 401 errors. Likely race condition in refresh logic.
EXPECTED OUTPUT: PR with fix and regression test
CONSTRAINTS: Minimal changes, add test that reproduces the bug
```
