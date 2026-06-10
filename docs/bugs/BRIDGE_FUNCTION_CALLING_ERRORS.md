# Bridge Function Calling Errors (Kimi Provider)

**Date:** 2026-02-04  
**Status:** Workaround Implemented  
**Severity:** Medium (Bridge works but responses may fail)

## Problem Description

When using the GitHub bridge with the Kimi provider, the agent fails to generate responses due to function calling errors:

```
ERROR: [KIMI] Failed to parse function arguments: Extra data: line 1 column 127 (char 126)
ERROR: [FUNCTION-MANAGER] Error executing function 'http_get': http_get() missing 1 required positional argument: 'url'
```

## Root Cause

The Kimi provider generates malformed JSON when trying to use function calls. This happens when:
1. Bridge detects a GitHub issue and tries to generate a response
2. Agent (using Kimi) attempts to call built-in functions
3. Kimi generates invalid JSON for function arguments
4. Function execution fails, causing the entire response to fail

This is **not a bridge bug** - it's a limitation/bug in the Kimi provider's function calling implementation.

## Solutions

### Solution 1: Use OpenAI Provider (Recommended)

The most reliable solution is to use OpenAI instead of Kimi for bridge operations:

```toml
# ~/.alphaseek/config.toml
[agent]
provider = "openai"
model = "gpt-4"  # or gpt-3.5-turbo for lower cost
api_key = "${OPENAI_API_KEY}"

# Or set environment variable
# export OPENAI_API_KEY="sk-..."
```

**Benefits:**
- OpenAI has reliable function calling
- Better success rate for automated responses
- More consistent output quality

### Solution 2: Disable Functions for Kimi

If you must use Kimi, disable built-in functions:

```toml
# ~/.alphaseek/config.toml
[agent]
provider = "kimi"
model = "moonshot-v1-8k"
api_key = "${KIMI_API_KEY}"

[functions]
enabled = false  # Disable function calling
```

**Trade-offs:**
- Agent can't access files, make HTTP requests, etc.
- Responses will be purely conversational
- May provide less helpful answers for technical issues

### Solution 3: Use Different Providers for Different Tasks

Use OpenAI for bridge (automated), Kimi for interactive sessions:

```bash
# Start bridge with OpenAI (set in config or env var)
export OPENAI_API_KEY="sk-..."
alphaseek --start-bridge

# Interactive chat with Kimi
alphaseek --provider kimi --model moonshot-v1-8k
```

This requires having both API keys configured.

## Workaround Implemented

The bridge now has better error handling:

1. **Catches streaming errors** - Continues if response generation fails
2. **Partial response handling** - Uses whatever response was generated before error
3. **Error message posting** - Posts explanation to GitHub if response completely fails
4. **Detailed logging** - Full stack traces in log files for debugging

**Updated Code:** `alphaseek/bridges/github_bridge.py`

```python
try:
    for choice_index, content_chunk, is_complete in agent.send_message(prompt):
        if content_chunk:
            response_parts.append(content_chunk)
except Exception as stream_error:
    self.logger.error(f"Error during agent streaming: {stream_error}", exc_info=True)
    # Use partial response with error notice
```

## Example Error Message Posted

If response generation completely fails, the bridge posts:

```markdown
I encountered an error while generating a response to this issue. 
This may be due to a configuration issue with the AI provider. 
Please check the bridge logs for details.
```

## Configuration Examples

### OpenAI (Recommended for Bridge)

```toml
[agent]
provider = "openai"
model = "gpt-4"
api_key = "${OPENAI_API_KEY}"
temperature = 0.7
```

### Kimi (Functions Disabled)

```toml
[agent]
provider = "kimi"
model = "moonshot-v1-8k"
api_key = "${KIMI_API_KEY}"

[functions]
enabled = false
```

### Mixed Configuration (Advanced)

```toml
# Default to OpenAI for reliability
[agent]
provider = "openai"
model = "gpt-3.5-turbo"
api_key = "${OPENAI_API_KEY}"

# Start bridge with this config
# Switch to Kimi manually for interactive use:
# alphaseek --provider kimi
```

## Testing the Fix

### Before Fix
```bash
$ alphaseek --start-bridge
# Bridge generates errors, no response posted to GitHub
ERROR: [KIMI] Failed to parse function arguments...
ERROR: [FUNCTION-MANAGER] Error executing function...
```

### After Fix
```bash
$ alphaseek --start-bridge
# Bridge handles error gracefully, posts explanation to GitHub
ERROR: [KIMI] Failed to parse function arguments...
INFO: Posted comment to issue #1
# GitHub issue receives error message explaining the problem
```

## Related Issues

- Kimi provider function calling reliability
- Function argument JSON parsing
- Provider-specific function call formats

## Recommendations

**For Production Use:**
1. ✅ Use OpenAI provider for bridge operations
2. ✅ Keep functions enabled for better responses
3. ✅ Monitor bridge logs for errors
4. ✅ Set up email notifications for issues

**For Development/Testing:**
1. Test with multiple providers to find best fit
2. Monitor function call success rates
3. Consider provider fallback mechanism
4. Document which providers work best

## Future Improvements

Potential enhancements to make bridges more robust:

- [ ] Provider fallback (try OpenAI if Kimi fails)
- [ ] Retry with functions disabled after failure
- [ ] Provider-specific configuration per bridge
- [ ] Success rate tracking per provider
- [ ] Automatic provider selection based on task

## Verification Steps

1. **Check current provider:**
   ```bash
   alphaseek --show-config | grep provider
   ```

2. **Switch to OpenAI:**
   ```bash
   export OPENAI_API_KEY="sk-..."
   # Edit config.toml to set provider = "openai"
   ```

3. **Start bridge and monitor:**
   ```bash
   alphaseek --start-bridge -v
   # Watch for successful responses without errors
   ```

4. **Check GitHub issue:**
   - Verify bot posts responses successfully
   - Responses should be complete and helpful
   - No error messages about function calling

## Status

**✅ WORKAROUND IMPLEMENTED** - Bridge now handles errors gracefully

**Recommended Action:** Switch to OpenAI provider for production use

---

**Reported by:** User testing  
**Fixed by:** AI Assistant  
**Date:** 2026-02-04
