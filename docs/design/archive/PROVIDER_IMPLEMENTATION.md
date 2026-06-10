# Multi-Provider Implementation Summary

This document summarizes the multi-provider support implementation for Alphaseek, based on the updated design specification.

## Overview

Alphaseek now supports multiple LLM providers through a clean abstraction layer, allowing users to choose between different AI services while maintaining a consistent interface.

## Supported Providers

### 1. OpenAI
- **Models**: GPT-4, GPT-4 Turbo, GPT-3.5 Turbo
- **API**: Official OpenAI API
- **Base URL**: `https://api.openai.com/v1`
- **Env Var**: `OPENAI_API_KEY`

### 2. Kimi (Moonshot AI)
- **Models**: moonshot-v1-8k, moonshot-v1-32k, moonshot-v1-128k
- **API**: OpenAI-compatible API
- **Base URL**: `https://api.moonshot.cn/v1`
- **Env Var**: `KIMI_API_KEY`

### 3. DeepSeek
- **Models**: deepseek-chat, deepseek-coder
- **API**: OpenAI-compatible API
- **Base URL**: `https://api.deepseek.com/v1`
- **Env Var**: `DEEPSEEK_API_KEY`

### 4. Custom (OpenAI-compatible)
- **Models**: User-defined
- **API**: Any OpenAI-compatible API (e.g., Ollama, vLLM)
- **Base URL**: User-configured
- **Env Var**: `ALPHASEEK_API_KEY`

### 5. Anthropic (Future)
- **Models**: Claude 3 Opus, Sonnet, Haiku
- **Status**: Planned for future release

## Architecture

### Provider Abstraction Layer

```
alphaseek/providers/
├── __init__.py          # Package exports
├── base.py              # BaseProvider abstract class
├── factory.py           # Provider factory and utilities
├── openai_provider.py   # OpenAI implementation
├── kimi.py              # Kimi/Moonshot AI implementation
├── deepseek.py          # DeepSeek implementation
└── custom.py            # Custom provider implementation
```

### Key Components

#### 1. BaseProvider (Abstract)
```python
class BaseProvider(ABC):
    def send_message(self, messages: list[Message]) -> str
    def validate_api_key(self) -> bool
    def list_models(self) -> list[str]
```

#### 2. ProviderConfig (Data Model)
```python
@dataclass
class ProviderConfig:
    provider: Literal["openai", "kimi", "anthropic", "custom"]
    model: str
    api_key: str | None
    base_url: str | None
    temperature: float
    max_tokens: int
    system_prompt: str
    extra_params: dict[str, Any]
```

#### 3. Provider Factory
```python
def get_provider(config: ProviderConfig) -> BaseProvider
```

## Updated Components

### 1. Models (`alphaseek/models.py`)

**Added:**
- `ProviderConfig` dataclass for provider configuration
- `Session.provider_config` replaces `Session.agent_config`
- `SessionMetadata.provider` and `SessionMetadata.model` fields

**Changes:**
- Session now stores provider configuration instead of generic agent config
- Backward compatibility with old `agent_config` format

### 2. Configuration (`alphaseek/config.py`)

**Added:**
- `Config.provider` field (default: "openai")
- `Config.base_url` field for custom providers
- `Config.get_provider_config()` method

**Enhanced:**
- API key resolution with provider-specific priority
- Environment variable support for multiple providers
- Updated TOML serialization to include provider info

**API Key Priority:**
1. Provider-specific env var (e.g., `KIMI_API_KEY`, `OPENAI_API_KEY`)
2. Generic env var (`ALPHASEEK_API_KEY`)
3. Legacy env var (`OPENAI_API_KEY` for backward compatibility)
4. Config file
5. System keyring

### 3. Agent Manager (`alphaseek/agent.py`)

**Complete rewrite:**
- Now uses provider abstraction instead of direct openai-agents
- Initializes provider based on session or config
- Sends messages through provider interface
- Removed MockAgent (providers handle this internally)

### 4. Session Manager (`alphaseek/session.py`)

