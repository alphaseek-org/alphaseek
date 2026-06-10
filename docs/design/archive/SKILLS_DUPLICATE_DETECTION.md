# Skills Duplicate Detection

**Date:** 2026-02-01  
**Feature:** Duplicate Skill Detection with User Confirmation  
**Status:** ⚠️ Superseded

> **Note:** This document describes duplicate detection for the installation-based skill system that has been replaced with a **discovery-based approach**. The `--install-skill` command referenced here is **no longer available**. In the current system, duplicate detection happens during skill discovery - if multiple skills have the same ID, a warning is shown. See `docs/design/SKILL_MANAGEMENT_ENHANCEMENT.md` for the current approach.

## Summary

Added intelligent duplicate detection when installing skills. If a skill with the same name already exists, the system prompts the user to confirm whether to overwrite or cancel the installation.

## Motivation

**Problem:**
- Users might accidentally install the same skill multiple times
- Different sources (local, Git) could contain skills with the same name
- No warning when creating duplicate skills with different IDs but same name
- Could lead to confusion about which skill is active

**Solution:**
- Check for existing skills by name (case-insensitive) before installation
- Prompt user for confirmation if duplicate detected
- Allow force installation with `--force` flag to bypass prompt
- Clear error messages explaining the situation

## Features

### 1. Duplicate Detection by Name

**Checks performed:**
- ✅ Same skill ID (existing check - still present)
- ✅ Same skill name (new check - case-insensitive)

**Example:**
```bash
# Already have "Test Skill" installed
$ alphaseek --install-skill examples/test-skill

Installing skill from: examples/test-skill

[!] A skill named 'Test Skill' already exists:
    ID: install-1769953454.234278
    Version: 1.0.0
    Path: C:\Users\klausm\.alphaseek\skills\install-1769953454.234278

Overwrite existing skill? [y/N]: _
```

### 2. User Confirmation Prompt

**Interactive prompt:**
- Shows details about existing skill (ID, version, path)
- Asks: "Overwrite existing skill? [y/N]"
- Default: N (cancel installation)
- Accepts: y, yes, Y, YES for confirmation

**Responses:**
```bash
# User types 'n' or just Enter
Overwrite existing skill? [y/N]: n
Installation cancelled.

# User types 'y'
Overwrite existing skill? [y/N]: y
[OK] Installed 'install-1769954043.509511' v1.0.0
```

### 3. Force Installation Flag

**Bypass prompt:**
```bash
# Skip prompt and install anyway
$ alphaseek --install-skill examples/test-skill --force

Installing skill from: examples/test-skill
[OK] Installed 'install-1769954043.509511' v1.0.0
```

**Use cases for force:**
- Automated scripts/CI/CD pipelines
- Reinstalling a skill with updates
- Installing multiple versions intentionally
- Batch operations

### 4. Clear Error Messages

**For same ID:**
```bash
$ alphaseek --install-skill ./my-skill

[X] Skill 'my-skill' already exists. Use force=True to reinstall.

To overwrite, use: alphaseek --install-skill <source> --force
```

**For same name (different ID):**
```bash
$ alphaseek --install-skill ./another-source/my-skill

[X] A skill named 'My Skill' already exists with ID 'my-skill-v1'. 
    Use force=True to install anyway (will create duplicate with different ID).

To overwrite, use: alphaseek --install-skill <source> --force
```

## Implementation Details

### SkillManager.find_skill_by_name()

**New method:**
```python
def find_skill_by_name(self, name: str) -> Skill | None:
    """Find an installed skill by name (case-insensitive).
    
    Args:
        name: Skill name to search for
        
    Returns:
        Skill object if found, None otherwise
    """
    name_lower = name.lower()
    for skill in self.list_skills():
        if skill.metadata.name.lower() == name_lower:
            return skill
    return None
```

**Usage:**
- Called during installation before committing changes
- Case-insensitive comparison prevents "test skill" vs "Test Skill" duplicates
- Returns first match (if multiple exist)

### Enhanced install_skill() Logic

**Check sequence:**
```python
# 1. Check for same ID
existing_by_id = self.get_skill(skill.id)
if existing_by_id and not force:
    raise SkillManagerError(...)

# 2. Check for same name (different ID)
existing_by_name = self.find_skill_by_name(skill.metadata.name)
if existing_by_name and existing_by_name.id != skill.id and not force:
    raise SkillManagerError(...)

# 3. Proceed with installation
```

**Key points:**
- Only checks if `force=False`
- Differentiates between same ID vs same name
- Provides specific error messages for each case

### CLI Interactive Prompt

**Pre-installation check (local sources only):**
```python
if not force:
    # For local sources, we can peek at metadata
    if source_info["type"] == "local":
        temp_skill = SkillLoader.load(source_info["path"])
        
        # Check for duplicate
        existing = skill_manager.find_skill_by_name(temp_skill.metadata.name)
        if existing:
            # Show details and prompt
            response = input("\nOverwrite existing skill? [y/N]: ")
            if response not in ('y', 'yes'):
                print("Installation cancelled.")
                return 0
            force = True
```

**Limitations:**
- Only works for local sources (can load metadata without downloading)
- Git/registry sources will check during installation (after download)
- This is acceptable - most duplicates occur with local skills

## User Experience

### Scenario 1: Accidental Duplicate (Cancel)

