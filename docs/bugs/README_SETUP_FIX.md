# Setup Option 2 Fix - Quick Reference

## Problem (Before Fix)

When running `alphaseek --setup` and selecting **option 2** (save API key to config file), the API key was **not persisted**. Users had to re-enter their API key on every run.

## Solution (After Fix)

The `Config.save()` method now properly includes the API key when saving to the config file.

## Quick Test

```bash
# Clean slate
rm ~/.alphaseek/config.toml

# Run setup
uv run alphaseek --setup

# Select:
# 1. Provider: OpenAI (or any provider)
# 2. Enter your API key
# 3. Model: gpt-4 (or any model)
# 4. Storage: [2] Config file  ← THIS NOW WORKS!

# Verify it persists
cat ~/.alphaseek/config.toml
# Should contain your API key

# Test that it loads
uv run alphaseek
# Should start without asking for API key again
```

## All 3 Storage Options Now Work

### ✅ Option 1: System Keyring (Recommended)
- Most secure
- API key stored in OS credential manager
- Config file contains provider/model only

### ✅ Option 2: Config File (FIXED!)
- Convenient for development
- API key in `~/.alphaseek/config.toml`
- ⚠️ Warning displayed about security

### ✅ Option 3: Environment Variable
- Manual setup required
- Set `{PROVIDER}_API_KEY` env var
- Config file contains provider/model only

## Technical Details

**File Changed**: `alphaseek/config.py`

**Change**:
```python
# Before: API key was NOT saved
toml_data = {
    "agent": {
        "provider": self.provider,
        "model": self.model,
        # api_key was missing!
    }
}

# After: API key is now saved when present
toml_data = {
    "agent": {
        "provider": self.provider,
        "model": self.model,
    }
}

# Add API key if set
if self.api_key:
    toml_data["agent"]["api_key"] = self.api_key
```

## Tests

Run automated tests:
```bash
uv run python tests/test_config_save.py
```

All 4 tests should pass:
- ✅ Config save with API key
- ✅ Config save without API key
- ✅ Config save with base URL (custom provider)
- ✅ Option 2 workflow integration

## Security Note

When loading API keys from config file, you'll see:
```
API key found in config file. Consider using environment 
variable {PROVIDER}_API_KEY or ALPHASEEK_API_KEY instead 
for better security.
```

This is expected and encourages best practices while still allowing config file storage for convenience.

---

**Status**: ✅ Fixed (Feb 1, 2026)  
**Impact**: Critical - Enables config file storage option  
**Tests**: All passing
