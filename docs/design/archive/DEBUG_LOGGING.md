# Debug Logging Improvements

> **Date:** 2026-02-01  
> **Component:** Core Logging  
> **Status:** Completed

## Overview

Added comprehensive debug logging throughout Alphaseek's core modules to significantly improve debuggability. With the component-specific logging system (Alphaseek: DEBUG, third-party: INFO), these debug messages provide detailed insights into the application's behavior without noise from dependencies.

## Changes Made

### Session Management (`session.py`)

**SessionManager Initialization:**
- Log when SessionManager is initialized
- Show data directory being used

**Session Creation:**
- Log session creation with title and ID
- Show provider configuration being used
- Track session object creation

**Session Loading:**
- Log session load attempts
- Show session details (title, message count) when loaded successfully
- Warn when session not found

**Session Saving:**
- Detailed save operation logging
- Show debouncing decisions with timing details
- Log force saves vs debounced saves
- Track callback invocations

**Session Deletion:**
- Log deletion attempts
- Confirm successful deletions
- Warn on failures
- Track current session reference cleanup

**Session Listing:**
- Log when sessions are being listed
- Show count of sessions found

**Cleanup Operations:**
- Detailed cleanup logging with retention policy parameters
- Show cutoff dates and filtering logic
- Log each session marked for deletion with reason
- Track bytes freed and sessions deleted

### Storage Backend (`storage.py`)

**JSONStorageBackend Initialization:**
- Log storage backend initialization
- Show data directory creation or existence
- Track permission setting

**Session Saving:**
- Log session save operations with ID
- Track directory creation
- Show metadata and messages being written
- Log file sizes

**Atomic Writes:**
- Detailed atomic write operations
- Show temp file creation and size
- Track atomic rename operations
- Log cleanup on errors

**Session Loading:**
- Log load attempts with session ID
- Track file reading operations
- Show session metadata and message counts
- Distinguish between missing files and corruption errors
- Show detailed error types (JSON decode, validation, unexpected)

**Session Deletion:**
- Log deletion attempts
- Track directory removal
- Show success/failure

### Agent Management (`agent.py`)

**AgentManager Initialization:**
- Log agent manager initialization
- Show session context if provided
- Track message count in existing sessions

**Provider Initialization:**
- Detailed provider initialization logging
- API key validation tracking
- Show provider and model selection logic
- Log whether using session or config provider settings
- Track provider creation

**System Prompt Building:**
- Log system prompt construction
- Track skill loading and injection
- Show active vs disabled skills
- Log prompt length and skill count

**Message Sending:**
- Comprehensive message flow logging
- Track message addition to session
- Show conversation history size
- Log provider API calls with message counts
- Track response reception with lengths
- Show session state updates

### Configuration Management (`config.py`)

**Configuration Loading:**
- Detailed config load process
- Track file existence and parsing
- Show TOML data keys being processed
- Log environment variable overrides
- Track keyring access attempts
- Show final provider/model configuration

**Configuration Saving:**
- Log save operations with paths
- Track directory creation
- Show file sizes written
- Log permission setting

## Debug Log Categories

### Level: DEBUG
All Alphaseek modules log these detailed operations at DEBUG level:

1. **Initialization**: Component setup and configuration
2. **Operations**: Core functionality execution
3. **Data Flow**: Data moving through the system
4. **State Changes**: Session state, current session changes
5. **File Operations**: Reading, writing, atomic operations
6. **Provider Calls**: LLM API interactions
7. **Validation**: API key, data validation

### Level: INFO
Significant events that represent completion of major operations:

1. **Session Created/Loaded**
2. **Provider Initialized**
3. **Configuration Loaded/Saved**
4. **Cleanup Completed**

### Level: WARNING
Unexpected but recoverable situations:

1. **Session Not Found**
2. **Permission Setting Failed**
3. **Keyring Access Failed**
4. **Config Load Partial Failure**

### Level: ERROR
Failures that prevent operations:

1. **Session Save Failure**
2. **Provider Initialization Failure**
3. **API Key Invalid**
4. **File Corruption**

## Usage Examples

### Debugging Session Issues

```bash
# Run with verbose logging
alphaseek -v

# Check logs for session operations
alphaseek --show-logs | grep -i "session"
```

**Example Debug Output:**
```
DEBUG: Loading configuration from ~/.alphaseek/config.toml
DEBUG: Config file exists: ~/.alphaseek/config.toml
INFO: Configuration loaded (provider: openai, model: gpt-4)
DEBUG: Initializing SessionManager
DEBUG: SessionManager initialized with data_dir: ~/.alphaseek/sessions
DEBUG: Getting last session
DEBUG: Listing all sessions
DEBUG: Found 5 session(s)
DEBUG: Loading most recent session: abc123def456
DEBUG: Loading session abc123def456 from storage
DEBUG: Reading session metadata from: ~/.alphaseek/sessions/abc123def456/session.json
DEBUG: Session metadata loaded (title: 'My Conversation')
DEBUG: Reading messages from: ~/.alphaseek/sessions/abc123def456/messages.json
DEBUG: Loaded 15 message(s)
INFO: Loaded session: abc123def456 (title: 'My Conversation', messages: 15)
```

### Debugging Provider Issues

```bash
alphaseek -v 2>&1 | grep -E "(provider|api|model)"
```

