# Bug Fix: Setup Option 2 (Config File) Not Working

## Issue

When running `alphaseek --setup` and selecting option 2 (save API key to config file), the API key was not being persisted to the configuration file at `~/.alphaseek/config.toml`. This caused subsequent runs of Alphaseek to fail with "no API key configured" errors.

## Root Cause

The `Config.save()` method in `alphaseek/config.py` was not including the `api_key` field when writing to the TOML file. The method only saved:
- provider
- model
- temperature
- max_tokens
- system_prompt

But **NOT** the API key.

## Fix

Added API key persistence to the `save()` method:

```python
# In alphaseek/config.py, Config.save() method

toml_data = {
    "session": { ... },
    "agent": {
        "provider": self.provider,
        "model": self.model,
        "temperature": self.temperature,
        "max_tokens": self.max_tokens,
        "system_prompt": self.system_prompt,
    },
    "ui": { ... },
}

# Add API key if set (when user wants to store in config file)
if self.api_key:
    toml_data["agent"]["api_key"] = self.api_key
```

## Verification

Created comprehensive tests in `tests/test_config_save.py`:

1. ✅ `test_config_save_with_api_key` - Verifies API key is saved and loaded
2. ✅ `test_config_save_without_api_key` - Verifies config works without API key
3. ✅ `test_config_save_with_base_url` - Verifies custom provider settings
4. ✅ `test_config_option2_workflow` - Tests exact setup wizard flow

All tests pass successfully.

## Security Note

The existing security warning is still shown when loading API keys from the config file:

```
API key found in config file. Consider using environment variable 
{PROVIDER}_API_KEY or ALPHASEEK_API_KEY instead for better security.
```

This encourages users to use more secure methods (keyring or environment variables) while still allowing the convenience of config file storage for development/testing.

## Impact

### Before Fix
- ❌ Option 2 didn't work - API key not saved
- ❌ Users had to re-enter API key every run
- ❌ Only options 1 (keyring) and 3 (env var) worked

### After Fix
- ✅ All 3 storage options work correctly
- ✅ API key persists in config file when chosen
- ✅ Security warning encourages best practices
- ✅ Backward compatible with existing configs

## Setup Options Now Working

### Option 1: System Keyring (Most Secure - Recommended)
```bash
alphaseek --setup
# Select option 1
# API key stored in OS keyring
# Config file stores only provider/model (without API key)
```

### Option 2: Config File (Convenient - FIXED!)
```bash
alphaseek --setup
# Select option 2
# API key stored in ~/.alphaseek/config.toml
# ⚠ Warning shown about plain text storage
```

### Option 3: Environment Variable
```bash
alphaseek --setup
# Select option 3
# Config file stores only provider/model (without API key)
# User must set PROVIDER_API_KEY env var
```

## Testing

```bash
# Run automated tests
uv run python tests/test_config_save.py

# Manual test
rm ~/.alphaseek/config.toml  # Clean slate
uv run alphaseek --setup     # Select option 2
uv run alphaseek             # Should work without re-entering API key
```

## Files Changed

1. **`alphaseek/config.py`** - Added API key to `save()` method
2. **`tests/test_config_save.py`** - New comprehensive test suite

## Related Files

- `alphaseek/cli.py` - Setup wizard logic (no changes needed)
- `alphaseek/config.py` - Config save/load logic (FIXED)

## Date

February 1, 2026

---

**Status**: ✅ Fixed and Tested  
**Impact**: High - Enables config file storage option  
**Breaking**: No - Backward compatible
