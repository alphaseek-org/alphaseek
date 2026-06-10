# Skills ID and Display Format Update

**Date:** 2026-02-01  
**Feature:** Updated skill ID prefix and list display format  
**Status:** ⚠️ Superseded

> **Note:** This document describes changes to the installation-based skill system that has been replaced with a **discovery-based approach**. The `--install-skill` and `--uninstall-skill` commands referenced here are **no longer available**. Skills are now automatically discovered from configured paths. See `docs/design/SKILL_MANAGEMENT_ENHANCEMENT.md` for the current approach.

## Summary

Updated the skills system to:
1. Use `skill-` prefix for new skill IDs instead of `install-`
2. Display skill names prominently in the skills list

## Changes Made

### 1. Skill ID Prefix Change

**Before:**
```bash
$ alphaseek --install-skill ./my-skill
[OK] Installed 'install-1769953454.234278' v1.0.0
```

**After:**
```bash
$ alphaseek --install-skill ./my-skill
[OK] Installed 'skill-1769954490.771587' v1.0.0
```

**Implementation:**
- Modified `alphaseek/skills/manager.py` line 153
- Changed temp directory prefix from `install_` to `skill_`
- Skill ID is generated from the temp directory name, so this change affects the final ID

**Code change:**
```python
# Before
temp_dir = self.skills_dir / ".tmp" / f"install_{datetime.now().timestamp()}"

# After
temp_dir = self.skills_dir / ".tmp" / f"skill_{datetime.now().timestamp()}"
```

**Backward compatibility:**
- Existing skills with `install-` prefix remain unchanged
- All operations (list, info, uninstall) work with both prefixes
- No migration needed

### 2. Enhanced Skills List Display

**Before:**
```bash
$ alphaseek --list-skills

Installed skills (3):

[OK] install-1769953454.234278 (v1.0.0)
  A simple test skill for verifying installation
```

**After:**
```bash
$ alphaseek --list-skills

Installed skills (3):

[OK] Test Skill (install-1769953454.234278)
  Version: 1.0.0
  A simple test skill for verifying installation
  Tags: test, example

[OK] run-script (skill-1769954490.771587) [GLOBAL]
  Version: 2.0.0
  Execute Python and shell scripts dynamically
  Tags: flame, execution, scripts
```

**Improvements:**
- ✅ **Skill name** displayed first (more human-readable)
- ✅ **Skill ID** shown in parentheses (for reference/commands)
- ✅ **Version** on separate line for clarity
- ✅ **[GLOBAL]** marker still displayed
- ✅ **Tags** still shown (when present)

**Implementation:**
- Modified `alphaseek/cli.py` cmd_skills_list function
- Changed display format from `{status} {id} (v{version})` to `{status} {name} ({id})`
- Added explicit "Version:" label

**Code change:**
```python
# Before
print(f"{status} {skill.id} (v{skill.metadata.version}){in_global}")
print(f"  {skill.metadata.description}")

# After
print(f"{status} {skill.metadata.name} ({skill.id}){in_global}")
print(f"  Version: {skill.metadata.version}")
print(f"  {skill.metadata.description}")
```

## Benefits

### Better User Experience

**1. More Descriptive IDs:**
- `skill-` prefix clearly indicates it's a skill
- Distinguishes from `install-` (which sounds like a temporary installation state)
- More semantic and intuitive

**2. Human-Readable Lists:**
- Users see meaningful skill names first
- ID is still available for commands
- Easier to identify duplicate skills with same name
- Better for sharing/documentation

**3. Consistent Formatting:**
- Version explicitly labeled
- All skills show same information
- Tags clearly separated

## Examples

### Fresh Installation

```bash
$ alphaseek --install-skill ./weather-skill
Installing skill from: ./weather-skill

[OK] Installed 'skill-1769954490.771587' v1.0.0
  Fetch weather information for locations worldwide
  [OK] Added to global skills (active by default in new sessions)
  [OK] Verified in global skills list

$ alphaseek --list-skills

Installed skills (1):

[OK] Weather (skill-1769954490.771587) [GLOBAL]
  Version: 1.0.0
  Fetch weather information for locations worldwide
  Tags: weather, api, data
```

### Mixed Old and New IDs

```bash
$ alphaseek --list-skills

Installed skills (3):

[OK] Weather (install-1769947657.682506)  # Old skill (backward compatible)
  Version: 1.0.0
  Fetch weather information
  Tags: weather, api

[OK] Test Skill (install-1769953454.234278)  # Old skill
  Version: 1.0.0
  A simple test skill

[OK] run-script (skill-1769954490.771587) [GLOBAL]  # New skill
  Version: 2.0.0
  Execute Python and shell scripts
  Tags: flame, execution, scripts
```

