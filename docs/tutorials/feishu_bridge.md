# Feishu Bridge Tutorial

Connect Alphaseek to Feishu (Lark) for chat-based AI interactions using WebSocket long connection.

## Prerequisites

- Alphaseek installed with Feishu support: `pip install alphaseek[feishu]`
- Alphaseek configured for local agent execution
- A Feishu/Lark account with developer access

## Step 1: Create a Feishu App

1. Go to [Feishu Open Platform](https://open.feishu.cn/) (or [Lark Developer](https://open.larksuite.com/) for international)
2. Click **Create App** → **Custom App**
3. Fill in app name and description
4. Note your **App ID** and **App Secret**

### Enable Bot Capability

1. In your app settings, go to **Add Capabilities** → **Bot**
2. Enable the bot capability
3. Set a bot name (e.g., "Alphaseek Assistant")

### Set Permissions

In **Permissions & Scopes**, add:
- `im:message` - Send messages
- `im:message:send_as_bot` - Send messages as bot

## Step 2: Configure Alphaseek

Add the Feishu bridge configuration to `~/.alphaseek/config.toml`:

```toml
[bridge]
enabled = true

[[bridge.feishu]]
name = "my-feishu-bot"
app_id = "${FEISHU_APP_ID}"
app_secret = "${FEISHU_APP_SECRET}"
bot_name = "Alphaseek Assistant"
```

Set environment variables:

```bash
export FEISHU_APP_ID="cli_xxxx"
export FEISHU_APP_SECRET="xxxx"
```

## Step 3: Start the Bridge

```bash
alphaseek --bridge feishu
```

The bridge will:
1. Connect to Feishu via WebSocket (no webhook server needed)
2. Listen for incoming messages
3. Process messages through Alphaseek AI
4. Send responses back to Feishu

## Step 4: Test Your Bot

1. In Feishu, search for your bot by name
2. Start a chat and send a message
3. The bot should respond via Alphaseek's AI

### Group Chats

To use in group chats:
1. Add your bot to a group
2. @mention the bot in your message
3. The bot responds to mentions only (configurable via `auto_reply` setting)

## Configuration Options

| Option | Default | Description |
|--------|---------|-------------|
| `name` | (required) | Unique bridge instance name |
| `app_id` | (required) | Feishu App ID |
| `app_secret` | (required) | Feishu App Secret |
| `bot_name` | "Alphaseek Bot" | Bot display name |
| `verification_token` | None | Event verification token (optional) |
| `encrypt_key` | None | Event encryption key (optional) |
| `auto_reply` | True | Auto-reply to direct messages |
| `reply_in_thread` | True | Reply in thread for group chats |
| `idle_timeout_hours` | 24 | Mark conversation idle after N hours |

## How It Works

```
User Message → Feishu Server → WebSocket → Bridge → AgentExecutor (local) → Bridge → Feishu API → User
```

1. User sends message in Feishu chat
2. Feishu server pushes message via WebSocket long connection
3. Bridge receives message and queues for processing
4. Bridge's background loop processes queued messages
5. `AgentExecutor` runs the agent locally
6. The agent processes with AI and returns response
7. Bridge sends response back via Feishu API

**Key advantage**: No need to expose a public webhook endpoint - the SDK uses WebSocket for real-time message delivery.

## Troubleshooting

### Bot not responding

1. **Check bridge status**: Look at console output for errors
2. **Verify credentials**: Ensure `app_id` and `app_secret` are correct
3. **Check permissions**: Bot needs `im:message:send_as_bot` permission
4. **Check agent configuration**: Ensure provider credentials and model settings are valid

### Connection errors

- Verify network connectivity to Feishu servers
- Check if firewall allows outbound WebSocket connections

### Group chat not responding

- Bot must be @mentioned in group chats (default behavior)
- Verify bot is added to the group
- Check `auto_reply` setting

## Next Steps

- [GitHub Bridge Tutorial](./github_bridge.md) - Connect to GitHub Issues
- [Flame Integration](../project/FLAME_INTEGRATION.md) - Learn about Flame-backed tools and storage
- [Skills System](../design/features/skills.md) - Extend your bot with skills
