# CLI Parameter Naming Convention Update

**Date:** 2026-02-04  
**Status:** ⚠️ Partially Superseded

> **Note:** The `--install-skill` and `--uninstall-skill` commands mentioned in this document have been **removed**. Alphaseek now uses a discovery-based approach where skills are automatically loaded from configured paths. See `docs/design/SKILL_MANAGEMENT_ENHANCEMENT.md` for the current approach.

## Summary

Updated all CLI parameters to follow consistent naming conventions, avoiding the `--noun-verb` anti-pattern in favor of `--verb-noun`, `--verb`, `--noun`, or `--noun-noun` patterns.

## Motivation

CLI parameters should follow standard Unix/GNU conventions where action-based flags use the `--verb-noun` pattern (e.g., `--list-files`, `--show-config`) rather than `--noun-verb` (e.g., `--files-list`). This improves consistency and matches user expectations.

## Changes Made

### Renamed Parameters

| Old Parameter | New Parameter | Pattern |
|--------------|---------------|---------|
| `--skills-list` | `--list-skills` | verb-noun ✓ |
| `--skills-install` | `--install-skill` | verb-noun ✓ |
| `--skills-uninstall` | `--uninstall-skill` | verb-noun ✓ |
| `--skills-info` | `--show-skill` | verb-noun ✓ |
| `--skills-create` | `--create-skill` | verb-noun ✓ |
| `--skills-force` | `--force` | verb ✓ |
| `--skills-keep-global` | `--keep-global` | verb-adj ✓ |

### Unchanged Parameters (Already Correct)

**Configuration:**
- `--setup` (verb) ✓
- `--show-config` (verb-noun) ✓
- `--validate-api-key` (verb-noun-noun) ✓

**Session Management:**
- `--session` (noun) ✓
- `--new` (adj) ✓
- `--list-sessions` (verb-noun) ✓
- `--clean-sessions` (verb-noun) ✓
- `--older-than` (adj-prep) ✓
- `--export` (verb) ✓
- `--output` (noun) ✓

**Provider:**
- `--provider` (noun) ✓
- `--model` (noun) ✓
- `--list-models` (verb-noun) ✓

**Skills (Modifiers):**
- `--skills-category` (noun-noun) ✓
- `--skills-enabled-only` (noun-adj-adv) ✓
- `--skills-no-global` (noun-neg-adj) ✓
- `--skills-global` (noun-adj) ✓

**Logging:**
- `--show-logs` (verb-noun) ✓
- `--log-lines` (noun-noun) ✓
- `--log-path` (noun-noun) ✓
- `--clean-logs` (verb-noun) ✓
- `--log-older-than` (noun-adj-prep) ✓

**General:**
- `--verbose` / `-v` (adj) ✓

## Files Updated

### Code

1. **`alphaseek/cli.py`**
   - Updated parameter definitions in `parse_args()`
   - Updated help text references
   - Updated error messages
   - Updated command dispatching (changed `skills_list` to `list_skills` in dest)

### Documentation

2. **`docs/design/SKILLS_IMPLEMENTATION_SUMMARY.md`**
   - Updated CLI commands section
   - Updated all usage examples
   - Updated manual validation steps

3. **`docs/design/SKILLS_DUPLICATE_DETECTION.md`**
   - Updated all command examples
   - Updated force flag documentation

4. **`docs/design/SKILLS_ID_AND_DISPLAY_UPDATE.md`**
   - Updated all command examples

5. **`docs/design/SKILLS_GLOBAL_REFACTORING.md`**
   - Updated all command examples

6. **`docs/bugs/WEATHER_SKILL_NO_RESPONSE_FIX.md`**
   - Updated command examples

## Naming Convention Rules

### Preferred Patterns

1. **`--verb-noun`** - For actions on objects
   - Examples: `--list-sessions`, `--show-config`, `--create-skill`
   
2. **`--verb`** - For simple actions
   - Examples: `--setup`, `--export`, `--force`
   
3. **`--noun`** - For value parameters
   - Examples: `--session`, `--model`, `--provider`
   
4. **`--noun-noun`** - For object properties
   - Examples: `--log-path`, `--log-lines`

### Anti-Pattern to Avoid

❌ **`--noun-verb`** - Avoid this pattern
- Bad examples: `--sessions-list`, `--config-show`, `--skill-create`

## Migration Notes

- **No backward compatibility maintained** - Old parameter names removed entirely
- Users must update scripts and documentation to use new parameter names
- All references in codebase and documentation have been updated

## Verification

All 30 CLI parameters now follow correct naming conventions:

```bash
# List all parameters
alphaseek --help

# Verify no old parameter names remain
grep -r "skills-\(list\|install\|uninstall\|info\|create\|force\|keep-global\)" .
# Result: No matches found ✓
```

## Impact

- **Breaking change** for users with existing scripts using old parameter names
- Improved consistency across CLI interface
- Better alignment with Unix/GNU conventions
- Easier to remember and predict parameter names

## Examples

### Before

```bash
alphaseek --skills-list
alphaseek --skills-install ./my-skill
alphaseek --skills-info my-skill
alphaseek --skills-install ./skill --skills-force
alphaseek --skills-uninstall my-skill --skills-keep-global
```

### After

```bash
alphaseek --list-skills
alphaseek --install-skill ./my-skill
alphaseek --show-skill my-skill
alphaseek --install-skill ./skill --force
alphaseek --uninstall-skill my-skill --keep-global
```

## Testing

### Manual Testing

```bash
# Test all renamed parameters
alphaseek --list-skills
alphaseek --install-skill examples/test-skill
alphaseek --show-skill test/test-skill
alphaseek --uninstall-skill test/test-skill
alphaseek --create-skill "Test" --skills-category test
alphaseek --install-skill ./skill --force
alphaseek --uninstall-skill my-skill --keep-global
```

### Help Text Verification

```bash
# Verify help displays new parameter names
alphaseek --help
```

## Related Documentation

- Main CLI implementation: `alphaseek/cli.py`
- Skills documentation: `docs/design/SKILLS_IMPLEMENTATION_SUMMARY.md`
- Project structure: `AGENTS.md`

---

**Status:** ✅ All changes complete and verified  
**Version:** Ready for next release
