# How to Test Function Calling in Alphaseek

This guide shows you how to verify that function calling is working correctly.

## Quick Test

1. **Start Alphaseek:**
   ```bash
   alphaseek --new
   ```

2. **Ask the AI to read a file:**
   ```
   You: Can you read the README.md file?
   ```

3. **Expected behavior:**
   - The AI should call the `read_fs` function
   - You should see the contents of README.md
   - The AI should NOT say it cannot access files

## Verify Configuration

Check that functions are enabled:

```bash
alphaseek --show-config
```

Look for:
```toml
[functions]
enabled = true

[functions.filesystem]
base_path = "/path/to/your/workspace"
read_only = false
```

## Debug Script

Run the diagnostic script to verify function registration:

```bash
python debug_functions.py
```

Expected output:
```
============================================================
ALPHASEEK FUNCTION DEBUGGING
============================================================

Configuration loaded:
  builtin_functions_enabled: True
  filesystem_base_path: /your/path
  filesystem_read_only: False
  provider: openai
  model: gpt-4

Registered functions: 6
  - read_fs
  - write_fs
  - http_get
  - http_post
  - http_put
  - http_delete

Function schemas (sent to LLM):
  ...
```

## Test Examples

### 1. Reading Files

**User:** "Read the pyproject.toml file and tell me the project name"

**Expected:** AI calls `read_fs("pyproject.toml")` and reports the project name

### 2. Writing Files

**User:** "Create a file called test.txt with content 'Hello World'"

**Expected:** AI calls `write_fs("test.txt", "Hello World")`

### 3. HTTP Requests

**User:** "Make a GET request to https://api.github.com/users/github"

**Expected:** AI calls `http_get("https://api.github.com/users/github")`

### 4. Relative Paths

**User:** "Read the file at docs/README.md"

**Expected:** AI calls `read_fs("docs/README.md")` which resolves to `{base_path}/docs/README.md`

## Troubleshooting

### Model says it can't access filesystem

**Problem:** Model responds "I cannot access your local filesystem"

**Solution:** This was fixed in 2026-02-02 (system prompt issue). Make sure you have the latest code.

**Check:**
```bash
git pull  # Get latest changes
python debug_functions.py  # Verify functions are registered
```

### Model says it will use functions but hangs

**Problem:** Model says "Let me try to use the file reading function..." then hangs indefinitely

**Solution:** This was fixed in 2026-02-02 (tools format issue). Providers now use modern `tools` format instead of legacy `functions` format.

**Check:**
```bash
git pull  # Get latest changes
python test_tools_format.py  # Verify tools format is correct
```

### Functions not registered

**Problem:** `debug_functions.py` shows 0 functions

**Solution:**
1. Check config: `alphaseek --show-config`
2. Verify `builtin_functions_enabled: true`
3. If false, edit `~/.alphaseek/config.toml`:
   ```toml
   [functions]
   enabled = true
   ```

### Permission denied errors

**Problem:** AI tries to read file but gets permission error

**Solution:**
1. Check `filesystem_base_path` in config
2. Check `filesystem_allowed_paths` - file must be within allowed paths
3. For security, only files within `base_path` are accessible by default

### Read-only mode

**Problem:** AI can read but not write files

**Check:** Is filesystem in read-only mode?
```bash
alphaseek --show-config | grep read_only
```

**Solution:** If you want writes enabled:
```toml
[functions.filesystem]
read_only = false
```

## Viewing Logs

See detailed function execution logs:

```bash
# Start with verbose logging
alphaseek -v

# Or view recent logs
alphaseek --show-logs

# Or check log file directly
tail -f ~/.alphaseek/logs/alphaseek.log
```

Look for log entries like:
```
[FUNCTION-MANAGER] Executing: read_fs({'path': 'README.md'})
[read_fs] Reading file: README.md
[read_fs] Successfully read 1234 bytes from README.md
```

## Advanced: Manual Testing

Test functions directly in Python:

```python
from alphaseek.config import Config
from alphaseek.functions.manager import FunctionManager

# Load config
config = Config.load()

# Create manager
manager = FunctionManager(config)

# Test read_fs
result = manager.execute("read_fs", {"path": "README.md"})
print(f"Success: {result['success']}")
if result['success']:
    print(f"Content: {result['content'][:100]}...")
else:
    print(f"Error: {result['error']}")

# Test write_fs
result = manager.execute("write_fs", {
    "path": "test_output.txt",
    "content": "Test content"
})
print(f"Write success: {result['success']}")
```

## Related Documentation

- **Bug Fix Report:** `docs/bugs/FUNCTION_CALLING_SYSTEM_PROMPT_FIX.md`
- **Filesystem Functions:** `docs/design/FILESYSTEM_BASE_PATH.md`
- **HTTP Functions:** `docs/design/HTTP_FUNCTIONS.md`
- **Function Manager:** `docs/design/FUNCTION_MANAGER_PHASE2_COMPLETE.md`

## Support

If you're still having issues:

1. Run `python debug_functions.py` and save output
2. Check `~/.alphaseek/logs/alphaseek.log`
3. Report issue with:
   - Output from debug script
   - Relevant log entries
   - What you asked the AI to do
   - What the AI responded
