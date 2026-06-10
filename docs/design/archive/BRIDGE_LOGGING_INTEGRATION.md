# Bridge Logging Integration

**Date:** 2026-02-04  
**Status:** Complete  
**Related:** GitHub Bridge Implementation

## Overview

Integrated the bridge system with Alphaseek's centralized logging configuration to ensure consistent logging across all components, proper log levels, file rotation, and bridge-specific log context.

## Changes Made

### 1. Bridge-Specific Loggers

**File:** `alphaseek/bridges/base.py`

Added instance-level logger with bridge context in `BaseBridge.__init__()`:

```python
# Create bridge-specific logger with name in context
self.logger = logging.getLogger(f"alphaseek.bridges.{bridge_type}.{name}")
```

**Benefits:**
- Each bridge instance gets its own logger
- Logger name includes bridge type and instance name
- Easy to filter logs by bridge: `alphaseek.bridges.github.my-project`
- Inherits configuration from root Alphaseek logger

### 2. Updated All Logger References

**Files Modified:**
- `alphaseek/bridges/base.py` - Changed from module `logger` to instance `self.logger`
- `alphaseek/bridges/github_bridge.py` - Changed all `logger.` calls to `self.logger.`

**Pattern:**
```python
# Before (module-level):
logger.info(f"Bridge '{self.name}' started")

# After (instance-level with context):
self.logger.info("Bridge started")  # Name already in logger
```

### 3. Improved Error Logging

Added `exc_info=True` to error logs for better debugging:

```python
# Before:
logger.error(f"Error in monitoring cycle: {e}")

# After:
self.logger.error(f"Error in monitoring cycle: {e}", exc_info=True)
```

This captures full stack traces in log files for debugging.

### 4. Logger Naming Convention

**Hierarchy:**
```
alphaseek                           # Root logger
└── alphaseek.bridges              # Bridge system
    └── alphaseek.bridges.github   # GitHub bridge type
        └── alphaseek.bridges.github.my-project  # Specific instance
```

**Examples:**
- `alphaseek.bridges.base` - Base bridge functionality
- `alphaseek.bridges.github.my-project` - GitHub bridge for "my-project"
- `alphaseek.bridges.github.k82cn-todo` - GitHub bridge for "k82cn-todo"

## Log Output Examples

### Console Output (WARNING level)
```
WARNING: Empty watch_labels - no issues will be monitored
INFO: Initialized for repository owner/repo
INFO: Responding to 1 new message(s) on issue #123
INFO: Posted comment to issue #123
```

### File Output (DEBUG level)
```
2026-02-04 10:30:00 - alphaseek.bridges.github.my-project - INFO - Starting bridge
2026-02-04 10:30:01 - alphaseek.bridges.github.my-project - DEBUG - Fetching open issues for owner/repo
2026-02-04 10:30:02 - alphaseek.bridges.github.my-project - DEBUG - Found 5 open issues
2026-02-04 10:30:03 - alphaseek.bridges.github.my-project - INFO - Responding to 1 new message(s) on issue #123
2026-02-04 10:30:05 - alphaseek.bridges.github.my-project - INFO - Posted comment to issue #123
```

### Error with Stack Trace
```
2026-02-04 10:35:00 - alphaseek.bridges.github.my-project - ERROR - Error in monitoring cycle: Connection timeout
Traceback (most recent call last):
  File "alphaseek/bridges/base.py", line 125, in _monitoring_loop
    self.check()
  File "alphaseek/bridges/github_bridge.py", line 103, in check
    open_issues = self._fetch_open_issues()
  ...
requests.exceptions.Timeout: Connection timeout
```

## Configuration

Bridge logging uses Alphaseek's global configuration from `~/.alphaseek/config.toml`:

```toml
[logging]
level = "WARNING"          # Console level
file_level = "DEBUG"       # File level (more verbose)
enable_file_logging = true
directory = "~/.alphaseek/logs"
max_size_mb = 10
backup_count = 5
retention_days = 30
```

Or via environment variables:
```bash
export ALPHASEEK_LOG_LEVEL=INFO
export ALPHASEEK_FILE_LOG_LEVEL=DEBUG
```

Or via CLI:
```bash
alphaseek --start-bridge -v  # Verbose mode (DEBUG level)
```

## Log Filtering

### View Bridge Logs Only
```bash
# Using grep
tail -f ~/.alphaseek/logs/alphaseek.log | grep "alphaseek.bridges"

# Show specific bridge
tail -f ~/.alphaseek/logs/alphaseek.log | grep "alphaseek.bridges.github.my-project"
```

### View By Log Level
```bash
# Errors only
tail -f ~/.alphaseek/logs/alphaseek.log | grep ERROR

# Warnings and errors
tail -f ~/.alphaseek/logs/alphaseek.log | grep -E "(WARNING|ERROR)"
```

## Benefits

### 1. Unified Logging
- All Alphaseek components use same logging configuration
- Consistent log format across the application
- Single place to configure log levels and output

### 2. Bridge Context
- Logger names include bridge type and instance name
- Easy to identify which bridge logged what
- Can filter logs by specific bridge instance

### 3. Flexible Verbosity
- Console logs at WARNING level (user-friendly)
- File logs at DEBUG level (detailed for debugging)
- Can override with `-v` flag or environment variables

### 4. Log Rotation
- Automatic log file rotation (10MB default)
- Keeps 5 backup files by default
- Old logs cleaned up based on retention policy (30 days)

### 5. Better Debugging
- Full stack traces for errors (`exc_info=True`)
- Detailed context in file logs
- Thread-safe logging for concurrent bridges

## Testing

### Start Bridge with Verbose Logging
```bash
# Start with DEBUG console output
alphaseek --start-bridge -v

# Check log file
tail -f ~/.alphaseek/logs/alphaseek.log
```

### Monitor Specific Bridge
```bash
# In one terminal
alphaseek --start-bridge -v 2>&1 | grep "my-project"

# Or watch log file
tail -f ~/.alphaseek/logs/alphaseek.log | grep "github.my-project"
```

### Check Log Levels
```python
import logging
from alphaseek.logging_config import AlphaseekLogger

# Setup logging
fw_logger = AlphaseekLogger()
fw_logger.setup(log_level="INFO", file_log_level="DEBUG", verbose=False)

# Get bridge logger
bridge_logger = logging.getLogger("alphaseek.bridges.github.test")
bridge_logger.info("This appears in both console and file")
bridge_logger.debug("This appears only in file")
```

## Related Files

- `alphaseek/logging_config.py` - Centralized logging setup
- `alphaseek/bridges/base.py` - Base bridge with instance logger
- `alphaseek/bridges/github_bridge.py` - GitHub bridge with proper logging
- `alphaseek/cli.py` - CLI sets up logging before starting bridges
- `docs/design/logging.md` - Original logging design

## Future Enhancements

- [ ] Structured logging (JSON format) for machine parsing
- [ ] Separate log files per bridge instance
- [ ] Real-time log streaming via web interface
- [ ] Log aggregation for multiple bridge instances
- [ ] Performance metrics in logs (timing, API calls, etc.)

---

**Implemented by:** AI Assistant  
**Status:** ✅ Complete  
**Version:** 1.0
