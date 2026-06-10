# Logging Implementation Summary

> **Status:** Completed  
> **Date:** 2026-02-01  
> **Component:** Logging System

## Overview

Implemented comprehensive logging capability for Alphaseek to improve debuggability and troubleshooting. The logging system provides dual-stream output (console + file), automatic rotation, and configurable log levels.

## Changes Made

### New Files

1. **`alphaseek/logging_config.py`** - Core logging module
   - `AlphaseekLogger` class (singleton pattern)
   - `setup_logging()` function for initialization
   - Helper functions: `get_log_file_path()`, `get_log_dir()`, `cleanup_old_logs()`
   - Support for log rotation and cleanup

### Modified Files

1. **`alphaseek/config.py`**
   - Added logging configuration settings:
     - `log_dir`: Log directory path (default: `~/.alphaseek/logs`)
     - `log_level`: Console log level (default: WARNING)
     - `file_log_level`: File log level (default: DEBUG)
     - `enable_file_logging`: Enable/disable file logging (default: true)
     - `log_max_size_mb`: Max log file size (default: 10 MB)
     - `log_backup_count`: Number of backup files (default: 5)
     - `log_retention_days`: Retention period (default: 30 days)
   - Updated `_apply_toml_data()` to load logging settings from config file
   - Updated `_apply_env_vars()` to support logging environment variables
   - Updated `save()` to save logging settings
   - Updated `to_dict()` to include logging settings

2. **`alphaseek/cli.py`**
   - Imported new logging system: `from alphaseek.logging_config import setup_logging as setup_logging_system`
   - Updated `main()` to initialize logging with config settings
   - Added new CLI commands:
     - `cmd_show_logs()`: Display recent log entries
     - `cmd_log_path()`: Show log file locations
     - `cmd_clean_logs()`: Remove old log files
   - Added argument parsing for:
     - `--show-logs`: Display recent log entries
     - `--log-lines N`: Number of log lines to show (default: 50)
     - `--log-path`: Show log directory and file locations
     - `--clean-logs`: Remove old log files
     - `--log-older-than DAYS`: Age threshold for cleanup
   - Updated help text with logging examples

3. **`examples/config_example.toml`**
   - Added `[logging]` section with all logging configuration options
   - Included comments explaining each setting

### Documentation

1. **`docs/design/logging.md`** - Comprehensive logging documentation
   - Architecture and components
   - Features and configuration
   - Usage examples
   - Best practices
   - Troubleshooting

2. **`docs/design/LOGGING_IMPLEMENTATION.md`** - This file
   - Implementation summary
   - Changes made
   - Usage instructions

3. **`AGENTS.md`** - Updated with logging information
   - Added `logging_config.py` to module structure
   - Added logs directory to runtime structure
   - Added logging CLI commands to development commands
   - Updated debugging tips with logging commands

## Features

### 1. Dual-Stream Logging

- **Console Output**: Simple format, WARNING level (or DEBUG with `-v`)
- **File Output**: Detailed format with timestamps and line numbers, DEBUG level
- **Component-Specific Levels**: Alphaseek modules at DEBUG, third-party libraries at INFO (reduces noise)

### 2. Automatic Log Rotation

- Logs rotate when reaching max size (default: 10 MB)
- Keeps configurable number of backup files (default: 5)
- Total storage: ~60 MB (10 MB × 6 files)

### 3. Configurable Levels

- DEBUG, INFO, WARNING, ERROR, CRITICAL
- Separate levels for console and file output
- Override with `-v`/`--verbose` flag

### 4. Automatic Cleanup

- Remove logs older than retention period (default: 30 days)
- Manual cleanup: `alphaseek --clean-logs`
- Custom retention: `alphaseek --clean-logs --log-older-than 7`

### 5. CLI Management

- View recent logs: `alphaseek --show-logs`
- Show log paths: `alphaseek --log-path`
- Clean old logs: `alphaseek --clean-logs`

## Usage

### Configuration

**Config File (`~/.alphaseek/config.toml`):**

```toml
[logging]
directory = "~/.alphaseek/logs"
level = "WARNING"
file_level = "DEBUG"
enable_file_logging = true
max_size_mb = 10
backup_count = 5
retention_days = 30
```

**Environment Variables:**

