# Unified Command Interface

The `alphaseek` command is now the single entry point for all functionality.

## What Changed

### Before (Old Way)
```bash
# Different commands for different operations
python main.py                      # Start chat
python -m alphaseek.cli --setup      # Setup
python -m alphaseek.cli --list-sessions  # List sessions
```

### After (New Way)
```bash
# Single unified command
alphaseek                     # Start chat
alphaseek --setup            # Setup
alphaseek --list-sessions    # List sessions
```

## Complete Command Reference

### Starting Chat

```bash
# Start chat (resume last session)
alphaseek

# Start new session
alphaseek --new

# Resume specific session
alphaseek --session <session-id>

# Use specific provider
alphaseek --provider deepseek --model deepseek-chat
```

### Configuration

```bash
# Interactive setup wizard
alphaseek --setup

# Show current configuration
alphaseek --show-config

# Validate API key
alphaseek --validate-api-key
```

### Session Management

```bash
# List all sessions
alphaseek --list-sessions

# Clean up old sessions
alphaseek --clean-sessions
alphaseek --clean-sessions --older-than 7

# Export session
alphaseek --export --session <id> --output chat.json
```

### Provider and Model

```bash
# List available models
alphaseek --list-models
alphaseek --list-models --provider deepseek

# Start with specific provider
alphaseek --provider kimi --model moonshot-v1-32k
```

### Options

```bash
# Enable verbose logging
alphaseek -v
alphaseek --verbose

# Get help
alphaseek --help
alphaseek -h
```

## Installation

After running `uv sync`, the `alphaseek` command is automatically available:

```bash
# Install dependencies
uv sync

# Verify installation
alphaseek --help

# Or run with uv
uv run alphaseek
```

## Examples

### First Time Setup
```bash
# Run setup wizard
alphaseek --setup

# Follow prompts to:
# 1. Select provider (OpenAI, Kimi, DeepSeek, etc.)
# 2. Enter API key
# 3. Choose model
# 4. Select storage (keyring, config, or env var)
```

### Daily Usage
```bash
# Just start chatting
alphaseek

# Your last session is automatically resumed
# Type your messages and press Enter
# Press Ctrl+C to quit (session is auto-saved)
```

### Using Different Providers
```bash
# Use DeepSeek for coding
alphaseek --provider deepseek --model deepseek-coder

# Use Kimi for Chinese content
alphaseek --provider kimi --model moonshot-v1-32k

# Use OpenAI (default)
alphaseek
```

### Managing Sessions
```bash
# See all your conversations
alphaseek --list-sessions

# Resume an old conversation
alphaseek --session abc123...

# Start fresh
alphaseek --new

# Clean up old sessions
alphaseek --clean-sessions --older-than 30
```

## Backward Compatibility

The old `main.py` still works but shows a deprecation notice:

```bash
python main.py
# Shows: "Note: 'python main.py' is deprecated. Use 'alphaseek' command instead."
# Then runs normally
```

## Help Output

```bash
$ alphaseek --help

usage: alphaseek [-h] [--setup] [--show-config] [--validate-api-key]
                [--session ID] [--new] [--list-sessions] [--clean-sessions]
                [--older-than DAYS] [--export] [--output FILE]
                [--provider {openai,kimi,deepseek,anthropic,custom}]
                [--model MODEL] [--list-models] [-v]

Alphaseek - An open AI Assistant with multi-provider support and session persistence

options:
  -h, --help            show this help message and exit
  -v, --verbose         Enable verbose logging

configuration:
  --setup               Interactive setup wizard for provider, API key, and model
  --show-config         Show current configuration
  --validate-api-key    Validate API key configuration

session management:
  --session ID          Resume a specific session by ID
  --new                 Start a new session (don't resume last session)
  --list-sessions       List all saved sessions with provider info
  --clean-sessions      Delete old sessions based on retention policy
  --older-than DAYS     Used with --clean-sessions to specify age threshold
  --export              Export a session to JSON file (requires --session and --output)
  --output FILE         Output file path for --export

provider and model:
  --provider {openai,kimi,deepseek,anthropic,custom}
                        LLM provider to use (openai, kimi, deepseek, custom)
  --model MODEL         Model name to use
  --list-models         List available models for the configured provider

Examples:
  alphaseek                          Start chat (resume last session)
  alphaseek --new                    Start new chat session
  alphaseek --setup                  Configure provider and API key
  alphaseek --list-sessions          List all saved sessions
  alphaseek --provider deepseek      Use DeepSeek provider

For more information, visit: https://github.com/yourorg/alphaseek
```

## Benefits

1. **Simpler**: One command to remember
2. **Consistent**: Same command for all operations
3. **Discoverable**: `alphaseek --help` shows all options
4. **Professional**: Standard CLI tool behavior
5. **Flexible**: Still supports all previous functionality

## Migration Guide

### Update Your Scripts

```bash
# Old
python main.py --provider kimi
python -m alphaseek.cli --list-sessions

# New
alphaseek --provider kimi
alphaseek --list-sessions
```

### Update Your Aliases

```bash
# Old .bashrc/.zshrc
alias fw="python main.py"

# New .bashrc/.zshrc
alias fw="alphaseek"
```

### Update Your Documentation

Replace all instances of:
- `python main.py` → `alphaseek`
- `python -m alphaseek.cli` → `alphaseek`

---

**Status**: ✅ Fully implemented  
**Version**: 0.1.0+  
**Breaking**: No (backward compatible)
