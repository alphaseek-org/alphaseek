# Bug Fix Documentation

This directory contains detailed documentation for bug fixes in Alphaseek.

## Purpose

When fixing bugs, create a detailed documentation file here that includes:
- Problem description
- Root cause analysis
- Solution implemented
- Verification/testing
- Related files changed

## Naming Convention

Use the format: `BUGFIX_<SHORT_DESCRIPTION>.md`

Examples:
- `BUGFIX_CONFIG_SAVE.md`
- `BUGFIX_SESSION_LEAK.md`
- `BUGFIX_PROVIDER_TIMEOUT.md`

## Bug Fix Template

```markdown
# Bug Fix: <Short Title>

## Issue

Brief description of the bug and its impact.

## Root Cause

Technical explanation of what was causing the bug.

## Fix

Detailed description of the solution implemented.

## Verification

How the fix was tested and verified.

## Files Changed

- `path/to/file1.py` - Description of changes
- `path/to/file2.py` - Description of changes

## Impact

- **Before Fix**: What happened
- **After Fix**: Expected behavior

## Date

YYYY-MM-DD
```

---

## Current Bug Fixes

### [BUGFIX_CONFIG_SAVE.md](./BUGFIX_CONFIG_SAVE.md)
- **Issue**: Setup option 2 (save API key to config file) didn't persist the API key
- **Fix**: Updated `Config.save()` to include API key when set
- **Date**: 2026-02-01
- **Status**: ✅ Fixed and Tested

---

## Guidelines for AI Agents

When fixing a bug:

1. **Identify the Issue**: Clearly describe the bug and reproduction steps
2. **Find Root Cause**: Investigate and document the underlying cause
3. **Implement Fix**: Make minimal, targeted changes
4. **Add Tests**: Create or update tests to prevent regression
5. **Document**: Create a detailed bug fix document in this directory
6. **Update CHANGELOG**: Add entry to `CHANGELOG.md` under `### Fixed`

### Example Workflow

```bash
# 1. Fix the bug in code
# 2. Add/update tests
uv run pytest

# 3. Create bug fix documentation
# Create docs/bugs/BUGFIX_<NAME>.md

# 4. Update CHANGELOG.md
# Add entry under [Unreleased] > ### Fixed

# 5. Update this README.md
# Add entry to "Current Bug Fixes" section
```

---

## Related Documentation

- **CHANGELOG.md**: High-level bug fix entries
- **docs/design/**: Design documentation
- **tests/**: Test suite (verify fixes)

---

**Last Updated**: 2026-02-01
