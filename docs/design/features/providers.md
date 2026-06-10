# Multi-Provider System

Alphaseek uses the **OpenAI Agents SDK** to support multiple LLM providers through a unified implementation, allowing users to choose between different AI services while maintaining a consistent interface.

## Architecture Overview

All providers are handled by a single `AgentProvider` class that leverages the OpenAI Agents SDK:

```
alphaseek/providers/
├── __init__.py              # Package exports
├── base.py                  # BaseProvider abstract class
├── factory.py               # Provider factory
└── agent_provider.py        # Unified provider (OpenAI Agents SDK)
```

### Why OpenAI Agents SDK?

The Agents SDK provides:
- **Unified model interface** - Single codebase for all OpenAI-compatible APIs
- **Built-in tool calling** - Automatic function/tool handling with `FunctionTool`
- **Streaming support** - Native streaming via `Runner.run_streamed()`
- **Multi-turn conversations** - Session management built-in
- **Provider-agnostic** - Works with any API via `base_url` configuration
- **Multiple API endpoints** - Supports both Chat Completions and Responses APIs

## Supported Providers

| Provider | Models | Base URL | Env Var |
|----------|--------|----------|---------|
| **OpenAI** | gpt-4, gpt-4o, gpt-4o-mini, o1, o3, etc. | `https://api.openai.com/v1` | `OPENAI_API_KEY` |
| **Kimi (Moonshot)** | kimi-k2.5, moonshot-v1-8k/32k/128k | `https://api.moonshot.cn/v1` | `KIMI_API_KEY` |
| **Anthropic** | claude-3-5-sonnet, claude-3-opus, etc. | `https://api.anthropic.com/v1` | `ANTHROPIC_API_KEY` |
| **Custom** | User-defined | User-configured | `CUSTOM_API_KEY` or `ALPHASEEK_API_KEY` |

## API Endpoint Support

The `AgentProvider` supports two OpenAI API types based on the `endpoint_url` configuration:

| Endpoint | Model Class | Use Case |
|----------|-------------|----------|
| `/v1/chat/completions` (default) | `OpenAIChatCompletionsModel` | Standard chat completions |
| `/v1/responses` | `OpenAIResponsesModel` | Newer Responses API |

The endpoint is automatically detected from the `endpoint_url` in the model configuration.

## Configuration

### API Key Priority

1. Provider-specific env var (`OPENAI_API_KEY`, `KIMI_API_KEY`, `ANTHROPIC_API_KEY`)
2. Generic env var (`ALPHASEEK_API_KEY`)
3. Config file (`~/.alphaseek/config.toml`)
4. System keyring (if configured)

### Config File

```toml
[agent]
provider = "openai"
model = "gpt-4o"
temperature = 0.7
max_tokens = 2000

# Model configurations with endpoint support
[[model_configs]]
name = "GPT-4o"
model = "gpt-4o"
endpoint = "/v1/chat/completions"
tags = ["default", "reasoning"]

[[model_configs]]
name = "GPT-4o Responses"
model = "gpt-4o"
endpoint = "/v1/responses"
tags = ["responses-api"]

# For Kimi:
# provider = "kimi"
# model = "kimi-k2.5"

# For custom provider:
# provider = "custom"
# base_url = "http://localhost:11434/v1"
# model = "llama3"
```

### Environment Variables

```bash
# OpenAI
export OPENAI_API_KEY='sk-...'

# Kimi
export KIMI_API_KEY='sk-...'

# Anthropic
export ANTHROPIC_API_KEY='sk-ant-...'

# Custom provider
export ALPHASEEK_API_KEY='your-key'
```

## Usage

### CLI

```bash
# Use default provider from config
alphaseek

# Override provider and model
alphaseek --provider kimi --model kimi-k2.5

# Use custom provider (e.g., Ollama)
alphaseek --provider custom --model llama3

# List available models
alphaseek --list-models
alphaseek --list-models --provider kimi
```

### Programmatic

```python
from alphaseek import Config, SessionManager
from alphaseek.models import ProviderConfig
from alphaseek.providers import get_provider

config = Config.load()
provider_config = ProviderConfig(
    provider="kimi",
    model="kimi-k2.5",
    api_key="sk-..."
)

provider = get_provider(provider_config)
```

## How It Works

The `AgentProvider` uses the OpenAI Agents SDK internally:

```python
from agents import Agent, Runner, OpenAIChatCompletionsModel, OpenAIResponsesModel

# 1. Create AsyncOpenAI client with appropriate base_url
client = AsyncOpenAI(api_key=config.api_key, base_url=config.base_url)

# 2. Select model class based on endpoint
if "responses" in config.endpoint_url:
    model = OpenAIResponsesModel(model=config.model, openai_client=client)
else:
    model = OpenAIChatCompletionsModel(model=config.model, openai_client=client)

# 3. Convert FunctionManager functions to FunctionTool objects
tools = [FunctionTool(name=fn["name"], ...) for fn in function_manager.functions]

# 4. Create Agent with model and tools
agent = Agent(name="alphaseek-agent", model=model, tools=tools)

# 5. Stream responses
result = Runner.run_streamed(agent, user_input)
async for event in result.stream_events():
    yield event.content
```

## Provider-Specific Configurations

### Kimi (Moonshot)

Kimi's `kimi-k2.5` model requires special handling:
- Thinking mode is disabled for tool calling (via `extra_body`)
- Default parameters differ from OpenAI

### Custom Providers

For OpenAI-compatible APIs (Ollama, vLLM, LiteLLM, etc.):

```toml
[agent]
provider = "custom"
base_url = "http://localhost:11434/v1"  # Ollama
model = "llama3"
```

## Adding a New Provider

New providers are supported automatically via the `custom` provider:

```toml
[agent]
provider = "custom"
base_url = "https://api.newprovider.com/v1"
model = "new-model"

[[model_configs]]
name = "New Model"
model = "new-model"
endpoint = "/v1/chat/completions"
tags = ["default"]
```

For first-class support with default configurations:

1. Add entry to `PROVIDER_CONFIGS` in `agent_provider.py`:

```python
PROVIDER_CONFIGS = {
    # ...existing providers...
    "newprovider": {
        "base_url": "https://api.newprovider.com/v1",
        "default_model": "new-model",
        "available_models": ["new-model", "new-model-large"],
    },
}
```

2. Update `SUPPORTED_PROVIDERS` in `factory.py`

## Troubleshooting

### Provider Not Found
```
Error: Unknown provider: xyz
```
**Solution:** Use `openai`, `kimi`, `anthropic`, or `custom`

### API Key Not Configured
```
Error: API key required for kimi
```
**Solution:** Set `KIMI_API_KEY` env var or run `alphaseek --setup`

### Custom Provider Requires Base URL
```
Error: base_url must be specified for custom provider
```
**Solution:** Add `base_url` to config or use `--base-url` flag

### Tool Calls Not Working
Check that functions are enabled:
```bash
alphaseek --show-config
```

Enable in config:
```toml
[functions]
enabled = true
```

---

**Status:** ✅ Implemented (OpenAI Agents SDK)  
**Endpoint Support:** Chat Completions (`/v1/chat/completions`) and Responses (`/v1/responses`)  
**Last Updated:** 2026-03-16