### Using Skills with Commands

```bash
# Skill ID is shown in parentheses for easy reference
$ alphaseek --show-skill skill-1769954490.771587
$ alphaseek --uninstall-skill skill-1769954490.771587

# Both old and new IDs work
$ alphaseek --show-skill install-1769953454.234278  # Still works
```

## Migration Notes

**No migration required!**

- Existing skills continue to work with `install-` prefix
- New installations automatically use `skill-` prefix
- All commands support both ID formats
- No data loss or compatibility issues

**Optional cleanup:**

If you want all skills to use the new prefix:

```bash
# List old skills
$ alphaseek --list-skills | grep "install-"

# For each skill, note the source, then:
$ alphaseek --uninstall-skill install-1769953454.234278
$ alphaseek --install-skill <original-source>
```

But this is **NOT necessary** - the system works perfectly with mixed IDs.

## Technical Details

### ID Generation Process

**Previous flow:**
1. Create temp directory: `.tmp/install_1769953454.234278`
2. Load skill from temp directory
3. Skill ID generated from directory name: `install-1769953454.234278`
4. Move to final location: `skills/install-1769953454-234278/`

**New flow:**
1. Create temp directory: `.tmp/skill_1769954490.771587`
2. Load skill from temp directory
3. Skill ID generated from directory name: `skill-1769954490.771587`
4. Move to final location: `skills/skill-1769954490-771587/`

**Key insight:** The skill ID comes from the temp directory name, so changing the temp directory prefix changes the final ID.

### Display Logic

**List display order:**
1. Status icon (✓/✗)
2. Skill name (from metadata)
3. Skill ID (in parentheses)
4. Global marker (if applicable)
5. Version (separate line)
6. Description (indented)
7. Tags (if present, indented)

**Implementation:**
```python
status = CHECK if skill.enabled else CROSS
in_global = " [GLOBAL]" if skill.id in global_skills else ""
print(f"{status} {skill.metadata.name} ({skill.id}){in_global}")
print(f"  Version: {skill.metadata.version}")
print(f"  {skill.metadata.description}")
if skill.metadata.tags:
    print(f"  Tags: {', '.join(skill.metadata.tags)}")
```

## Testing Results

✅ **Tested scenarios:**

1. **Fresh skill installation:**
   - ✅ New skills use `skill-` prefix
   - ✅ Skill name displayed in success message
   - ✅ Version shown correctly

2. **Skills list display:**
   - ✅ Names displayed prominently
   - ✅ IDs shown in parentheses
   - ✅ Version labeled explicitly
   - ✅ Tags displayed correctly
   - ✅ [GLOBAL] marker still works

3. **Backward compatibility:**
   - ✅ Old skills with `install-` prefix still listed
   - ✅ Old skills can be uninstalled
   - ✅ Old skills show info correctly
   - ✅ Mixed old/new skills display properly

4. **Commands with IDs:**
   - ✅ `--show-skill skill-<id>` works
   - ✅ `--uninstall-skill skill-<id>` works
   - ✅ `--show-skill install-<id>` still works

## Files Modified

1. **`alphaseek/skills/manager.py`:**
   - Line 153: Changed temp directory prefix from `install_` to `skill_`

2. **`alphaseek/cli.py`:**
   - Lines 640-644: Updated list display format
   - Show skill name first, ID in parentheses
   - Added explicit "Version:" label

## Future Enhancements

Potential improvements for v2.0:

1. **Custom skill IDs:**
   - Allow users to specify custom IDs during installation
   - Use skill name as ID (e.g., `weather` instead of `skill-1234`)
   - Handle conflicts and collisions

2. **Semantic versioning in IDs:**
   - Include version in ID: `weather-v1.0.0`
   - Allow multiple versions side-by-side

3. **Categorized IDs:**
   - Use category/name format: `api/weather`, `tools/calculator`
   - Already partially supported (see loader.py)

4. **Short IDs:**
   - Generate short, memorable IDs
   - Use name slugification: `weather-skill-3f2a`

5. **Enhanced list views:**
   - Table format for better alignment
   - Colored output for status
   - Sortable columns

## Conclusion

These simple changes significantly improve the user experience:

✅ **More intuitive:** Skill names immediately visible  
✅ **Better semantics:** `skill-` prefix clearly indicates purpose  
✅ **Backward compatible:** Existing skills unaffected  
✅ **Easy migration:** No action required from users  
✅ **Minimal code changes:** Two small, focused modifications  

The system now provides a better balance between human-readable names and machine-friendly IDs, making it easier for users to manage their skills while maintaining full programmatic control.

---

**Completed:** 2026-02-01  
**Tested:** Windows 10/11, Python 3.13+  
**Status:** Production Ready ✅
