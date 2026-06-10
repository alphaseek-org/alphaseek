# Streaming Debug Guide

**Date:** 2026-02-01  
**Purpose:** Debug and monitor real-time streaming performance

## Overview

Enhanced the streaming implementation with comprehensive logging to track performance and identify bottlenecks in the streaming pipeline.

## Changes Made

### 1. Real-Time Streaming Display (CLI)

**File:** `alphaseek/cli.py`

**Problem:** Previous implementation collected all chunks before displaying, defeating the purpose of streaming.

**Solution:** Implemented async queue-based real-time display:
- Shows chunks as they arrive (truly real-time)
- Uses `asyncio.Queue` for thread-safe communication
- Displays plain text during streaming, then renders markdown
- Shows loading indicator until first chunk arrives

**Key Features:**
- ✅ Real-time chunk display as they arrive
- ✅ 30-second timeout for hung requests
- ✅ Loading indicator that updates when first chunk arrives
- ✅ Separate plain text (streaming) and markdown (final) rendering
- ✅ Comprehensive logging at each stage

### 2. Agent-Level Logging

**File:** `alphaseek/agent.py`

Added logging markers: `[AGENT-STREAM]`

**Tracks:**
- Message length and content preview
- Number of messages sent to provider
- Provider name and model
- First chunk latency
- Total chunks received
- Total streaming time

**Log Examples:**
```
INFO  [AGENT-STREAM] Starting stream for message: do you know the weather of Changchun?...
INFO  [AGENT-STREAM] Streaming 5 message(s) to provider
INFO  [AGENT-STREAM] Provider: deepseek, Model: deepseek-chat
INFO  [AGENT-STREAM] First chunk received in 0.35s
DEBUG [AGENT-STREAM] Chunk #10 received (choice=0, len=15)
INFO  [AGENT-STREAM] Provider stream complete: 87 chunks, 1 choice(s)
```

### 3. Provider-Level Logging

**File:** `alphaseek/providers/deepseek.py` (example)

Added logging markers: `[DEEPSEEK-STREAM]`

**Tracks:**
- API call initiation
- Number of messages in request
- Model and temperature settings
- Time to API response
- First chunk latency
- Chunk frequency (every 20th chunk)
- Total chunks and streaming time

**Log Examples:**
```
INFO  [DEEPSEEK-STREAM] Calling API with 5 messages
DEBUG [DEEPSEEK-STREAM] Model: deepseek-chat, temp: 0.7
DEBUG [DEEPSEEK-STREAM] API call initiated in 0.12s
INFO  [DEEPSEEK-STREAM] First chunk received in 0.45s
DEBUG [DEEPSEEK-STREAM] Chunk #20, choice 0, len=12
DEBUG [DEEPSEEK-STREAM] Chunk #40, choice 0, len=8
INFO  [DEEPSEEK-STREAM] Stream complete: 87 chunks in 3.24s
```

### 4. CLI-Level Logging

**File:** `alphaseek/cli.py`

Added logging markers: `[STREAMING]`

**Tracks:**
- User message preview
- Worker thread lifecycle
- Each chunk received
- Queue operations
- Timeout warnings
- Total statistics (chunks, chars, time)

**Log Examples:**
```
INFO  [STREAMING] Starting message stream for: do you know the weather of Changchun?...
DEBUG [STREAMING] Worker thread started
DEBUG [STREAMING] Chunk #1: choice=0, len=3, complete=False
DEBUG [STREAMING] Chunk #2: choice=0, len=7, complete=False
INFO  [STREAMING] First chunk received, starting display
INFO  [STREAMING] Worker complete, total chunks: 87
INFO  [STREAMING] Complete: 87 chunks, 1245 chars, 3.45s
```

## How to Use

### Enable Debug Logging

**Option 1: Command-line flag**
```bash
alphaseek -v  # Enables DEBUG level console output
```

**Option 2: Environment variable**
```bash
export ALPHASEEK_LOG_LEVEL=DEBUG
alphaseek
```