**Example Debug Output:**
```
DEBUG: Initializing AgentManager
DEBUG: Using existing session: abc123def456 (messages=15)
DEBUG: Initializing LLM provider
DEBUG: API key validation passed
DEBUG: Using provider config from session
DEBUG: Session provider: openai, model: gpt-4
DEBUG: Creating provider instance: openai
INFO: Initialized openai provider with model gpt-4
DEBUG: Sending message (length: 42 chars)
DEBUG: Adding user message to session: abc123def456
DEBUG: Building system prompt
DEBUG: Using system prompt from session
DEBUG: No skill manager, using base prompt
DEBUG: Adding system prompt (234 chars)
DEBUG: Adding 15 message(s) from history
DEBUG: Sending 17 total message(s) to provider
DEBUG: Provider: openai, Model: gpt-4
DEBUG: Received response (length: 156 chars)
DEBUG: Adding assistant response to session
INFO: Message sent and response received successfully
```

### Debugging Save Issues

```bash
alphaseek -v 2>&1 | grep -i "sav"
```

**Example Debug Output:**
```
DEBUG: Saving session: abc123def456 (force=True, messages=16)
DEBUG: Saving session abc123def456 to storage
DEBUG: Writing session metadata to: ~/.alphaseek/sessions/abc123def456/session.json
DEBUG: Atomic write to session.json via temp file session.tmp
DEBUG: Wrote 423 bytes to temp file
DEBUG: Atomic rename complete: session.tmp -> session.json
DEBUG: Writing 16 messages to: ~/.alphaseek/sessions/abc123def456/messages.json
DEBUG: Atomic write to messages.json via temp file messages.tmp
DEBUG: Wrote 3245 bytes to temp file
DEBUG: Atomic rename complete: messages.tmp -> messages.json
DEBUG: Saved session abc123def456 successfully (messages=16)
DEBUG: Saved session: abc123def456 successfully
```

### Debugging Cleanup Operations

```bash
alphaseek --clean-sessions --older-than 7 -v 2>&1 | grep -E "(clean|delet)"
```

**Example Debug Output:**
```
DEBUG: Cleaning up sessions (older_than=7 days, keep_latest=100)
DEBUG: Listing all sessions
DEBUG: Found 25 session(s)
DEBUG: Total sessions before cleanup: 25
DEBUG: Cutoff date: 2026-01-25 10:30:00
DEBUG: Session xyz789 marked for deletion (updated: 2026-01-20)
DEBUG: Session abc456 marked for deletion (updated: 2026-01-18)
DEBUG: Found 2 session(s) older than 7 days
DEBUG: Deleting 2 session(s)
DEBUG: Deleting session: xyz789
INFO: Successfully deleted session: xyz789
DEBUG: Deleting session: abc456
INFO: Successfully deleted session: abc456
INFO: Cleaned up 2 sessions, freed 45.2 KB
```

## Benefits

### For Users

1. **Better Troubleshooting**: Detailed logs help diagnose issues
2. **Support Assistance**: Can share relevant logs when reporting bugs
3. **Performance Insights**: See where time is spent
4. **Behavior Understanding**: Understand what Alphaseek is doing

### For Developers

1. **Faster Debugging**: Quickly identify where issues occur
2. **Development Velocity**: See code execution in real-time
3. **Issue Investigation**: Trace problems through the call stack
4. **Performance Optimization**: Identify bottlenecks

### Clean Output

With component-specific logging (Alphaseek: DEBUG, third-party: INFO):
- All Alphaseek operations logged in detail
- No noise from httpx, openai, urllib3, etc.
- Clean, focused log files
- Easy to grep and analyze

## Testing

Test the debug logging:

```bash
# 1. Test session operations
alphaseek -v --new
# Enter a message and check logs
alphaseek --show-logs

# 2. Test session loading
alphaseek -v --session <session-id>
alphaseek --show-logs

# 3. Test cleanup
alphaseek -v --clean-sessions --older-than 0
alphaseek --show-logs

# 4. Test list operations
alphaseek -v --list-sessions

# 5. Check log file directly
tail -f ~/.alphaseek/logs/alphaseek.log
```

## Performance Impact

The debug logging has minimal performance impact:

1. **String Formatting**: Only evaluated when DEBUG level is enabled
2. **I/O Buffering**: Log writes are buffered by Python's logging
3. **Conditional Execution**: Debug statements skipped when log level is INFO or higher
4. **File Rotation**: Automatic rotation prevents unlimited growth

**Recommendations:**
- **Development**: Enable DEBUG (-v flag)
- **Production**: Use default WARNING for console, DEBUG for file
- **Troubleshooting**: Temporarily enable verbose mode

## Best Practices

### Adding New Debug Logs

1. **Entry Points**: Log at function entry with parameters
2. **Exit Points**: Log return values or completion
3. **State Changes**: Log when state changes (session, config)
4. **External Calls**: Log before/after provider or storage calls
5. **Error Paths**: Log detailed error information with context
6. **Timing**: Log timing for performance-critical operations

### Log Message Format

```python
# Good: Descriptive with context
logger.debug(f"Loading session {session_id} from storage")
logger.debug(f"Saved session {session.id} successfully (messages={len(session.messages)})")

# Bad: Too vague
logger.debug("Loading session")
logger.debug("Save complete")

# Good: Include measurements
logger.debug(f"Sending {len(messages)} total message(s) to provider")
logger.debug(f"Received response (length: {len(response)} chars)")

# Good: Show decisions
logger.debug(f"Save debounced, skipping (time since last: {time_since:.2f}s < {interval}s)")
logger.debug(f"Session has {len(active_skills)} active skill(s)")
```

## Related Documentation

- [Logging System Design](./logging.md)
- [Logging Levels Example](./LOGGING_LEVELS_EXAMPLE.md)
- [Logging Implementation](./LOGGING_IMPLEMENTATION.md)

## Future Enhancements

1. **Structured Logging**: Add JSON output for log aggregation
2. **Trace IDs**: Add request IDs to trace operations across components
3. **Performance Metrics**: Add timing decorators for critical paths
4. **Log Sampling**: Sample high-frequency logs in production
5. **Context Managers**: Use context managers for operation logging