```bash
export ALPHASEEK_LOG_DIR="~/custom/logs"
export ALPHASEEK_LOG_LEVEL="INFO"
export ALPHASEEK_FILE_LOG_LEVEL="DEBUG"
export ALPHASEEK_ENABLE_FILE_LOGGING="true"
export ALPHASEEK_LOG_MAX_SIZE_MB="20"
export ALPHASEEK_LOG_BACKUP_COUNT="10"
export ALPHASEEK_LOG_RETENTION_DAYS="60"
```

### CLI Commands

```bash
# Run with verbose logging
alphaseek -v

# Show recent log entries
alphaseek --show-logs
alphaseek --show-logs --log-lines 100

# Show log file locations
alphaseek --log-path

# Clean old log files
alphaseek --clean-logs
alphaseek --clean-logs --log-older-than 7
```

### Programmatic Usage

```python
from alphaseek.logging_config import setup_logging
import logging

# Set up logging
setup_logging(verbose=True, enable_file_logging=True)

# Use standard Python logging
logger = logging.getLogger(__name__)
logger.debug("Debug message")
logger.info("Info message")
logger.warning("Warning message")
logger.error("Error message")
```

## Log Format

### Console

```
WARNING: API key not found
ERROR: Failed to connect to provider
```

### File

```
2026-02-01 10:15:30,123 - alphaseek.config - INFO - [config.py:85] - Loaded configuration
2026-02-01 10:15:31,789 - alphaseek.agent - ERROR - [agent.py:56] - API key not found
```

## Directory Structure

```
~/.alphaseek/
├── config.toml
├── sessions/
│   └── <session-id>/
│       ├── session.json
│       └── messages.json
└── logs/              # NEW
    ├── alphaseek.log    # Current log
    ├── alphaseek.log.1  # Backup 1
    ├── alphaseek.log.2  # Backup 2
    └── ...
```

## Testing

To test the logging implementation:

```bash
# 1. Run with verbose logging
alphaseek -v

# 2. Check log file created
alphaseek --log-path

# 3. View log contents
alphaseek --show-logs

# 4. Generate some logs by running various commands
alphaseek --list-sessions
alphaseek --show-config
alphaseek --validate-api-key

# 5. Check logs again
alphaseek --show-logs

# 6. Clean old logs
alphaseek --clean-logs --log-older-than 0

# 7. Verify logs directory
ls ~/.alphaseek/logs/
```

## Best Practices

### For Users

1. Keep file logging enabled for troubleshooting
2. Use `-v` flag when debugging issues
3. Review logs after errors with `--show-logs`
4. Include relevant log entries in bug reports
5. Clean logs periodically to free space

### For Developers

1. Use appropriate log levels:
   - DEBUG: Detailed diagnostic info
   - INFO: General informational messages
   - WARNING: Warning messages
   - ERROR: Error messages
   - CRITICAL: Critical errors

2. Log meaningful information:
   ```python
   # Good
   logger.info(f"Session created: {session.id}")
   logger.error(f"Failed to load session {session_id}: {e}")
   
   # Bad
   logger.info("Something happened")
   ```

3. Never log sensitive data:
   ```python
   # Good
   logger.info("API key loaded from keyring")
   
   # Bad - NEVER DO THIS
   logger.info(f"API key: {api_key}")
   ```

4. Use exception context:
   ```python
   try:
       result = operation()
   except Exception as e:
       logger.error(f"Operation failed: {e}", exc_info=True)
   ```

## Benefits

1. **Improved Debuggability**: Detailed logs help identify and fix issues
2. **Better User Support**: Users can share logs when reporting issues
3. **Development Efficiency**: Faster debugging during development
4. **Production Monitoring**: Track issues in production environments
5. **Audit Trail**: Keep history of operations and errors

## Future Enhancements

Potential improvements for the logging system:

1. **Structured Logging**: JSON format for log aggregation
2. **Remote Logging**: Send logs to centralized services
3. **Log Filtering**: Filter by module/level/keyword
4. **Log Analysis**: Built-in tools for analyzing logs
5. **Performance Metrics**: Log timing and performance data
6. **Log Compression**: Compress old logs to save space
7. **Async Logging**: Non-blocking log writes
8. **Log Sanitization**: Auto-redact sensitive data

## Related Files

- `alphaseek/logging_config.py` - Core implementation
- `alphaseek/config.py` - Configuration integration
- `alphaseek/cli.py` - CLI commands
- `docs/design/logging.md` - Full documentation
- `examples/config_example.toml` - Configuration example

