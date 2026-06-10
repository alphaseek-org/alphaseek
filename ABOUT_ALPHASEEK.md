# About Alphaseek 🔥

## Slogan

**An Open AI Assistant with [Flame](https://github.com/xflops/flame)**

---

## What is Alphaseek?

Alphaseek is an enhanced AI assistant built on top of the [Flame](https://github.com/xflops/flame) framework. It extends Flame with practical features for real-world usage:

- 🤖 **Multi-Provider Support** - Use OpenAI, Anthropic, Kimi, or custom APIs
- 💾 **Session Persistence** - Never lose your conversations
- 🎨 **Beautiful UI** - Terminal interface powered by Textual
- 🔧 **Configuration** - Flexible setup with multiple storage options

## The Flame Connection

### What is Flame?

[Flame](https://github.com/xflops/flame) is the core AI assistant framework that powers Alphaseek. It provides:
- Foundational AI capabilities
- Conversation handling
- Base architecture

**Repository**: https://github.com/xflops/flame

### What Alphaseek Adds

Alphaseek takes Flame and adds:

| Feature | Description |
|---------|-------------|
| **Multi-Provider** | Support for 4+ LLM providers |
| **Persistence** | Local JSON-based session storage |
| **UI** | Interactive Textual terminal interface |
| **Configuration** | TOML config, env vars, keyring support |
| **Management** | Session listing, cleanup, export |
| **Flexibility** | Per-session provider configuration |

## Architecture

```
┌──────────────────────────────────────────────┐
│                 Alphaseek 🪵                  │
│  ┌────────────────────────────────────────┐ │
│  │  • Multi-provider support              │ │
│  │  • Session persistence                 │ │
│  │  • Terminal UI                         │ │
│  │  • Configuration management            │ │
│  └────────────────┬───────────────────────┘ │
└───────────────────┼──────────────────────────┘
                    │
                    ▼
┌──────────────────────────────────────────────┐
│            Flame 🔥 (Core Framework)         │
│  github.com/xflops/flame                     │
│  ┌────────────────────────────────────────┐ │
│  │  • AI conversation capabilities        │ │
│  │  • Core assistant framework            │ │
│  │  • Base conversation logic             │ │
│  └────────────────────────────────────────┘ │
└──────────────────────────────────────────────┘
```

## The Name: Alphaseek 🪵

The name "Alphaseek" perfectly captures the relationship:

- **Flame** 🔥 is the fire - the core engine
- **Alphaseek** 🪵 is what fuels and enhances the flame
- Together they create a powerful, sustainable flame

Just as alphaseek:
- **Fuels** the fire (adds features to Flame)
- **Sustains** the fire (persistence keeps conversations alive)
- **Feeds** the fire (multi-provider support)

## Key Features

### 1. Multi-Provider Support
```bash
# Use different providers seamlessly
alphaseek --provider openai --model gpt-4o
alphaseek --provider anthropic --model claude-3-5-sonnet-20241022
alphaseek --provider kimi --model kimi-k2.5
```

### 2. Session Persistence
- Automatic saving after each message
- Resume conversations across restarts
- Multiple concurrent sessions
- Export to JSON

### 3. Beautiful Terminal UI
- Syntax highlighting
- Auto-scrolling chat log
- Keyboard shortcuts (Ctrl+N new, Ctrl+S save)
- Provider/model display

### 4. Flexible Configuration
- Environment variables
- TOML configuration file
- System keyring (secure)
- Interactive setup wizard

## Quick Comparison

| Aspect | Flame | Alphaseek |
|--------|-------|----------|
| **Role** | Framework | Application |
| **Focus** | Core AI | User Experience |
| **Providers** | Extensible | 4+ Built-in |
| **Storage** | In-memory | Persistent JSON |
| **UI** | API/SDK | Terminal Chat |
| **Config** | Programmatic | TOML/Env/Keyring |
| **Usage** | Library | CLI Tool |

## Use Cases

### Use Flame When You Want To:
- Build your own AI application
- Need maximum flexibility
- Want to embed AI in your app
- Need programmatic control

### Use Alphaseek When You Want To:
- Chat with AI in your terminal
- Persist conversations automatically
- Switch between providers easily
- Have a ready-to-use assistant

## Installation

```bash
# Install dependencies (includes Flame)
uv sync

# Setup
alphaseek --setup

# Start chatting
alphaseek
```

## How They Work Together

### Alphaseek Uses Flame For:
- Core conversation logic
- AI interaction patterns
- Base framework capabilities

### Alphaseek Extends Flame With:
- Provider abstraction (OpenAI, Kimi, Custom)
- Session persistence (JSON storage)
- Terminal UI (Textual)
- Configuration system (TOML, env, keyring)
- CLI commands (setup, list, export, etc.)

## Example: The Complete Flow

```python
# 1. User runs: alphaseek --provider kimi

# 2. Alphaseek loads configuration
from alphaseek import Config
config = Config.load()  # TOML + env vars + keyring

# 3. Alphaseek creates provider
from alphaseek.providers import get_provider
provider = get_provider(config.get_provider_config())

# 4. Alphaseek manages session
from alphaseek.session import SessionManager
session_manager = SessionManager(config)
session = session_manager.get_last_session()

# 5. Flame powers the conversation (via provider)
response = provider.send_message(messages)  # Uses Flame internally

# 6. Alphaseek persists the result
session.add_message("assistant", response)
session_manager.save_session()

# 7. Alphaseek displays in beautiful UI
chat_log.write_line(f"Alphaseek: {response}")
```

## Links

- **Textual Framework**: https://textual.textualize.io/

## Philosophy

**Flame** provides the essence - the core fire that makes AI conversations possible.

**Alphaseek** provides the fuel - the features, providers, and experience that keep the flame burning bright.

Together, they create something powerful and sustainable. 🔥

---

**Built on Flame** 🔥  
**Enhanced by Alphaseek** 🪵  
**Made for you** ❤️
