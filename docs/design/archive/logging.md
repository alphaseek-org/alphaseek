# Logging System Design

> **Status:** Implemented  
> **Version:** 0.1.0  
> **Last Updated:** 2026-02-01

## Overview

Alphaseek includes a comprehensive logging system designed to improve debuggability and troubleshooting. The logging system provides:

- **Console output** for user-facing messages
- **File output** with automatic rotation for debugging
- **Configurable log levels** for both console and file output
- **Automatic cleanup** of old log files
- **Structured formatting** for easy parsing and analysis

## Architecture

### Components

```
alphaseek/
├── logging_config.py    # Logging configuration and setup
└── cli.py              # CLI integration for log management
```

### Directory Structure

```
~/.alphaseek/
└── logs/
    ├── alphaseek.log          # Current log file
    ├── alphaseek.log.1        # Backup log file 1
    ├── alphaseek.log.2        # Backup log file 2
    └── ...                   # Additional backups
```

## Features

### 1. Dual Output Streams

**Console Output:**
- Simple format for user readability
- Default level: WARNING
- Can be overridden with `-v`/`--verbose` flag
- Format: `LEVEL: message`

**File Output:**
- Detailed format for debugging
- Default level: DEBUG (more verbose than console)
- Includes filename, line number, timestamp
- Format: `timestamp - module - level - [file:line] - message`

**Component-Specific Levels:**
- **Alphaseek modules** (`alphaseek.*`): DEBUG level - detailed logging for our code
- **Third-party libraries**: INFO level - reduces noise from dependencies
- This provides detailed Alphaseek logs without cluttering with library debug messages

### 2. Automatic Log Rotation

Logs automatically rotate when they reach a specified size (default: 10 MB):

```
alphaseek.log        → alphaseek.log.1
alphaseek.log.1      → alphaseek.log.2
alphaseek.log.2      → alphaseek.log.3
...
```

Default configuration:
- **Max size per file:** 10 MB
- **Backup count:** 5 files
- **Total storage:** Up to 60 MB (10 MB × 6 files)

### 3. Configurable Levels

Available log levels (from most to least verbose):
1. **DEBUG** - Detailed information for debugging
2. **INFO** - General informational messages
3. **WARNING** - Warning messages (default for console)
4. **ERROR** - Error messages
5. **CRITICAL** - Critical errors

### 4. Automatic Cleanup

Old log files are automatically removed based on retention policy:
- **Default retention:** 30 days
- **Manual cleanup:** `alphaseek --clean-logs`
- **Custom retention:** `alphaseek --clean-logs --log-older-than 7`

## Configuration

### Config File

Add logging settings to `~/.alphaseek/config.toml`:

```toml
[logging]
# Directory for log files
directory = "~/.alphaseek/logs"

# Console log level (WARNING recommended for production)
level = "WARNING"

# File log level (DEBUG recommended for troubleshooting)
file_level = "DEBUG"

# Enable or disable file logging
enable_file_logging = true

# Maximum size of each log file in MB
max_size_mb = 10

# Number of backup files to keep
backup_count = 5

# Days to retain log files
retention_days = 30
```

### Environment Variables

Override config settings with environment variables:

```bash
# Log directory
export ALPHASEEK_LOG_DIR="~/custom/logs"

# Console log level
export ALPHASEEK_LOG_LEVEL="INFO"

# File log level
export ALPHASEEK_FILE_LOG_LEVEL="DEBUG"

# Enable/disable file logging
export ALPHASEEK_ENABLE_FILE_LOGGING="true"

# Max size per log file (in MB)
export ALPHASEEK_LOG_MAX_SIZE_MB="20"

# Number of backup files
export ALPHASEEK_LOG_BACKUP_COUNT="10"

# Retention period (in days)
export ALPHASEEK_LOG_RETENTION_DAYS="60"
```

### Command-Line Options

```bash
# Enable verbose logging (console DEBUG level)
alphaseek -v
alphaseek --verbose

# Show recent log entries
alphaseek --show-logs
alphaseek --show-logs --log-lines 100

# Show log file locations
alphaseek --log-path

# Clean old log files
alphaseek --clean-logs
alphaseek --clean-logs --log-older-than 7
```

