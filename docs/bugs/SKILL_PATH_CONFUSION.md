# Fix: DeepSeek Skill Path Confusion

**Date:** 2026-02-02  
**Status:** Fixed  
**Severity:** High (DeepSeek cannot find skill files)

## Problem

DeepSeek was confused about how to read skill documentation:
1. System prompt showed absolute paths like `/Users/klausm/workspace/src/xflops.io/alphaseek/skills/weather/SKILL.md`
2. DeepSeek would say "I'm restricted to the alphaseek project directory"
3. DeepSeek would try to read the directory `/Users/klausm/workspace/src/xflops.io/alphaseek/` instead of the file
4. Function call would fail with "Path is not a file"

### Example Error

```
[read_fs] Path is not a file: /Users/klausm/workspace/src/xflops.io/alphaseek
```

## Root Cause

The system prompt was unclear about:
1. **Which path to use** - Showed absolute path but didn't explain it clearly
2. **How to call the function** - No example of the exact function call syntax
3. **Path accessibility** - DeepSeek thought it was "restricted" to the directory

## Solution

### Improved System Prompt

Changed the skill section in `_build_system_prompt()` to provide:

1. **Relative paths** - More intuitive and clearer
   - Before: `/Users/klausm/workspace/src/xflops.io/alphaseek/skills/weather/SKILL.md`
   - After: `skills/weather/SKILL.md`

2. **Exact function call syntax** - No ambiguity
   - Added: `Use read_fs(path="skills/weather/SKILL.md") to read it`

3. **Clearer instructions**
   - "immediately read the skill's SKILL.md file"
   - "The paths shown above are ready to use"
   - "just call `read_fs(path=\"<path>\")`"

### Code Changes

**File: `alphaseek/agent.py`**

```python
# Before:
skills_section += f"**To learn more:** Use `read_fs` to read the skill documentation at `{skill_md_path}`\n\n"

# After:
try:
    relative_path = skill_md_path.relative_to(Path.cwd())
    skills_section += f"**Documentation:** `{relative_path}` - Use `read_fs(path=\"{relative_path}\")` to read it\n\n"
except ValueError:
    skills_section += f"**Documentation:** `{skill_md_path}` - Use `read_fs(path=\"{skill_md_path}\")` to read it\n\n"
```

Also improved usage guidelines:
```python
skills_section += "**Usage Guidelines:**\n"
skills_section += "- When a task matches a skill's purpose, **immediately** read the skill's SKILL.md file using `read_fs`\n"
skills_section += "- The paths shown above are ready to use - just call `read_fs(path=\"<path>\")`\n"
skills_section += "- Follow the instructions in the skill documentation exactly\n"
```

## Verification

Test that DeepSeek now correctly reads skill files:

```bash
alphaseek
> What's the weather in Hangzhou?
```

Expected behavior:
1. ✅ DeepSeek sees: `read_fs(path="skills/weather/SKILL.md")`
2. ✅ DeepSeek calls: `read_fs(path="skills/weather/SKILL.md")`
3. ✅ Function succeeds and returns skill content
4. ✅ DeepSeek follows skill instructions to get weather

## Files Changed

1. **`alphaseek/agent.py`**
   - Added `from pathlib import Path` import
   - Modified skill documentation section to use relative paths
   - Updated usage guidelines to be more explicit
   - Added exact function call syntax in prompt

## Related Fixes

This fix works together with:
- `FILESYSTEM_SKILLS_ACCESS.md` - Ensures `read_fs` can access skill files
- `DEEPSEEK_TEXT_FUNCTION_CALLS.md` - Ensures function calls work properly
- `DEEPSEEK_FUNCTION_NAME_FIX.md` - Function names are compatible with DeepSeek
