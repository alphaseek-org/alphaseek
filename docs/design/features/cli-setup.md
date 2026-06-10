# CLI & Setup: Alphaseek Command Reference

Single source of truth for CLI commands, setup wizard, and configuration.

## Complete CLI Command Reference

### Bridge Selection
| Argument | Description |
|----------|-------------|
| `--bridge {cli,feishu}` | Bridge to use: `cli` (default, daily publishing daemon), `feishu` (Feishu chat) |

### Configuration
| Argument | Description |
|----------|-------------|
| `--setup` | Interactive setup wizard |
| `--show-config` | Show current config as JSON |
| `--validate-api-key` | Validate API key configuration |

### Session Management
| Argument | Description |
|----------|-------------|
| `--session ID` | Session ID for export commands |
| `--list-sessions` | List all sessions |
| `--show-session ID` | Show session details and messages |
| `--clean-sessions` | Delete old sessions |
| `--older-than DAYS` | Age threshold for `--clean-sessions` |
| `--export` | Export session to JSON |
| `--output FILE` | Output file for `--export` |

### Provider and Model
| Argument | Description |
|----------|-------------|
| `--provider {openai,kimi,anthropic,custom}` | LLM provider |
| `--list-models` | List available models |

### Skills Management
| Argument | Description |
|----------|-------------|
| `--list-skills` | List discovered skills |
| `--show-skill ID` | Show skill info |
| `--skills-enabled-only` | Only show enabled skills |

### Team Management
| Argument | Description |
|----------|-------------|
| `--list-roles` | List discovered roles |
| `--list-members` | List team members |
| `--show-role ROLE` | Show role specification |
| `--show-member MEMBER` | Show member introduction |

### Logging
| Argument | Description |
|----------|-------------|
| `--show-logs` | Display recent log entries |
| `--log-lines N` | Lines to show (default: 50) |
| `--log-path` | Show log file locations |
| `--clean-logs` | Remove old log files |
| `--log-older-than DAYS` | Age threshold for `--clean-logs` |
| `-v, --verbose` | Verbose logging (DEBUG level) |

### Bridge Management
| Argument | Description |
|----------|-------------|
| `--daemon` | Run bridge as daemon |
| `--stop-bridge` | Stop bridge daemon |
| `--show-bridge-status` | Show bridge daemon status |
| `--list-bridges` | List configured bridges |
| `--clean-bridge-app` | Remove Flame application used by bridges |
  - Display the current configuration (provider, model, storage, features).
- alphaseek --validate-api-key
  - Validate that the configured API key(s) are usable for the selected provider(s).
- alphaseek --setup
  - Launch the interactive setup wizard for provider, API key, model, storage, and features.
- alphaseek --list-models [--provider <provider>]
  - List available models for the configured provider or a supplied provider.
- alphaseek --provider <provider>
  - Run the daily publishing daemon with a specific provider.
- alphaseek --help / -h
  - Show help/usage information.
- alphaseek --log-path
  - Show path to log files.
- alphaseek --show-logs [--log-lines N]
  - Display recent log lines.
- alphaseek --verbose / -v
  - Enable verbose logging.

### Example Workflows
- Daily AI industry analysis publishing with the default provider:
  - alphaseek

- Run daily publishing with a specific provider:
  - alphaseek --provider kimi

- List models for the current provider:
  - alphaseek --list-models

- Run full interactive setup:
  - alphaseek --setup

- Persist a session to a JSON file:
  - alphaseek --export --session abc123 --output backup.json

- Show current config:
  - alphaseek --show-config

## Setup Wizard (`alphaseek --setup`)

Keyboard-driven setup with provider and runtime settings:

1. **Provider** - OpenAI, Kimi/Moonshot, or Custom (OpenAI-compatible)
2. **API Key** - Securely enter and mask your key
3. **Model** - Select from available models (multi-select for custom)
4. **Storage** - API key storage (Keyring, Config file, Environment)
5. **Functions** - Enable/disable built-in functions
6. **Filesystem** - Read-only or Read/Write access
7. **Runtime** - Agent name for Flame identification

### Navigation
- **Arrow keys** - Navigate options
- **Enter** - Confirm selection
- **Space** - Toggle (in checkbox mode)
- **Ctrl+C** - Cancel without saving

## Configuration

**Location:** `~/.alphaseek/config.toml`

### Example Configuration

```toml
[agent]
provider = "openai"
model = "gpt-4"
temperature = 0.7
max_tokens = 2000

[functions]
enabled = true

[functions.filesystem]
base_path = "~/"
read_only = false
allowed_paths = ["~/"]

[functions.http]
timeout = 30
allowed_domains = []

[skills]
enabled = true
discovery_paths = ["./skills"]

[logging]
level = "WARNING"
file_level = "DEBUG"
```

---

**Last Updated:** 2026-02-13