**Option 3: Config file**
Edit `~/.alphaseek/config.toml`:
```toml
log_level = "DEBUG"
file_log_level = "DEBUG"
```

### View Logs

**Real-time (console):**
```bash
alphaseek -v
# Now type messages and see streaming logs in real-time
```

**Log file:**
```bash
# View recent logs
alphaseek --show-logs

# View more lines
alphaseek --show-logs --log-lines 200

# Find log file location
alphaseek --log-path

# Tail log file
tail -f ~/.alphaseek/logs/alphaseek.log
```

## Analyzing Streaming Performance

### 1. Identify Bottlenecks

Look for these timing patterns in logs:

**API Call Latency (Time to first chunk):**
```
[DEEPSEEK-STREAM] API call initiated in 0.12s  ← HTTP request time
[DEEPSEEK-STREAM] First chunk received in 0.45s  ← API processing time
```

**Network/Processing Delays:**
```
[AGENT-STREAM] First chunk received in 0.35s  ← Provider → Agent latency
[STREAMING] First chunk received, starting display  ← Agent → UI latency
```

### 2. Performance Metrics

**Good Performance:**
- API initiation: < 0.2s
- First chunk: < 1.0s
- Inter-chunk gaps: < 0.1s (check with DEBUG logs)
- Total time: < 5s for typical responses

**Poor Performance Indicators:**
- First chunk > 3s → API/network issue
- Large gaps between chunks → Network instability
- Timeout warnings → Network failure or API hang

### 3. Common Issues

**Issue: Long delay before first chunk**
```
[DEEPSEEK-STREAM] API call initiated in 0.12s
[DEEPSEEK-STREAM] First chunk received in 15.3s  ← Problem!
```
**Likely cause:** API processing delay, large context, or API throttling

**Issue: Chunks arriving slowly**
```
[STREAMING] Chunk #1: ... (0.5s)
[STREAMING] Chunk #2: ... (1.2s)  ← Large gap
[STREAMING] Chunk #3: ... (0.9s)  ← Large gap
```
**Likely cause:** Network latency or bandwidth issues

**Issue: Timeout warnings**
```
[STREAMING] Timeout waiting for chunk
```
**Likely cause:** API hung, network failure, or firewall blocking streaming

## Troubleshooting

### No chunks received

**Check logs for:**
```
[DEEPSEEK-STREAM] API call initiated
# Then nothing...
```

**Possible causes:**
1. Network connectivity issues
2. API key invalid/expired
3. API endpoint unreachable
4. Firewall blocking streaming

**Debug steps:**
```bash
# Test API connectivity
curl -v https://api.deepseek.com/v1/models \
  -H "Authorization: Bearer $DEEPSEEK_API_KEY"

# Check firewall/proxy
echo $HTTP_PROXY
echo $HTTPS_PROXY

# Validate API key
alphaseek --validate-api-key
```

### Chunks delayed but eventually arrive

**Check logs for:**
```
[DEEPSEEK-STREAM] First chunk received in 8.45s  ← Slow
[STREAMING] Chunk #1: ...  ← After delay
```

**Possible causes:**
1. High API load / throttling
2. Large context size (many messages in history)
3. Network latency
4. Model complexity (DeepSeek coder vs chat)

**Optimization:**
- Reduce context size (fewer messages)
- Use faster model (gpt-3.5-turbo instead of gpt-4)
- Check network connection
- Try different provider

### Chunks arrive but UI doesn't update

**Check logs for:**
```
[STREAMING] Chunk #1: choice=0, len=5, complete=False  ← Received
# But nothing shown in UI
```

**Possible causes:**
1. Textual UI rendering issue
2. AsyncIO event loop blocked
3. Queue overflow

**Debug steps:**
- Check console for Textual errors
- Reduce update frequency (adjust `update_interval`)
- Try non-streaming mode: Use old `send_message()` API

## Log Level Guide