**Changes:**
- `create_session()` now accepts `ProviderConfig` instead of dict
- Uses `Config.get_provider_config()` for defaults

### 5. Storage (`alphaseek/storage.py`)

**Changes:**
- Updated to serialize/deserialize `ProviderConfig`
- Extracts provider/model info for `SessionMetadata`
- Backward compatibility with old format

### 6. CLI (`alphaseek/cli.py`)

**Major enhancements:**

**Interactive Setup (`--setup`):**
- Step 1: Select provider (OpenAI, Kimi, DeepSeek, Custom)
- Step 2: Enter API key
- Step 3: Select model from available models
- Step 4: Choose storage location (keyring, config, env only)

**New Commands:**
- `--provider <name>`: Override default provider
- `--model <name>`: Override default model
- `--list-models`: List available models for provider

**Updated Commands:**
- `--list-sessions`: Now shows provider and model columns
- `--validate-api-key`: Shows provider in validation message

### 7. Main Application (`main.py`)

**Changes:**
- Added `--provider` and `--model` CLI args
- Title bar shows provider and model
- Session info displays provider details
- Supports provider override via command line

### 8. Dependencies (`pyproject.toml`)

**Updated:**
- `openai>=1.0.0` (core dependency, used by all OpenAI-compatible providers)
- `httpx>=0.24.0` (HTTP client)
- Moved `openai-agents` to optional dependency
- Organized optional dependencies: `[agents]`, `[security]`, `[all]`

## Usage Examples

### Setup with Provider Selection

```bash
# Interactive setup
python -m alphaseek.cli --setup

# Example flow:
# 1. Select provider: DeepSeek
# 2. Enter API key: sk-...
# 3. Select model: deepseek-chat
# 4. Storage: System keyring
```

### Starting with Specific Provider

```bash
# Use DeepSeek provider
python main.py --provider deepseek --model deepseek-chat

# Use Kimi provider
python main.py --provider kimi --model moonshot-v1-32k

# Use custom provider (e.g., Ollama)
python main.py --provider custom --model llama2
```

### Environment Variables

```bash
# OpenAI
export OPENAI_API_KEY='sk-...'
python main.py

# Kimi
export KIMI_API_KEY='sk-...'
python main.py --provider kimi

# DeepSeek
export DEEPSEEK_API_KEY='sk-...'
python main.py --provider deepseek

# Custom provider
export ALPHASEEK_API_KEY='your-key'
python main.py --provider custom
```

### Configuration File

```toml
[agent]
provider = "kimi"
model = "moonshot-v1-32k"
base_url = "https://api.moonshot.cn/v1"
temperature = 0.7
```

### Programmatic Usage

```python
from alphaseek import Config, SessionManager, AgentManager, ProviderConfig

# Configure for Kimi
config = Config.load()
config.provider = "kimi"
config.model = "moonshot-v1-32k"
config.api_key = "sk-..."

# Create session
session_manager = SessionManager(config)
session = session_manager.create_session()

# Initialize agent (will use Kimi provider)
agent = AgentManager(config, session)
response = agent.send_message("Hello!")
```

### Listing Sessions with Provider Info

```bash
$ python -m alphaseek.cli --list-sessions

Found 4 session(s):

ID           | Title                        | Provider | Model            | Updated          | Msgs
--------------------------------------------------------------------------------------------------------------------
550e8400...  | Python's GIL                 | openai   | gpt-4           | Feb 01 10:30     |   15
661f9511...  | Machine Learning Basics      | kimi     | moonshot-v1-32k | Jan 30 14:20     |   32
772fa622...  | Web Development Tips         | deepseek | deepseek-chat   | Jan 29 15:30     |   18
883fb733...  | AI Ethics Discussion         | kimi     | moonshot-v1-8k  | Jan 25 16:45     |   22
```

## Session Storage Format

### session.json (Updated)

