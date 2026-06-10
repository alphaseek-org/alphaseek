# Setup CLI Implementation

**Module:** `alphaseek/setup_cli.py`  
**Purpose:** Interactive command-line setup wizard for configuring Alphaseek  
**Invoked via:** `alphaseek --setup`

## Overview

The setup CLI provides a menu-driven interface for configuring Alphaseek. It uses the [questionary](https://github.com/tmbo/questionary) library for interactive prompts.

## Architecture

```mermaid
flowchart TD
    A[run_setup] --> B[Config.load]
    B --> C{config_exists?}
    
    C -->|No| D[Sequential Setup]
    C -->|Yes| E[show_settings_menu]
    
    D --> F["for step_id in SETUP_STEPS:<br/>run_step(config, step_id)"]
    F --> G[save_full_config]
    
    E --> H{user selection}
    H -->|"exit" / None| I[return config<br/>without saving]
    H -->|step_id| J[run_step]
    H -->|"save"| G
    
    J --> E
    
    G --> K[print_summary]
    K --> L[return config]
```

## User Flows

### First-Time Setup (No Config Exists)

Runs all 8 steps sequentially:

```
Provider → API Key → Model → Storage → Functions → Filesystem → GitHub → Runtime → Save
```

### Existing Configuration

Shows an interactive settings menu with loop:

```
┌──────────────────────────────────────────────────────────────┐
│                    Settings Menu (loop)                      │
│                                                              │
│  1. User selects a setting → run_step() → back to menu       │
│  2. User selects "Save and Exit" → break loop → save config  │
│  3. User selects "Exit without saving" → return immediately  │
└──────────────────────────────────────────────────────────────┘
```

**Menu Display:**

```
================================================================================
                            🪵 ALPHASEEK SETUP
================================================================================

                         Current Configuration
--------------------------------------------------------------------------------

  Provider:          openai
  Model:             gpt-4
  API Key:           ***
  Built-in Functions:Enabled
  Filesystem Mode:   Read/Write
  Runtime Mode:      local
  Agent Name:        alphaseek-agent

--------------------------------------------------------------------------------

? Select a setting to configure (Enter to edit):
❯   LLM Provider         (openai)
    API Key              (***)
    Model                (gpt-4)
    API Key Storage      (configured)
    Built-in Functions   (enabled)
    Filesystem Mode      (read/write)
    GitHub Bridge        (not configured)
    Runtime Mode         (local/alphaseek-agent)
   ──────────────────────────────────────────
    💾 Save and Exit
    ❌ Exit without saving
```

**User Actions:**
- **Enter on setting**: Edit that setting, returns to menu after completion
- **Enter on "Save and Exit"**: Saves config to `~/.alphaseek/config.toml`, shows summary
- **Enter on "Exit without saving"**: Returns without saving changes
- **Esc/Ctrl+C**: Exits without saving

## Configuration Steps

| Step ID | Display Name | Description |
|---------|--------------|-------------|
| `provider` | LLM Provider | Select OpenAI, Kimi, or Custom provider |
| `api_key` | API Key | Enter API key (masked input) |
| `model` | Model | Select model from provider's available models |
| `storage` | API Key Storage | Choose keyring, config file, or env var |
| `functions` | Built-in Functions | Enable/disable AI function calling |
| `filesystem` | Filesystem Mode | Read-only or Read/Write access |
| `github` | GitHub Bridge | Configure GitHub issue monitoring |
| `runtime` | Runtime Mode | Local or Flame (distributed) mode |

## Key Functions

### `run_setup(config: Config | None = None) -> Config`

Main entry point. Orchestrates the setup flow:

1. Load config (or use provided)
2. Check if config file exists
3. If exists: show menu loop, edit individual settings
4. If not exists: run all steps sequentially
5. Save config and show summary

### `show_settings_menu(config: Config) -> str | None`

Displays the interactive settings menu for existing configurations.

**Returns:**
- `step_id` (str): User selected a setting to configure
- `"save"`: User chose to save and exit
- `"exit"`: User chose to exit without saving
- `None`: User pressed Esc/Ctrl+C

### `run_step(config: Config, step_id: str, existing_github: dict | None = None) -> dict | None`

Executes a single configuration step. Modifies `config` in-place.

**Returns:**
- `None`: Step completed normally or was cancelled
- `dict`: GitHub bridge config (only when `step_id == "github"` and user enabled it)

### `save_full_config(config: Config, api_key: str | None, github_config: dict | None)`

Saves complete configuration to `~/.alphaseek/config.toml`.

**Security:** Sets file permissions to `0o600` (owner read/write only).

### `collect_github_bridge_config(existing: dict | None = None) -> dict`

Sub-wizard for GitHub Bridge. Runs 4 sub-steps:
1. Repository URL (with validation)
2. GitHub Personal Access Token
3. Bot username
4. Check interval

### Helper Functions

| Function | Purpose |
|----------|---------|
| `config_exists()` | Check if `~/.alphaseek/config.toml` exists |
| `print_step_header(title)` | Display step header with title |
| `print_menu_header()` | Display menu header |
| `print_current_config(config)` | Display current config values |
| `print_summary(config, github_config)` | Display final summary |
| `get_current_value_display(config, step_id)` | Get display string for a setting |
| `clear_screen()` | Clear terminal screen |
| `get_terminal_size()` | Get terminal dimensions |

## TOML Structure

The saved configuration follows this structure:

```toml
[session]
data_dir = "~/.alphaseek/sessions"
format = "json"
max_sessions = 100
auto_save = true
retention_days = 30

[agent]
provider = "openai"
model = "gpt-4"
api_key = "sk-..."  # Only if stored in config
temperature = 0.7
max_tokens = 2000
system_prompt = "..."

[ui]
theme = "dark"
show_token_count = true

[skills]
enabled = true
discovery_paths = ["./skills"]
max_skill_size = 100
load_timeout = 30

[logging]
directory = "~/.alphaseek/logs"
level = "WARNING"
file_level = "DEBUG"
enable_file_logging = true
max_size_mb = 10
backup_count = 5
retention_days = 30

[functions]
enabled = true

[functions.filesystem]
read_only = false
base_path = "."
allowed_paths = ["."]

[functions.http]
allowed_domains = ["*"]
timeout = 30

[bridge]
enabled = false
check_interval = 300
data_dir = "~/.alphaseek/bridges"

[bridge.github]  # Only if GitHub Bridge enabled
name = "github-bridge"
repo_url = "https://github.com/user/repo"
github_token = "ghp_..."
github_username = "bot-user"
check_interval = 300

[runtime]
mode = "local"
name = "alphaseek-agent"
```

## Styling

Custom questionary style:

```python
STYLE = Style([
    ("qmark", "fg:cyan bold"),
    ("question", "fg:white bold"),
    ("answer", "fg:green bold"),
    ("pointer", "fg:cyan bold"),
    ("highlighted", "fg:cyan bold"),
    ("selected", "fg:green"),
])
```

## Dependencies

- `questionary`: Interactive prompts
- `tomli_w`: TOML writing
- `alphaseek.config.Config`: Configuration management
- `alphaseek.providers.factory.get_default_models`: Model lists per provider

## Usage

```bash
# Run setup wizard
alphaseek --setup
```

```python
# Programmatic usage
from alphaseek.setup_cli import run_setup
from alphaseek.config import Config

config = Config.load()
updated_config = run_setup(config)
```

## Error Handling

- **Ctrl+C / Esc**: Gracefully exits without saving
- **Keyring failures**: Falls back to config file storage
- **Invalid GitHub URL**: Validation error with retry prompt

## File Locations

| File | Purpose |
|------|---------|
| `~/.alphaseek/config.toml` | Main configuration file |
| `~/.alphaseek/sessions/` | Session storage directory |
| `~/.alphaseek/logs/` | Log files directory |
| `~/.alphaseek/bridges/` | Bridge data directory |
