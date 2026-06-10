# Function Configuration in Setup Flow

**Date:** 2026-02-02  
**Status:** ✅ Complete  
**Related:** `docs/design/UNIVERSAL_FUNCTION_CALLING_COMPLETE.md`

## Summary

Added function configuration to the interactive `--setup` wizard, allowing users to configure built-in functions during initial setup.

## Changes Made

### Interactive Setup Flow

The setup wizard now includes **Step 5: Configure built-in functions**:

```
Step 5: Configure built-in functions (filesystem access)
  Built-in functions allow the AI to read/write files on your system.
  This enables features like reading config files, editing code, etc.

Enable built-in functions?
  [1] Yes (Recommended - AI can read/write files in allowed directories)
  [2] No (Safer but limits AI capabilities)

Choice [1]:
```

If enabled, users can configure:

1. **Filesystem Base Path:**
   ```
   Base path (starting directory): /home/user
   Change base path? [y/N]:
   ```

2. **Access Mode:**
   ```
   Filesystem access mode:
     [1] Read/Write (AI can read and write files)
     [2] Read-only (AI can only read files, safer)
   
   Choice [1]:
   ```

3. **Allowed Paths:**
   - Shows current allowed paths
   - Users can modify in `~/.alphaseek/config.toml` later

## Example Setup Session

```bash
$ alphaseek --setup

Welcome to Alphaseek! Let's set up your AI assistant.
============================================================

Step 1: Select your LLM provider
  [1] OpenAI (GPT-4, GPT-3.5)
  [2] Kimi/Moonshot AI (moonshot-v1 models)
  [3] DeepSeek (deepseek-chat, deepseek-coder)
  [4] Anthropic (Claude) [Coming soon]
  [5] Custom (OpenAI-compatible API)

Choice [1]: 1

Step 2: Enter your OpenAI API key
You can get an API key from: https://platform.openai.com/api-keys
OPENAI_API_KEY: sk-...

Step 3: Select a model
  [1] gpt-4 [Recommended]
  [2] gpt-4-turbo
  [3] gpt-3.5-turbo

Choice [1]: 1

Step 4: Where should we store your API key?
  [1] System keyring (Most secure - recommended)
  [2] Config file at ~/.alphaseek/config.toml (Convenient but less secure)
  [3] Don't save (I'll use environment variable OPENAI_API_KEY)

Choice [1]: 1
✓ API key stored in system keyring
✓ Configuration saved (provider and model settings)

Step 5: Configure built-in functions (filesystem access)
  Built-in functions allow the AI to read/write files on your system.
  This enables features like reading config files, editing code, etc.

Enable built-in functions?
  [1] Yes (Recommended - AI can read/write files in allowed directories)
  [2] No (Safer but limits AI capabilities)

Choice [1]: 1

✓ Built-in functions enabled

Filesystem access configuration:
  Base path (starting directory): /home/user

Change base path? [y/N]: n

Filesystem access mode:
  [1] Read/Write (AI can read and write files)
  [2] Read-only (AI can only read files, safer)

Choice [1]: 1
✓ Filesystem set to read/write mode
⚠ AI will be able to create and modify files in allowed directories

📁 Allowed paths: [PosixPath('/home/user')]
   (You can modify these in ~/.alphaseek/config.toml later)

✓ Function settings saved

============================================================
✓ Configuration complete!
  Provider: Openai
  Model: gpt-4
  Built-in functions: Enabled
  Filesystem mode: Read/Write

Starting Alphaseek...
```

## Configuration File

The setup wizard creates/updates `~/.alphaseek/config.toml`:

```toml
[provider]
provider = "openai"
model = "gpt-4"
temperature = 0.7
max_tokens = 4000

[functions]
enabled = true

[functions.filesystem]
base_path = "/home/user"
allowed_paths = ["/home/user"]
read_only = false
```

## Benefits

1. **User-Friendly:** Configure functions during initial setup
2. **Security Awareness:** Users understand filesystem access before enabling
3. **Sensible Defaults:** Read/write mode recommended, with warnings
4. **Flexibility:** Users can disable or set read-only mode
5. **Documentation:** Clear explanations of what each option does

## Use Cases

### Safe Mode (Read-Only)
```
Choice [1]: 1  # Enable functions
Choice [1]: 2  # Read-only mode
```
- AI can read files (configs, code)
- Cannot modify or create files
- Good for exploratory use

### Full Access (Read/Write)
```
Choice [1]: 1  # Enable functions
Choice [1]: 1  # Read/write mode
```
- AI can read and write files
- Can edit code, create files
- Good for development assistance

### Disabled Functions
```
Choice [1]: 2  # Disable functions
```
- No filesystem access
- Pure chat mode
- Maximum security

## Security Considerations

The setup flow includes:

1. **Clear Warnings:**
   - "AI will be able to create and modify files"
   - Shows allowed paths
   - Recommends read-only for safety

2. **Path Validation:**
   - Base path must exist
   - Falls back to default if invalid

3. **Explicit Choice:**
   - Users must actively choose read/write mode
   - Default (press Enter) enables functions with read/write

4. **Post-Setup Modification:**
   - Users can edit `config.toml` later
   - Can add/remove allowed paths
   - Can change read-only mode

## Future Enhancements

1. **Granular Permissions:**
   - Allow/deny specific function types
   - Configure HTTP access separately
   - Shell command restrictions

2. **Interactive Path Selection:**
   - Browse directories during setup
   - Add multiple allowed paths interactively

3. **Permission Profiles:**
   - Preset profiles (safe, balanced, full)
   - Quick selection during setup

4. **Function Testing:**
   - Test filesystem access during setup
   - Verify permissions work

## Files Modified

- `alphaseek/cli.py` - Added Step 5 to setup wizard

## Backward Compatibility

- Existing configs work without modification
- Default: `builtin_functions_enabled = true`
- Old setups still work, users can re-run `--setup` to configure functions

---

**Status:** Complete and ready for use!
Users can now configure functions during the `alphaseek --setup` flow.
