# Setup Wizard Enhancement

**Date:** 2026-02-02  
**Version:** 0.1.0+  
**Status:** ✅ Implemented

## Overview

Enhanced the `alphaseek --setup` command with modern interactive UI featuring arrow key navigation and smart defaults.

## What Changed

### Before
- Manual input of numbers (1, 2, 3, etc.) for all selections
- No visual feedback during selection
- No current configuration awareness
- Plain text prompts

### After
- **Arrow key navigation** (↑↓) for all selection menus
- **Visual selection indicators** with highlighting
- **Smart defaults** - Current configuration pre-selected
- **Modern UI** using `questionary` library
- **Graceful cancellation** with Ctrl+C

## Technical Implementation

### New Dependency
```toml
dependencies = [
    ...
    "questionary>=2.0.0",
]
```

### Enhanced Components

#### 1. Provider Selection
```python
provider = questionary.select(
    "Choose your provider:",
    choices=[
        Choice("OpenAI (GPT-4, GPT-3.5)", value="openai"),
        Choice("Kimi/Moonshot AI (moonshot-v1 models)", value="kimi"),
        # ...
    ],
    default=config.provider,  # Pre-select current provider
    use_arrow_keys=True,
).ask()
```

**Features:**
- Arrow keys to navigate
- Current provider pre-selected
- Visual highlighting
- Ctrl+C to cancel

#### 2. Model Selection
```python
model_choice = questionary.select(
    "Choose a model:",
    choices=model_choices,
    default=config.model,  # Pre-select current model
    use_arrow_keys=True,
).ask()
```

**Features:**
- Arrow keys to browse models
- Current model pre-selected
- Recommended models marked
- Works with all providers

#### 3. API Key Input
```python
api_key = questionary.password(
    f"{env_var}:",
    default=config.api_key,  # Pre-fill current key (masked)
).ask()
```

**Features:**
- Secure password input (masked)
- Current key pre-filled
- Validation on submit

#### 4. Storage Selection
```python
storage_choice = questionary.select(
    "Where should we store your API key?",
    choices=[
        Choice("System keyring (Most secure - recommended)", value="1"),
        Choice("Config file at ~/.alphaseek/config.toml", value="2"),
        Choice("Don't save (use environment variable)", value="3"),
    ],
    default=default_storage,  # Smart default based on current config
    use_arrow_keys=True,
).ask()
```

**Features:**
- Arrow keys to select storage
- Smart detection of current storage method
- Security recommendations

#### 5. Functions Configuration
```python
function_choice = questionary.select(
    "Enable built-in functions?",
    choices=[
        Choice("Yes (Recommended)", value="1"),
        Choice("No (Safer but limits AI)", value="2"),
    ],
    default="1" if config.builtin_functions_enabled else "2",
    use_arrow_keys=True,
).ask()
```

**Features:**
- Arrow keys for yes/no
- Current setting pre-selected
- Clear recommendations

#### 6. Filesystem Access Mode
```python
access_mode = questionary.select(
    "Choose filesystem access mode:",
    choices=[
        Choice("Read/Write (AI can read and write files)", value="1"),
        Choice("Read-only (AI can only read files, safer)", value="2"),
    ],
    default="2" if config.filesystem_read_only else "1",
    use_arrow_keys=True,
).ask()
```

**Features:**
- Arrow keys for access mode
- Current mode pre-selected
- Security context

#### 7. Yes/No Confirmations
```python
change_base = questionary.confirm(
    "Change base path?",
    default=False,
).ask()
```

**Features:**
- Simple y/n prompts
- Sensible defaults
- Clear labeling

## User Experience Improvements

### 1. Arrow Key Navigation
- **↑** Move selection up
- **↓** Move selection down
- **Enter** Confirm selection
- **Ctrl+C** Cancel setup

### 2. Visual Feedback
- Highlighted current selection
- Clear option labels
- Descriptive help text
- Progress indicators

### 3. Smart Defaults
- Load existing configuration
- Pre-select current values
- Detect storage method
- Infer best defaults

