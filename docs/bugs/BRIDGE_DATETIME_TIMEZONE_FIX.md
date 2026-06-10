# Bridge Datetime Timezone Fix

**Date:** 2026-02-04  
**Severity:** High (Runtime Error)  
**Status:** Fixed

## Problem Description

The GitHub bridge crashed with a `TypeError` when checking if issues were stale:

```
TypeError: can't subtract offset-naive and offset-aware datetimes
```

This occurred in `_check_if_stale()` when comparing timestamps.

## Root Cause

**Mixed datetime types:**
- GitHub API returns **timezone-aware** datetime strings (ISO format with timezone)
- Our code used `datetime.utcnow()` which returns **timezone-naive** datetimes
- Python cannot perform arithmetic operations between naive and aware datetimes

**Example of the issue:**
```python
# GitHub API returns this (aware):
"2026-02-04T10:30:00Z"  # Parsed as datetime with UTC timezone

# Our code used this (naive):
datetime.utcnow()  # No timezone information

# This fails:
datetime.utcnow() - aware_datetime  # TypeError!
```

## Solution Implemented

### 1. Import timezone support
Added `timezone` import to all bridge modules:

```python
from datetime import datetime, timezone
```

### 2. Replace all naive datetime calls
Changed all instances of `datetime.utcnow()` to `datetime.now(timezone.utc)`:

### 3. Fix deserialization to ensure timezone-aware datetimes
Added `_ensure_timezone_aware()` helper function and updated all `from_dict()` methods to handle both:
- **New state files** with timezone-aware ISO strings (e.g., `2026-02-04T10:30:00+00:00`)
- **Old state files** with naive ISO strings (e.g., `2026-02-04T10:30:00`) - assumes UTC

**Files Modified:**
- `alphaseek/bridges/github_bridge.py` (5 instances + imports)
- `alphaseek/bridges/base.py` (3 instances + imports)  
- `alphaseek/bridges/recovery.py` (2 instances + imports)
- `alphaseek/bridges/models.py` (2 default_factory instances + imports)
- `alphaseek/bridges/state.py` (imports only)

**Example fix:**
```python
# Before (naive)
state.last_check = datetime.utcnow()

# After (aware)
state.last_check = datetime.now(timezone.utc)
```

## Files Changed

### alphaseek/bridges/github_bridge.py
```python
# Line 4: Added timezone import
from datetime import datetime, timezone

# Line 132: state.last_check
state.last_check = datetime.now(timezone.utc)

# Line 285: IssueState creation
last_updated=datetime.now(timezone.utc),

# Line 332: _check_if_stale comparison
hours_since = (datetime.now(timezone.utc) - last_bot_comment_time).total_seconds() / 3600

# Line 440: last_comment_time update
issue_state.last_comment_time = datetime.now(timezone.utc)

# Line 528: stale issue check
hours_since = (datetime.now(timezone.utc) - issue_state.last_comment_time).total_seconds() / 3600
```

### alphaseek/bridges/base.py
```python
# Line 7: Added timezone import
from datetime import datetime, timezone

# Line 74: _start_time initialization
self._start_time = datetime.now(timezone.utc)

# Lines 136, 139: stats updates
self.stats.last_check = datetime.now(timezone.utc)
self.stats.uptime_seconds = (datetime.now(timezone.utc) - self._start_time).total_seconds()
```

### alphaseek/bridges/recovery.py
```python
# Line 5: Added timezone import
from datetime import datetime, timezone

# Lines 130, 135: Message timestamp
session.add_message(Message(role="system", content=history, timestamp=datetime.now(timezone.utc)))
session.add_message(Message(role="system", content="...", timestamp=datetime.now(timezone.utc)))
```