## Environment Variables

| Variable | Description | Default |
|----------|-------------|---------|
| `ALPHASEEK_LOG_DIR` | Log directory path | `~/.alphaseek/logs` |
| `ALPHASEEK_LOG_LEVEL` | Console log level | `WARNING` |
| `ALPHASEEK_FILE_LOG_LEVEL` | File log level | `DEBUG` |
| `ALPHASEEK_ENABLE_FILE_LOGGING` | Enable file logging | `true` |
| `ALPHASEEK_LOG_MAX_SIZE_MB` | Max log file size (MB) | `10` |
| `ALPHASEEK_LOG_BACKUP_COUNT` | Number of backup files | `5` |
| `ALPHASEEK_LOG_RETENTION_DAYS` | Retention period (days) | `30` |

## Troubleshooting

### Logs Not Being Created

1. Check if file logging is enabled: `alphaseek --show-config`
2. Verify directory permissions: `ls -la ~/.alphaseek/`
3. Check for errors in console output

### Log Files Too Large

1. Reduce `max_size_mb` in config
2. Reduce `backup_count`
3. Clean logs more frequently

### Too Much/Too Little Information

1. Adjust `log_level` for console output
2. Adjust `file_log_level` for file output
3. Use `-v` flag for temporary DEBUG output

## Verification

To verify the implementation:

```bash
# Check module imports correctly
python -c "from alphaseek.logging_config import setup_logging; print('OK')"

# Check CLI commands exist
alphaseek --help | grep -E "(show-logs|log-path|clean-logs)"

# Check configuration includes logging
alphaseek --show-config | grep -A5 "logging"
```

## Recent Updates

### Debug Logging Improvements (2026-02-01)

Added comprehensive debug logging throughout core modules to significantly improve debuggability.

**Modules Enhanced:**
- `session.py`: Session creation, loading, saving, cleanup with detailed operation tracking
- `storage.py`: File operations, atomic writes, data validation
- `agent.py`: Provider initialization, message sending, skill loading
- `config.py`: Configuration loading, saving, keyring access

**Key Features:**
- Entry/exit logging for all major operations
- Parameter and result logging
- Timing information for debouncing and performance
- Detailed error messages with context
- File size and byte count tracking
- State change logging

**Example Output:**
```
DEBUG: Creating new session with title: 'My Chat'
DEBUG: Using provider config: openai/gpt-4
DEBUG: Session object created with ID: abc123
DEBUG: Saving session abc123 (force=False, messages=0)
DEBUG: Writing session metadata to: ~/.alphaseek/sessions/abc123/session.json
DEBUG: Wrote 503 bytes to temp file
DEBUG: Atomic rename complete
INFO: Created new session: abc123 (title: 'My Chat')
```

### Component-Specific Log Levels (2026-02-01)

Enhanced logging to reduce noise from third-party libraries:

**Changes:**
- Set root logger to INFO level (filters third-party DEBUG messages)
- Set `alphaseek.*` loggers to DEBUG level (detailed Alphaseek logs)
- Updated documentation with component-specific examples

**Benefits:**
- Reduced noise from `httpx`, `openai`, `urllib3`, and other dependencies
- Focused debugging - only see Alphaseek's detailed behavior
- Cleaner log files and console output
- Better performance (less log processing)

**Combined Result:**
With both improvements, you get detailed Alphaseek logs without third-party noise:
- 100+ new debug log statements across core modules
- Component-specific filtering keeps logs clean
- Easy to trace operations end-to-end
- Perfect for debugging and troubleshooting

## Commit Message

```
[logging] add comprehensive logging system with rotation and cleanup

- Added alphaseek/logging_config.py with AlphaseekLogger singleton
- Updated config.py with logging configuration settings
- Added CLI commands: --show-logs, --log-path, --clean-logs
- Implemented automatic log rotation (10MB per file, 5 backups)
- Added log cleanup functionality based on retention period
- Component-specific levels: Alphaseek DEBUG, third-party INFO
- Updated documentation with logging guide
- Updated AGENTS.md with logging information
```

## References

- [Python Logging HOWTO](https://docs.python.org/3/howto/logging.html)
- [RotatingFileHandler](https://docs.python.org/3/library/logging.handlers.html#rotatingfilehandler)
- [Logging Cookbook](https://docs.python.org/3/howto/logging-cookbook.html)