### 4. Error Handling
- Graceful cancellation
- Clear error messages
- Input validation
- Retry on failure

## Files Modified

1. **pyproject.toml**
   - Added `questionary>=2.0.0` dependency

2. **alphaseek/cli.py** (cmd_setup function)
   - Replaced all `input()` calls with `questionary` methods
   - Added current config loading for defaults
   - Added cancellation handling
   - Enhanced validation

3. **CHANGELOG.md**
   - Documented the enhancement

4. **README.md**
   - Updated setup description
   - Added arrow key navigation mention
   - Added feature details

## Usage Examples

### First Time Setup
```bash
$ alphaseek --setup
Welcome to Alphaseek! Let's set up your AI assistant.
============================================================

Step 1: Select your LLM provider
? Choose your provider: (Use arrow keys)
 ❯ OpenAI (GPT-4, GPT-3.5)
   Kimi/Moonshot AI (moonshot-v1 models)
   Anthropic (Claude) [Coming soon]
   Custom (OpenAI-compatible API)
```

### Re-running Setup (Existing Config)
```bash
$ alphaseek --setup
Welcome to Alphaseek! Let's set up your AI assistant.
============================================================

Step 1: Select your LLM provider
? Choose your provider: (Use arrow keys)
   OpenAI (GPT-4, GPT-3.5)
 ❯ Kimi/Moonshot AI (moonshot-v1 models)  # Current provider pre-selected
   Anthropic (Claude) [Coming soon]
   Custom (OpenAI-compatible API)
```

## Testing

### Manual Testing Checklist

- [x] Fresh install (no existing config)
- [x] Re-running with existing config
- [x] Provider selection with arrow keys
- [x] Model selection with arrow keys
- [x] API key input (masked)
- [x] Storage selection
- [x] Functions enable/disable
- [x] Filesystem mode selection
- [x] Base path change confirmation
- [x] Ctrl+C cancellation at each step
- [x] Invalid API key validation
- [x] Config persistence

### Test Scenarios

1. **First Time User**
   - No existing config
   - All defaults should be reasonable
   - Clear guidance at each step

2. **Existing User**
   - Current config loaded
   - Current values pre-selected
   - Easy to change settings

3. **Power User**
   - Arrow keys for speed
   - Skip through with Enter
   - Fast configuration updates

## Benefits

### For Users
1. **Faster Setup** - Arrow keys are faster than typing
2. **Fewer Errors** - Selection vs manual input
3. **Better UX** - Modern, interactive interface
4. **Clear Context** - See all options at once
5. **Smart Defaults** - Current config preserved

### For Developers
1. **Better Code** - Cleaner than manual parsing
2. **Validation** - Built-in by questionary
3. **Maintainability** - Easier to add new options
4. **Consistency** - All prompts use same style

## Migration Notes

### Breaking Changes
None - fully backward compatible.

### Fallback
If `questionary` is not installed, shows clear error:
```
Error: questionary package not installed
Install it with: pip install questionary
```

Users can install with:
```bash
uv sync
# or
pip install -e ".[all]"
```

## Future Enhancements

Possible future improvements:
1. **Auto-detection** - Detect available providers automatically
2. **API Key Validation** - Test key during setup
3. **Theme Customization** - Allow color scheme selection
4. **Multi-select** - For function enable/disable
5. **Search/Filter** - For long model lists
6. **Progress Bar** - For multi-step setup
7. **Setup Profiles** - Save/load configuration profiles

## Related Documentation

- `alphaseek/cli.py` - Implementation
- `CHANGELOG.md` - Version history
- `README.md` - User documentation
- `pyproject.toml` - Dependencies

## References

- **questionary**: https://github.com/tmbo/questionary
- **prompt_toolkit**: https://github.com/prompt-toolkit/python-prompt-toolkit (used by questionary)

---

**Summary:** Enhanced setup wizard with arrow key navigation, smart defaults, and modern interactive UI using questionary library. Fully backward compatible with graceful fallback.