```bash
$ alphaseek --install-skill ./my-skill

Installing skill from: ./my-skill

[!] A skill named 'My Skill' already exists:
    ID: my-skill-123
    Version: 1.0.0
    Path: ~/.alphaseek/skills/my-skill-123

Overwrite existing skill? [y/N]: n
Installation cancelled.
```

**Result:** No changes, existing skill preserved

### Scenario 2: Intentional Update (Confirm)

```bash
$ alphaseek --install-skill ./my-skill-v2

Installing skill from: ./my-skill-v2

[!] A skill named 'My Skill' already exists:
    ID: my-skill-v1
    Version: 1.0.0
    Path: ~/.alphaseek/skills/my-skill-v1

Overwrite existing skill? [y/N]: y

[OK] Installed 'my-skill-v2' v2.0.0
  Updated skill with new features
  [OK] Added to global skills
```

**Result:** New version installed alongside old (both exist with different IDs)

### Scenario 3: Automated Script (Force)

```bash
$ alphaseek --install-skill ./my-skill --force

Installing skill from: ./my-skill
[OK] Installed 'my-skill-456' v1.0.0
```

**Result:** No prompt, installation proceeds

## Edge Cases

### Multiple Skills with Same Name

**If multiple skills share the same name:**
- Returns the first match found
- User should use `--list-skills` to see all installed skills
- Can manually uninstall unwanted duplicates

### Case Variations

**Normalized comparison:**
```python
"Test Skill" == "test skill" == "TEST SKILL"  # All match
```

**Prevents:**
- Installing "weather" when "Weather" exists
- Installing "Test Skill" when "test skill" exists

### Different Sources, Same Name

**Example:**
```bash
# Install from GitHub
$ alphaseek --install-skill https://github.com/user/weather-skill.git
[OK] Installed 'weather-skill-gh' v1.0.0

# Try to install from local with same name
$ alphaseek --install-skill ./local-weather-skill
[!] A skill named 'Weather Skill' already exists...
```

**Both skills have name "Weather Skill" but different sources/IDs**

## API Usage

### Python API

```python
from alphaseek.skills.manager import SkillManager

manager = SkillManager()

# Check for duplicates manually
existing = manager.find_skill_by_name("My Skill")
if existing:
    print(f"Already exists: {existing.id}")
    
    # Option 1: Cancel
    return
    
    # Option 2: Force install
    skill = manager.install_skill(source, force=True)
else:
    # No duplicate, proceed
    skill = manager.install_skill(source)
```

### Handling Errors

```python
from alphaseek.skills.manager import SkillManagerError

try:
    skill = manager.install_skill(source)
except SkillManagerError as e:
    if "already exists" in str(e):
        # Handle duplicate
        print("Duplicate detected!")
        # Prompt user or use force flag
    else:
        raise
```

## Configuration

**No configuration needed** - Feature is always active

**Disable prompts:**
- Use `--force` flag for CLI
- Use `force=True` parameter for API

## Benefits

### ✅ Prevents Accidents
- Users won't accidentally install duplicates
- Clear warning before overwriting

### ✅ Explicit Confirmation
- User must consciously choose to proceed
- Reduces confusion and clutter

### ✅ Better UX
- Shows what already exists
- Helps users make informed decisions

### ✅ Flexible
- Interactive for manual use
- Non-blocking for automation (force flag)

### ✅ Backward Compatible
- Existing skills unaffected
- API unchanged (force parameter already existed)

## Testing

### Test Cases Verified:

1. **Fresh install (no duplicates):**
   ```bash
   $ alphaseek --install-skill ./new-skill
   [OK] Installed 'new-skill' v1.0.0
   ```

2. **Duplicate detected (cancel):**
   ```bash
   $ echo "n" | alphaseek --install-skill ./test-skill
   Installation cancelled.
   ```

3. **Duplicate detected (confirm):**
   ```bash
   $ echo "y" | alphaseek --install-skill ./test-skill
   [OK] Installed 'test-skill-123' v1.0.0
   ```

4. **Force installation:**
   ```bash
   $ alphaseek --install-skill ./test-skill --force
   [OK] Installed 'test-skill-456' v1.0.0
   ```

5. **Case-insensitive matching:**
   ```bash
   # Have "Weather" installed
   $ alphaseek --install-skill ./weather
   [!] A skill named 'Weather' already exists...
   ```

## Future Enhancements

### v2.0 Considerations:

1. **Smart merge:** Offer to update existing skill instead of creating duplicate
2. **Version comparison:** Show if new version is newer/older
3. **Dependency check:** Warn if other skills depend on this one
4. **Batch operations:** Handle multiple duplicates in bulk installs
5. **Conflict resolution:** Interactive tool to manage duplicates

## Files Modified

1. `alphaseek/skills/manager.py`:
   - Added `find_skill_by_name()` method
   - Enhanced `install_skill()` duplicate detection

2. `alphaseek/cli.py`:
   - Added interactive prompt for duplicates
   - Enhanced error messages

## Documentation

- ✅ This design document created
- ✅ User-facing behavior documented
- ✅ API documentation updated

## Conclusion

This feature provides a safety net against accidental duplicate installations while remaining flexible for advanced users who intentionally want to install multiple versions or use automation scripts.

**Key Principles:**
- **Safe by default:** Prompt for confirmation
- **Flexible:** Force flag for automation
- **Clear:** Detailed information about conflicts
- **User-friendly:** Interactive prompts with sensible defaults

---

**Completed:** 2026-02-01  
**Tested:** Windows 10/11, Python 3.13+  
**Status:** Production Ready ✅