```json
{
  "id": "550e8400-e29b-41d4-a716-446655440000",
  "title": "Discussion about Python",
  "created_at": "2026-02-01T10:30:00Z",
  "updated_at": "2026-02-01T11:45:00Z",
  "provider_config": {
    "provider": "kimi",
    "model": "moonshot-v1-32k",
    "base_url": "https://api.moonshot.cn/v1",
    "temperature": 0.7,
    "max_tokens": 2000,
    "system_prompt": "You are a helpful AI assistant.",
    "extra_params": {}
  },
  "metadata": {
    "version": "1.0",
    "tags": ["python"]
  }
}
```

**Note:** API keys are never stored in session files. They are always loaded from environment variables, config file, or keyring at runtime.

## Backward Compatibility

- Old sessions with `agent_config` are automatically migrated to `provider_config`
- Default provider is "openai" for compatibility
- Legacy `OPENAI_API_KEY` environment variable still works
- Session loading handles both old and new formats

## Testing

### Mock Mode

All providers include built-in mock responses when the `openai` package is not installed, allowing testing without API keys.

```python
# Works without openai package or API key
from alphaseek.providers import OpenAIProvider, ProviderConfig

config = ProviderConfig(provider="openai", model="gpt-4")
provider = OpenAIProvider(config)
response = provider.send_message([...])  # Returns mock response
```

## Future Enhancements

### Planned Features

1. **Anthropic Claude Support**
   - Native Claude API integration
   - Separate `anthropic` provider implementation

2. **Local Model Support**
   - Ollama integration
   - Automatic model detection
   - GPU acceleration detection

3. **Provider Switching**
   - Switch providers mid-session
   - Fallback to alternative provider on failure

4. **Model Listing**
   - Dynamic model discovery from API
   - Model capability detection
   - Cost estimation

5. **Streaming Responses**
   - Real-time response streaming
   - Token-by-token display in UI

## Code Statistics

### New Files
- `alphaseek/providers/__init__.py` (~20 lines)
- `alphaseek/providers/base.py` (~70 lines)
- `alphaseek/providers/factory.py` (~60 lines)
- `alphaseek/providers/openai_provider.py` (~150 lines)
- `alphaseek/providers/kimi.py` (~140 lines)
- `alphaseek/providers/custom.py` (~130 lines)

**Total new code:** ~570 lines

### Modified Files
- `alphaseek/models.py` (+80 lines)
- `alphaseek/config.py` (+60 lines)
- `alphaseek/agent.py` (~80% rewritten)
- `alphaseek/session.py` (+15 lines)
- `alphaseek/storage.py` (+20 lines)
- `alphaseek/cli.py` (+150 lines)
- `main.py` (+40 lines)
- `pyproject.toml` (restructured dependencies)

**Total modified:** ~445 lines added/changed

### Grand Total
**~1,155 lines** of new/modified code for multi-provider support

## Migration Guide

### For Existing Users

1. **No action required** - existing sessions will work automatically
2. **Optional:** Run `--setup` to configure new provider
3. **Optional:** Update config file with provider field

### For Developers

```python
# Old way (deprecated)
session = Session.create_new(agent_config={"model": "gpt-4"})

# New way
from alphaseek.models import ProviderConfig

provider_config = ProviderConfig(
    provider="openai",
    model="gpt-4"
)
session = Session.create_new(provider_config=provider_config)
```

## Troubleshooting

### Provider Not Found

```
Error: Unknown provider: xyz
```

**Solution:** Use one of: `openai`, `kimi`, `deepseek`, `custom`

### API Key Not Configured

```
Error: API key required for kimi
```

**Solution:** Set environment variable or run `--setup`

```bash
export KIMI_API_KEY='sk-...'
```

### Custom Provider Requires Base URL

```
Error: base_url must be specified for custom provider
```

**Solution:** Set base_url in config or command line

```toml
[agent]
provider = "custom"
base_url = "http://localhost:11434/v1"
```

## Resources

- Design Document: `docs/design/agent.md`
- Provider Implementations: `alphaseek/providers/`
- Configuration Examples: `examples/config_example.toml`
- CLI Help: `python -m alphaseek.cli --help`

---

**Last Updated:** 2026-02-01  
**Feature Version:** 0.1.0  
**Status:** ✅ Complete and tested