**INFO:** High-level flow (start, first chunk, completion)
```
INFO [STREAMING] Starting message stream
INFO [DEEPSEEK-STREAM] First chunk received in 0.45s
INFO [STREAMING] Complete: 87 chunks, 1245 chars, 3.45s
```

**DEBUG:** Detailed tracking (every chunk, queue operations)
```
DEBUG [STREAMING] Chunk #1: choice=0, len=3, complete=False
DEBUG [STREAMING] Chunk #2: choice=0, len=7, complete=False
DEBUG [AGENT-STREAM] Chunk #10 received (choice=0, len=15)
```

**WARNING:** Potential issues (timeouts, mock responses)
```
WARN [STREAMING] Timeout waiting for chunk
WARN [DEEPSEEK-STREAM] Using mock responses (no client)
```

**ERROR:** Failures (API errors, exceptions)
```
ERROR [DEEPSEEK-STREAM] API error: Connection timeout
ERROR [AGENT-STREAM] Provider not initialized
```

## Performance Optimization

### For Slow First Chunk

1. **Reduce context size:**
   - Clear old sessions
   - Limit message history
   - Use shorter system prompts

2. **Use faster models:**
   - `gpt-3.5-turbo` instead of `gpt-4`
   - `deepseek-chat` instead of `deepseek-coder`

3. **Check API quota/limits:**
   - May be throttled if over quota
   - Check provider dashboard

### For Slow Streaming

1. **Check network:**
   ```bash
   ping api.deepseek.com
   traceroute api.deepseek.com
   ```

2. **Test different providers:**
   ```bash
   alphaseek --provider openai
   alphaseek --provider kimi
   ```

3. **Increase timeout:**
   Edit `cli.py`, line ~580:
   ```python
   timeout=60.0  # Increase from 30.0
   ```

## Example Debug Session

```bash
# Start with verbose logging
alphaseek -v

# In UI, send message: "Hello"

# Watch logs:
INFO  [STREAMING] Starting message stream for: Hello...
DEBUG [STREAMING] Worker thread started
INFO  [AGENT-STREAM] Starting stream for message: Hello...
INFO  [AGENT-STREAM] Streaming 2 message(s) to provider
INFO  [AGENT-STREAM] Provider: deepseek, Model: deepseek-chat
INFO  [DEEPSEEK-STREAM] Calling API with 2 messages
DEBUG [DEEPSEEK-STREAM] Model: deepseek-chat, temp: 0.7
DEBUG [DEEPSEEK-STREAM] API call initiated in 0.08s
INFO  [DEEPSEEK-STREAM] First chunk received in 0.32s  ← Good latency!
INFO  [AGENT-STREAM] First chunk received in 0.32s
DEBUG [STREAMING] Chunk #1: choice=0, len=2, complete=False
INFO  [STREAMING] First chunk received, starting display
DEBUG [STREAMING] Chunk #2: choice=0, len=5, complete=False
...
INFO  [DEEPSEEK-STREAM] Stream complete: 45 chunks in 1.82s
INFO  [AGENT-STREAM] Provider stream complete: 45 chunks, 1 choice(s)
INFO  [STREAMING] Worker complete, total chunks: 45
INFO  [STREAMING] Complete: 45 chunks, 234 chars, 1.95s  ← Total time
```

**Analysis:**
- API initiation: 0.08s ✅ Fast
- First chunk: 0.32s ✅ Excellent
- Total time: 1.95s ✅ Good
- No gaps or timeouts ✅ Healthy

## Summary

The enhanced logging system provides visibility into every stage of the streaming pipeline:

1. **CLI Layer:** User interaction, queue management
2. **Agent Layer:** Message preparation, provider coordination
3. **Provider Layer:** API communication, chunk delivery

By monitoring these logs, you can:
- Identify performance bottlenecks
- Debug streaming failures
- Optimize response times
- Monitor API health

**Enable with:** `alphaseek -v`  
**View logs:** `alphaseek --show-logs`  
**Log location:** `~/.alphaseek/logs/alphaseek.log`
