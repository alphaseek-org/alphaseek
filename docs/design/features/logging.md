# Logging System (Alphaseek) – Design and Guidance

Consolidated overview of Alphaseek's logging subsystem: dual-output (console + file), rotation, configuration, CLI controls, and best practices.

## Overview

- Alphaseek logs to the console for user-facing messages and to a rotating file for in-depth debugging.
- Two independent output levels: console level and file level.
- Automatic log rotation and cleanup based on size and retention policies.
- Configured via TOML in the user config and overridable with environment variables.

## Architecture

Key components (examples):
- `AlphaseekLogger` — singleton logger used across the app.
- `RotatingFileHandler` — manages log rotation and cleanup.
- Console and file handlers with distinct formats and levels.

Files involved:
- Core: `alphaseek/logging_config.py` (setup and helpers)
- CLI: `alphaseek/cli.py` (log management commands)
- Config integration: `alphaseek/config.py` (loads and saves logging settings)

Directory layout (runtime):
```
~/.alphaseek/logs/
  ├── alphaseek.log        # current log
  ├── alphaseek.log.1      # rotated log
  ├── alphaseek.log.2
  └── ...
```

## Configuration

### TOML (config.toml)
In `~/.alphaseek/config.toml`, add a `[logging]` section:
```toml
[logging]
# Directory for log files
directory = "~/.alphaseek/logs"

# Console log level (DEBUG is verbose; default: WARNING)
level = "WARNING"

# File log level (DEBUG recommended for troubleshooting)
file_level = "DEBUG"

# Enable or disable file logging
enable_file_logging = true

# Maximum size of each log file in MB
max_size_mb = 10

# Number of backup log files to keep
backup_count = 5

# Retention period for log files (days)
retention_days = 30
```

### Environment Variables
Override config with environment variables:
```bash
# Log directory
export ALPHASEEK_LOG_DIR="~/.alphaseek/logs"

# Console log level
export ALPHASEEK_LOG_LEVEL="INFO"

# File log level
export ALPHASEEK_FILE_LOG_LEVEL="DEBUG"

# Enable/disable file logging
export ALPHASEEK_ENABLE_FILE_LOGGING="true"

# Max size per log file (MB)
export ALPHASEEK_LOG_MAX_SIZE_MB="20"

# Backup count
export ALPHASEEK_LOG_BACKUP_COUNT="10"

# Retention days
export ALPHASEEK_LOG_RETENTION_DAYS="60"
```

### CLI options (log management)
```bash
# Show recent log entries (default lines show)
alphaseek --show-logs
alphaseek --show-logs --log-lines 100

# Show log file locations
alphaseek --log-path

# Clean old log files
alphaseek --clean-logs
alphaseek --clean-logs --log-older-than 7
```

## Log Levels and Their Use

- DEBUG: extremely verbose; use during development or troubleshooting specific issues.
- INFO: general operational messages (e.g., session created, config loaded).
- WARNING: recoverable issues; not ideal but non-fatal.
- ERROR: operation failed; issues that need attention.
- CRITICAL: serious app-wide failures.

Console vs. File:
- Console shows concise levels (default WARNING) to focus on user-relevant events.
- File logs provide full diagnostics (DEBUG/INFO) for post-mortem debugging.

Component-specific defaults:
- Alphaseek modules: DEBUG in file logs for deep insights.
- Third-party libraries (e.g., httpx, OpenAI SDK): INFO to reduce noise.

## Rotation and Cleanup

- Rotation is triggered when a log file reaches the configured max size (default 10 MB).
- Backup files kept per `backup_count` (default 5).
- Retention policy removes older logs beyond `retention_days` (default 30).
- Manual cleanup via CLI: `alphaseek --clean-logs` and `alphaseek --clean-logs --log-older-than N`.

## Best Practices for Developers

- Log at meaningful levels and include contextual details (session IDs, IDs, counts).
- Do not log sensitive data (API keys, secrets).
- Use module-specific loggers to fine-tune verbosity (e.g., `logging.getLogger("alphaseek.session")`).
- Wrap external calls with try/except and log failures with tracebacks (exc_info).
- Keep file logs concise by using appropriate levels; prefer DEBUG selectively.

## Troubleshooting

- Logs not appearing in console or file?
  - Check `alphaseek --show-config` to ensure logging is enabled and configured.
  - Ensure the log directory exists and is writable (`~/.alphaseek/logs`).
- Log files grow too large?
  - Reduce `max_size_mb` or increase `retention_days`.
  - Run `alphaseek --clean-logs --log-older-than 7` regularly.
- Missing logs for a failure?
  - Enable verbose mode: `alphaseek -v` to capture DEBUG logs.
- Secrets accidentally logged?
  - Audit log statements; avoid logging API keys or tokens.

## Usage Snippet

```python
from pathlib import Path
from alphaseek.logging_config import setup_logging

# Typical programmatic setup (useful in tests or apps)
setup_logging(
    log_dir=Path("~/.alphaseek/logs"),
    log_level="INFO",
    file_log_level="DEBUG",
    enable_file_logging=True,
    max_bytes=10 * 1024 * 1024,  # 10 MB
    backup_count=5,
)
```

## Verification

- Import and initialize logging without errors:
  ```bash
  python -c "from alphaseek.logging_config import setup_logging; setup_logging()"  # OK
  ```
- CLI shows logging commands in help: `alphaseek --show-logs`, `alphaseek --log-path`, `alphaseek --clean-logs`.
- Config includes logging block and environment variables reflect expectations.

## References

- Logging Overview and Practical Examples (see LOGGING_IMPLEMENTATION.md and DEBUG_LOGGING.md for deeper dives).
- Python Logging Documentation: https://docs.python.org/3/library/logging.html
