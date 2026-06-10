# Logging Levels Example

This document demonstrates the component-specific logging behavior in Alphaseek.

## Configuration

By default, Alphaseek uses **component-specific log levels**:

- **Alphaseek modules** (`alphaseek.*`): `DEBUG` level
- **Third-party libraries** (everything else): `INFO` level

This reduces noise from third-party libraries while maintaining detailed logs for Alphaseek's own code.

## Example Output

### Console Output (with `-v` flag)

```
INFO: Alphaseek logging initialized - Console: DEBUG, File: DEBUG
INFO: Alphaseek modules: DEBUG, Third-party modules: INFO
INFO: Logs directory: /home/user/.alphaseek/logs
DEBUG: Loading configuration from /home/user/.alphaseek/config.toml
DEBUG: Creating new session with ID: abc123def456
INFO: Session created successfully
DEBUG: Initializing OpenAI provider
INFO: Connected to OpenAI API
DEBUG: Sending message to LLM (tokens: 150)
INFO: Received response from LLM
DEBUG: Saving session to disk
```

Note: Third-party DEBUG messages (like from `httpx`, `openai`, etc.) are filtered out.

### File Log Output

```
2026-02-01 21:23:39,847 - alphaseek.logging_config - INFO - [logging_config.py:120] - Alphaseek logging initialized - Console: DEBUG, File: DEBUG
2026-02-01 21:23:39,848 - alphaseek.logging_config - INFO - [logging_config.py:121] - Alphaseek modules: DEBUG, Third-party modules: INFO
2026-02-01 21:23:39,848 - alphaseek.config - DEBUG - [config.py:85] - Loading configuration from /home/user/.alphaseek/config.toml
2026-02-01 21:23:40,125 - alphaseek.session - DEBUG - [session.py:142] - Creating new session with ID: abc123def456
2026-02-01 21:23:40,126 - alphaseek.session - INFO - [session.py:145] - Session created successfully
2026-02-01 21:23:40,234 - alphaseek.providers.openai - DEBUG - [openai_provider.py:45] - Initializing OpenAI provider
2026-02-01 21:23:40,456 - alphaseek.providers.openai - INFO - [openai_provider.py:78] - Connected to OpenAI API
2026-02-01 21:23:40,457 - alphaseek.agent - DEBUG - [agent.py:89] - Sending message to LLM (tokens: 150)
2026-02-01 21:23:41,234 - httpx - INFO - [_client.py:1234] - HTTP Request: POST https://api.openai.com/v1/chat/completions
2026-02-01 21:23:42,123 - alphaseek.agent - INFO - [agent.py:95] - Received response from LLM
2026-02-01 21:23:42,234 - alphaseek.storage - DEBUG - [storage.py:156] - Saving session to disk
```

Notice:
- **Alphaseek modules**: All DEBUG messages appear
- **Third-party libraries** (like `httpx`): Only INFO and above appear
- No DEBUG messages from `httpx`, `openai`, or other dependencies

## Comparison: Before vs After

### Before (All Components at DEBUG)

```
DEBUG: httpx._client - HTTP Request: GET https://...
DEBUG: httpx._client - Response received: 200
DEBUG: openai._base_client - Retrying request...
DEBUG: openai._streaming - Streaming response...
DEBUG: alphaseek.config - Loading configuration...
DEBUG: urllib3.connectionpool - Starting new HTTPS connection...
DEBUG: charset_normalizer.md - Encoding detection...
```

**Problem**: Too much noise from third-party libraries makes it hard to find Alphaseek-specific issues.

### After (Component-Specific Levels)

```
DEBUG: alphaseek.config - Loading configuration...
DEBUG: alphaseek.session - Creating new session...
DEBUG: alphaseek.agent - Sending message to LLM...
INFO: httpx - HTTP Request: POST https://...
INFO: openai - Connected to API
DEBUG: alphaseek.storage - Saving session...
```

**Benefit**: Clean, focused logs showing Alphaseek's behavior without third-party noise.

## Customizing Specific Modules

If you need more control, you can adjust specific module levels:

```python
import logging
from alphaseek.logging_config import setup_logging

# Set up logging
setup_logging(verbose=True)

# Quiet noisy libraries
logging.getLogger("httpx").setLevel(logging.WARNING)
logging.getLogger("openai").setLevel(logging.WARNING)
logging.getLogger("urllib3").setLevel(logging.ERROR)

# Make specific Alphaseek module more verbose (already DEBUG by default)
logging.getLogger("alphaseek.agent").setLevel(logging.DEBUG)

# Or make a Alphaseek module less verbose
logging.getLogger("alphaseek.storage").setLevel(logging.INFO)
```

## Environment Variables

Control logging behavior without code changes:

```bash
# Enable verbose console output
export ALPHASEEK_LOG_LEVEL=DEBUG

# Set file log level
export ALPHASEEK_FILE_LOG_LEVEL=DEBUG

# Disable file logging if too verbose
export ALPHASEEK_ENABLE_FILE_LOGGING=false
```

## Use Cases

### Development

```bash
# Maximum verbosity for debugging
alphaseek -v
```

All Alphaseek DEBUG messages appear, third-party INFO and above.

### Production

```bash
# Default settings
alphaseek
```

Console shows WARNING and above, file logs everything (Alphaseek DEBUG, third-party INFO).

### Debugging Specific Issue

```python
import logging

# Focus on storage issues
logging.getLogger("alphaseek.storage").setLevel(logging.DEBUG)
logging.getLogger("alphaseek.session").setLevel(logging.DEBUG)

# Quiet everything else
logging.getLogger("alphaseek.agent").setLevel(logging.INFO)
logging.getLogger("alphaseek.config").setLevel(logging.INFO)
```

## Benefits

1. **Reduced Noise**: No DEBUG spam from `httpx`, `openai`, `urllib3`, etc.
2. **Focused Debugging**: See only Alphaseek's detailed behavior
3. **Better Performance**: Less log processing overhead
4. **Cleaner Logs**: Easier to read and analyze
5. **Flexible**: Can still enable third-party DEBUG when needed

## Implementation

The logging system automatically configures levels in `logging_config.py`:

```python
# Root logger: INFO (catches third-party libraries)
root_logger.setLevel(logging.INFO)

# Alphaseek logger: DEBUG (detailed logging for our code)
alphaseek_logger = logging.getLogger("alphaseek")
alphaseek_logger.setLevel(logging.DEBUG)
```

This ensures:
- Any logger starting with `alphaseek.*` logs at DEBUG
- All other loggers log at INFO or above
- Handler levels (console/file) further filter output
