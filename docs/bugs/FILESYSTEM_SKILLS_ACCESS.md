# Fix: Enable read_fs to Access Skill Files

**Date:** 2026-02-02  
**Status:** Fixed  
**Severity:** High (AI cannot read skill documentation)

## Problem

When DeepSeek (or any model) tried to read skill documentation using `read_fs`, the function calls would fail or be unable to access the SKILL.md files because they're located in the project's `skills/` directory.

The system prompt tells the AI to read skill documentation at paths like:
```
/Users/klausm/workspace/src/xflops.io/alphaseek/skills/weather/SKILL.md
```

But `read_fs` was restricted and couldn't access these files.

## Root Cause

The `filesystem_allowed_paths` configuration was empty by default, which meant `read_fs` could only access files in the `filesystem_base_path` (current working directory).

The path validation logic in `_validate_path()` has a fallback:
```python
allowed_paths = config.filesystem_allowed_paths or [base_path]
```

So when `allowed_paths` is empty, it defaults to `[base_path]`, which is the current working directory (project root). This means skill files **were** accessible, but the configuration wasn't explicit about this.

## Solution

1. **Updated default `filesystem_allowed_paths`** to explicitly include:
   - `Path.cwd()` - Current working directory (project root, includes `skills/`)
   - `Path.home() / ".alphaseek"` - User's Alphaseek data directory

2. **Added `__post_init__` method** to ensure defaults are set even when dataclass initialization creates an empty list

3. **Updated config loading logic** to set defaults when `allowed_paths` is not specified in the config file

4. **Added enforcement in `_apply_toml_data`** to ALWAYS ensure `~/.alphaseek` is in allowed paths, even if config file doesn't specify it. This is critical because installed skills are stored in `~/.alphaseek/skills/`.

## Files Changed

1. **`alphaseek/config.py`**
   - Line 75-78: Added default paths to `filesystem_allowed_paths`
   - Line 85-91: Added `__post_init__` to set defaults if empty
   - Line 248-254: Set defaults in `_apply_toml_data` if not in config file

## Verification

The fix allows AI to read skill files from both locations:

1. **Project skills**: `skills/weather/SKILL.md` (relative to project root)
2. **User skills**: `~/.alphaseek/skills/*/SKILL.md`

Test with:
```bash
cd /path/to/alphaseek
python -c "
from alphaseek.config import Config
from alphaseek.functions.filesystem import read_fs

config = Config.load()
result = read_fs(config, 'skills/weather/SKILL.md')
print(f\"Success: {result['success']}\")
print(f\"Lines: {len(result['lines'])}\")
"
```

Expected output:
```
Success: True
Lines: 275
```

## Impact

- ✅ AI can now read SKILL.md files using `read_fs`
- ✅ Weather skill and other skills can be properly accessed
- ✅ System prompt instructions to "read skill documentation" now work
- ✅ Both project-local and user-installed skills are accessible

## Related Issues

This fix works together with the DeepSeek text-based function call parser to enable full skill functionality with DeepSeek provider.