## Usage Examples

### Basic Usage

```python
import logging
from alphaseek.logging_config import setup_logging

# Set up logging (typically done in CLI)
setup_logging(verbose=True)

# Use standard Python logging
logger = logging.getLogger(__name__)
logger.debug("Detailed debug information")
logger.info("General information")
logger.warning("Warning message")
logger.error("Error occurred")
```

### Programmatic Configuration

```python
from pathlib import Path
from alphaseek.logging_config import setup_logging

# Custom logging setup
setup_logging(
    log_dir=Path("/var/log/alphaseek"),
    log_level="INFO",
    file_log_level="DEBUG",
    verbose=False,
    enable_file_logging=True,
    max_bytes=20 * 1024 * 1024,  # 20 MB
    backup_count=10,
)
```

### Dynamic Level Changes

```python
from alphaseek.logging_config import set_console_level, set_file_level
import logging

# Change console level during runtime
set_console_level("DEBUG")

# Change file level during runtime
set_file_level("INFO")

# Configure specific module levels (advanced)
logging.getLogger("httpx").setLevel(logging.WARNING)  # Quiet httpx
logging.getLogger("openai").setLevel(logging.WARNING)  # Quiet OpenAI SDK
logging.getLogger("alphaseek.storage").setLevel(logging.DEBUG)  # Detailed storage logs
```

### Viewing Logs

```bash
# Show last 50 lines (default)
alphaseek --show-logs

# Show last 100 lines
alphaseek --show-logs --log-lines 100

# Show log file path
alphaseek --log-path

# View log file directly
tail -f ~/.alphaseek/logs/alphaseek.log

# Search logs
grep "ERROR" ~/.alphaseek/logs/alphaseek.log

# View rotated logs
cat ~/.alphaseek/logs/alphaseek.log.1
```

## Log Format Examples

### Console Output

```
WARNING: API key not found in configuration
ERROR: Failed to connect to provider: Connection timeout
```

### File Output

```
2026-02-01 10:15:30,123 - alphaseek.config - INFO - [config.py:85] - Loaded configuration from /home/user/.alphaseek/config.toml
2026-02-01 10:15:30,456 - alphaseek.session - DEBUG - [session.py:142] - Creating new session with ID: abc123
2026-02-01 10:15:31,789 - alphaseek.agent - WARNING - [agent.py:56] - API key not found in configuration
2026-02-01 10:15:32,012 - alphaseek.providers.openai - ERROR - [openai_provider.py:78] - Failed to connect to provider: Connection timeout
```

## Best Practices

### For Users

1. **Keep file logging enabled** - It's invaluable for troubleshooting
2. **Use verbose mode for debugging** - Run with `-v` when investigating issues
3. **Review logs after errors** - Use `--show-logs` to see recent errors
4. **Clean logs periodically** - Use `--clean-logs` to free up space
5. **Include logs in bug reports** - Share relevant log entries when reporting issues

### For Developers

1. **Use appropriate log levels:**
   - `DEBUG`: Detailed diagnostic information (function entry/exit, variable values)
   - `INFO`: General informational messages (session created, config loaded)
   - `WARNING`: Warning messages (deprecated features, recoverable errors)
   - `ERROR`: Error messages (failed operations, exceptions)
   - `CRITICAL`: Critical errors (system failures, data corruption)

2. **Log meaningful information:**
   ```python
   # Good
   logger.info(f"Session created: {session.id}")
   logger.error(f"Failed to load session {session_id}: {e}")
   
   # Bad
   logger.info("Something happened")
   logger.error("Error")
   ```

3. **Never log sensitive data:**
   ```python
   # Good
   logger.info(f"API key loaded from keyring")
   
   # Bad
   logger.info(f"API key: {api_key}")  # NEVER DO THIS!
   ```

4. **Use exceptions for error context:**
   ```python
   try:
       session = manager.load_session(session_id)
   except Exception as e:
       logger.error(f"Failed to load session {session_id}: {e}", exc_info=True)
   ```