### alphaseek/bridges/models.py
```python
# Line 4: Added timezone import
from datetime import datetime, timezone

# Added helper function to ensure datetimes are timezone-aware
def _ensure_timezone_aware(dt_or_str: datetime | str | None) -> datetime | None:
    """Ensure datetime is timezone-aware (assumes UTC if naive)."""
    if dt_or_str is None:
        return None
    if isinstance(dt_or_str, str):
        dt = datetime.fromisoformat(dt_or_str)
    else:
        dt = dt_or_str
    # If naive, assume UTC
    return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)

# Lines 56-57: IssueState default factories
first_seen: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
last_updated: datetime = field(default_factory=lambda: datetime.now(timezone.utc))

# IssueState.from_dict() - parse and ensure timezone-aware
data["first_seen"] = _ensure_timezone_aware(data.get("first_seen"))
data["last_updated"] = _ensure_timezone_aware(data.get("last_updated"))
data["last_comment_time"] = _ensure_timezone_aware(data.get("last_comment_time"))
```

### alphaseek/bridges/state.py
```python
# Line 6: Added timezone import
from datetime import datetime, timezone

# Import helper function
from alphaseek.bridges.models import _ensure_timezone_aware

# BridgeState.from_dict() - parse and ensure timezone-aware
data["last_check"] = _ensure_timezone_aware(data.get("last_check"))
stats_data["last_check"] = _ensure_timezone_aware(stats_data.get("last_check"))
```

## Verification Steps

### Option 1: Clean Start (Recommended)
Delete old state files with naive datetimes:

```bash
# Find bridge data directory (check config or default: ~/.alphaseek/bridge_data/)
rm -rf ~/.alphaseek/bridge_data/*

# Start bridge fresh
alphaseek --start-bridge
```

### Option 2: Automatic Migration
The fix includes backward compatibility - old naive datetimes are automatically converted to UTC:

```bash
# Just restart the bridge
alphaseek --start-bridge
```

### Verify Success

1. **Start the bridge:**
   ```bash
   alphaseek --start-bridge
   ```

2. **Verify no datetime errors:**
   - Bridge should run without `TypeError` about datetime subtraction
   - Check logs: `alphaseek --show-logs`
   - Look for successful stale checks

3. **Test stale issue detection:**
   - Create an old issue with no recent bot comments
   - Wait for bridge to check (or set short `check_interval`)
   - Verify stale notification is sent without errors

## Technical Details

### Why This Matters

**Timezone-aware vs Naive:**
- **Naive:** No timezone info, ambiguous (what timezone?)
- **Aware:** Has timezone info, unambiguous

**Python's rule:**
- Cannot mix naive and aware in comparisons/arithmetic
- This prevents bugs from timezone confusion

**Best Practice:**
- Always use **timezone-aware** datetimes for UTC times
- Use `datetime.now(timezone.utc)` instead of `datetime.utcnow()`
- Store timestamps as ISO 8601 strings with timezone (Z suffix)

### Compatibility

The `timezone` class was added in Python 3.2, and our project requires Python 3.13+, so this is fully compatible.

## Prevention

**Code Review Checklist:**
- [ ] All datetime operations use timezone-aware objects
- [ ] Use `datetime.now(timezone.utc)` for current UTC time
- [ ] Use `datetime.fromisoformat()` for parsing ISO strings
- [ ] Never use deprecated `datetime.utcnow()` or `datetime.utcfromtimestamp()`

**Testing:**
- Add tests that verify datetime comparisons work
- Test with actual GitHub API responses (timezone-aware)
- Include integration tests that check stale issue detection

## Related Issues

- Initial runtime fixes: `docs/bugs/GITHUB_BRIDGE_RUNTIME_FIXES.md`
- Function calling errors: `docs/bugs/BRIDGE_FUNCTION_CALLING_ERRORS.md`

## References

- [Python datetime documentation](https://docs.python.org/3/library/datetime.html)
- [PEP 495 - Local Time Disambiguation](https://www.python.org/dev/peps/pep-0495/)
- [ISO 8601 format](https://en.wikipedia.org/wiki/ISO_8601)
