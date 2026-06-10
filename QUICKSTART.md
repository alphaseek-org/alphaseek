# Alphaseek Quick Start Guide

> **An Open AI Assistant with Flame 🔥**

Get up and running with Alphaseek in 5 minutes!

## Step 1: Install Dependencies

```bash
# Using uv (recommended)
uv sync

# Or using pip
pip install -e ".[all]"
```

## Step 2: Run Setup Wizard (Recommended)

```bash
alphaseek --setup
```

This launches a beautiful full-screen setup wizard that will:
1. Let you choose your provider (OpenAI, Anthropic, Kimi, or Custom)
2. Prompt for your API key
3. Select your preferred model
4. Configure function calling (filesystem, HTTP, shell)
5. Offer to store settings securely in keyring
6. Validate the configuration

**Alternative: Environment Variable**

If you prefer, set the API key manually:

**Linux/macOS:**
```bash
export OPENAI_API_KEY='sk-your-api-key-here'
# Or for Kimi/Moonshot
export KIMI_API_KEY='sk-your-api-key-here'
```

**Windows PowerShell:**
```powershell
$env:OPENAI_API_KEY='sk-your-api-key-here'
```

## Step 3: Launch Alphaseek

```bash
alphaseek
```

That's it. Alphaseek is ready to publish daily AI industry analysis reports.

## What Happens Next?

### First Launch
- The CLI bridge starts as a foreground daemon
- Today's report is generated if it does not already exist
- The Markdown post is written to `ALPHASEEK_MARKDOWN_DIR`

### Subsequent Launches
- Existing daily posts are skipped
- The daemon waits until the next local day before generating another report
- Session records remain available for audit and debugging

## Basic Commands

### Command Line
```bash
# List all sessions
alphaseek --list-sessions

# Export a session
alphaseek --export --session <id> --output session.json

# List installed skills
alphaseek --list-skills

# Show logs
alphaseek --show-logs

# Verbose mode (debug logging)
alphaseek -v
```

## Example Session

```
$ alphaseek

Welcome to Alphaseek!
Your AI assistant with session persistence
Provider: openai | Model: gpt-4

You: What is Python used for?
Alphaseek: Python is a versatile programming language... [streams in real-time]

You: Can you give me an example?
Alphaseek: Sure! Here's a simple example... [streams in real-time]

You: Read my README.md file
Alphaseek: [uses read_fs function] Here's what's in your README...

# Press Ctrl+C to quit - session saved automatically
```

## Programmatic Usage

Want to use Alphaseek in your own code?

```python
from alphaseek import Config, SessionManager
from alphaseek.agent import AgentExecutor

config = Config.load()
session_manager = SessionManager(config)
session = session_manager.create_session()

# Using AgentExecutor (recommended)
executor = AgentExecutor(config, session_id=session.id)

# Streaming (real-time)
for choice_idx, chunk, is_complete in executor.send_message("Hello!"):
    if not is_complete:
        print(chunk, end="", flush=True)

executor.close()
session_manager.save_session()
```

## Troubleshooting

### "No API key configured"
Run the setup wizard:
```bash
alphaseek --setup
```

Or set the appropriate environment variable for your provider:
- OpenAI: `OPENAI_API_KEY`
- Anthropic: `ANTHROPIC_API_KEY`
- Kimi: `KIMI_API_KEY`
- Custom: `CUSTOM_API_KEY`

### Functions not working
Ensure functions are enabled in your config:
```bash
alphaseek --show-config
```

The config file (`~/.alphaseek/config.toml`) should have:
```toml
[functions]
enabled = true
```

### Sessions not saving
Check:
1. You have write permissions to `~/.alphaseek/`
2. Run with verbose logging: `alphaseek -v`
3. Check logs: `alphaseek --show-logs`

## Key Features to Try

### Function Calling
Ask the AI to interact with your filesystem or make HTTP requests:
```
You: Read my config file
You: Get my PATH environment variable
You: Fetch data from https://api.example.com/data
```

### Skills
Try the included weather skill:
```
You: What's the weather in Tokyo?
You: Will it rain in London today?
```

### Streaming Responses
All responses stream in real-time for a better experience!

### Multi-Provider Support
Switch between providers easily:
```bash
alphaseek --provider openai
alphaseek --provider kimi
alphaseek --provider anthropic
alphaseek --provider custom
```

## Next Steps

- Read the full [README.md](README.md) for advanced features
- Check out [examples/](examples/) for more usage patterns
- Explore configuration options in [examples/config_example.toml](examples/config_example.toml)
- Learn about [Agent Skills](https://agentskills.io/) to create custom skills

## Need Help?

- Check the [README.md](README.md) for detailed documentation
- Review examples in the `examples/` directory
- Look at design docs in `docs/design/`
- Report issues on GitHub