5. **Log at appropriate locations:**
   - Module initialization
   - Configuration loading
   - API calls (before and after)
   - Error conditions
   - Resource cleanup
   - Important state changes

6. **Component-specific logging:**
   - Alphaseek modules automatically log at DEBUG level
   - Third-party libraries log at INFO level (reduces noise)
   - Override specific modules if needed:
   ```python
   import logging
   logging.getLogger("httpx").setLevel(logging.WARNING)
   ```

## Troubleshooting

### Logs Not Being Created

1. Check if file logging is enabled:
   ```bash
   alphaseek --show-config
   ```

2. Verify log directory exists and is writable:
   ```bash
   ls -la ~/.alphaseek/logs/
   ```

3. Check for permission errors in console output

### Log Files Too Large

1. Reduce `max_size_mb` in config:
   ```toml
   [logging]
   max_size_mb = 5
   ```

2. Reduce `backup_count`:
   ```toml
   [logging]
   backup_count = 3
   ```

3. Set more aggressive retention:
   ```bash
   alphaseek --clean-logs --log-older-than 7
   ```

### Too Much/Too Little Information

1. Adjust console log level:
   ```toml
   [logging]
   level = "INFO"  # Show more console output
   ```

2. Adjust file log level:
   ```toml
   [logging]
   file_level = "WARNING"  # Show less file output
   ```

3. Use verbose mode temporarily:
   ```bash
   alphaseek -v  # DEBUG level for this run only
   ```

## Implementation Details

### Singleton Pattern

The `AlphaseekLogger` class uses a singleton pattern to ensure consistent configuration across the application:

```python
class AlphaseekLogger:
    _instance = None
    _initialized = False
    
    def __new__(cls):
        if cls._instance is None:
            cls._instance = super().__new__(cls)
        return cls._instance
```

### RotatingFileHandler

Python's `logging.handlers.RotatingFileHandler` handles automatic log rotation:

- Checks file size before each write
- Rotates when size exceeds `maxBytes`
- Keeps up to `backupCount` old files
- Thread-safe for concurrent access

### Integration with Config

Logging configuration is integrated with Alphaseek's config system:

1. Config loaded from file/env vars
2. Logging setup called with config values
3. Config changes don't affect active logging (restart required)

## Future Enhancements

### Planned Features

1. **Structured logging** - JSON format for log aggregation systems
2. **Remote logging** - Send logs to centralized logging services
3. **Log filtering** - Filter by module, level, or keyword
4. **Log analysis** - Built-in tools for analyzing logs
5. **Performance metrics** - Log timing and performance data
6. **Log compression** - Compress old log files to save space

### Considerations

- **Async logging** - Non-blocking log writes for better performance
- **Log sanitization** - Automatically redact sensitive data
- **Custom handlers** - Plugin system for custom log destinations
- **Log levels per module** - Different levels for different modules

## Debug Logging Coverage

Alphaseek includes comprehensive debug logging across all core modules:

- **100+ debug log statements** providing detailed operation tracking
- **Component-specific levels** (Alphaseek: DEBUG, third-party: INFO) for clean output
- **Entry/exit logging** for all major operations
- **Parameter and result tracking** with sizes and counts
- **Timing information** for performance analysis
- **Detailed error context** for troubleshooting

See [Debug Logging Documentation](./DEBUG_LOGGING.md) for complete details.

## Related Documentation

- [Debug Logging Details](./DEBUG_LOGGING.md)
- [Logging Levels Example](./LOGGING_LEVELS_EXAMPLE.md)
- [Logging Implementation](./LOGGING_IMPLEMENTATION.md)
- [Configuration Management](./config.md)
- [CLI Documentation](./UNIFIED_COMMAND.md)
- [Troubleshooting Guide](../bugs/README.md)

## References

- [Python Logging Documentation](https://docs.python.org/3/library/logging.html)
- [Logging Cookbook](https://docs.python.org/3/howto/logging-cookbook.html)
- [RotatingFileHandler](https://docs.python.org/3/library/logging.handlers.html#rotatingfilehandler)
