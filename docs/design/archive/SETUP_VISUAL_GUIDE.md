# Setup Wizard Visual Guide

**Date:** 2026-02-02  
**Version:** 0.1.0+

## Three Ways to Configure Alphaseek

### 1. 🖥️ Full-Screen Setup (Recommended - NEW!)

**Command:** `alphaseek --setup` or `alphaseek --setup-ui`

```
┌────────────────────────────────────────────────────────────┐
│               🔥 Alphaseek Setup Wizard                     │
├────────────────────────────────────────────────────────────┤
│                                                            │
│  ┌──────────────────────────────────────────────────────┐ │
│  │ Step 1: Select LLM Provider                         │ │
│  │ Choose which AI provider you want to use            │ │
│  │                                                      │ │
│  │   ○ OpenAI (GPT-4, GPT-3.5)                        │ │
│  │   ● Kimi/Moonshot AI (moonshot-v1 models) ← Current│ │
│  │   ○ Anthropic (Claude) [Coming soon]               │ │
│  │   ○ Custom (OpenAI-compatible API)                 │ │
│  └──────────────────────────────────────────────────────┘ │
│                                                            │
│  ┌──────────────────────────────────────────────────────┐ │
│  │ Step 2: API Key                                     │ │
│  │ Enter your API key (will be masked)                 │ │
│  │                                                      │ │
│  │ [sk-********************************************]    │ │
│  └──────────────────────────────────────────────────────┘ │
│                                                            │
│  ┌──────────────────────────────────────────────────────┐ │
│  │ Step 3: Select Model                                │ │
│  │ Choose the model to use                             │ │
│  │                                                      │ │
│  │   ● kimi-k2.5 [Recommended] ← Current              │ │
│  │   ○ kimi-k2                                         │ │
│  │   ○ moonshot-v1-8k                                  │ │
│  │   ○ moonshot-v1-32k                                 │ │
│  └──────────────────────────────────────────────────────┘ │
│                                                            │
│  ┌──────────────────────────────────────────────────────┐ │
│  │ Step 4: API Key Storage                             │ │
│  │ Where should we store your API key?                 │ │
│  │                                                      │ │
│  │   ● System keyring (Most secure - recommended)     │ │
│  │   ○ Config file at ~/.alphaseek/config.toml         │ │
│  │   ○ Don't save (use environment variable)          │ │
│  └──────────────────────────────────────────────────────┘ │
│                                                            │
│  ┌──────────────────────────────────────────────────────┐ │
│  │ Step 5: Built-in Functions                          │ │
│  │ Enable AI to read/write files on your system?      │ │
│  │                                                      │ │
│  │   ● Yes (Recommended - AI can read/write in dirs)  │ │
│  │   ○ No (Safer but limits AI capabilities)          │ │
│  └──────────────────────────────────────────────────────┘ │
│                                                            │
│  ┌──────────────────────────────────────────────────────┐ │
│  │ Step 6: Filesystem Access Mode                      │ │
│  │ Choose filesystem permissions                        │ │
│  │                                                      │ │
│  │   ● Read/Write (AI can read and write files)       │ │
│  │   ○ Read-only (AI can only read files, safer)      │ │
│  └──────────────────────────────────────────────────────┘ │
│                                                            │
│                                                            │
│           [ Save & Start ]      [ Cancel ]                │
│                                                            │
├────────────────────────────────────────────────────────────┤
│ ^C Quit │ ESC Cancel │ TAB Navigate │ ↑↓ Select          │
└────────────────────────────────────────────────────────────┘
```

**Features:**
- ✅ See **all steps at once** in organized panels
- ✅ **Beautiful borders** and color-coded sections
- ✅ **Current values pre-selected** automatically
- ✅ **Tab to navigate** between sections
- ✅ **Arrow keys** to select options
- ✅ **Escape or Ctrl+C** to cancel
- ✅ Professional, **immersive experience**

---

### 2. ⚡ Simple Interactive Setup

**Command:** `alphaseek --setup-simple`

```
Welcome to Alphaseek! Let's set up your AI assistant.
============================================================

Step 1: Select your LLM provider
? Choose your provider: (Use arrow keys)
 ❯ OpenAI (GPT-4, GPT-3.5)
   Kimi/Moonshot AI (moonshot-v1 models)
   Anthropic (Claude) [Coming soon]
   Custom (OpenAI-compatible API)

[After selection...]

Step 2: Enter your OpenAI API key
You can get an API key from: https://platform.openai.com/api-keys
? OPENAI_API_KEY: ********

[After entry...]

Step 3: Select a model
? Choose a model: (Use arrow keys)
 ❯ gpt-4o [Recommended]
   gpt-4-turbo
   gpt-4
   gpt-3.5-turbo

[Continue through steps...]
```

**Features:**
- ✅ Line-by-line **questionary** prompts
- ✅ Arrow keys for selection
- ✅ Current config pre-selected
- ✅ Faster for experienced users
- ✅ Works in any terminal

---

### 3. 📝 Manual Config File

**File:** `~/.alphaseek/config.toml`

```toml
# Alphaseek Configuration
provider = "openai"
model = "gpt-4o"
api_key = "sk-..."

[skills]
enabled = true
global = ["weather", "search"]

[functions]
builtin_enabled = true
filesystem_base_path = "/Users/username"
filesystem_read_only = false
filesystem_allowed_paths = ["."]
```

**Features:**
- ✅ Direct file editing
- ✅ Full control
- ✅ Version controllable (without secrets)
- ✅ Fastest for power users

---

## Comparison Matrix

| Feature | Full-Screen | Simple | Manual |
|---------|------------|--------|--------|
| **Visual Appeal** | ⭐⭐⭐⭐⭐ | ⭐⭐⭐ | ⭐ |
| **Beginner-Friendly** | ⭐⭐⭐⭐⭐ | ⭐⭐⭐⭐ | ⭐⭐ |
| **See All Options** | ✅ All at once | ❌ One at a time | ✅ If you know TOML |
| **Current Config Shown** | ✅ Highlighted | ✅ Pre-selected | ❌ Must remember |
| **Input Validation** | ✅ Real-time | ✅ On submit | ❌ Manual |
| **Professional Look** | ⭐⭐⭐⭐⭐ | ⭐⭐⭐ | ⭐⭐ |
| **Speed (First Time)** | ⭐⭐⭐⭐ | ⭐⭐⭐⭐ | ⭐⭐ |
| **Speed (Updates)** | ⭐⭐⭐⭐ | ⭐⭐⭐⭐ | ⭐⭐⭐⭐⭐ |
| **Error Prevention** | ⭐⭐⭐⭐⭐ | ⭐⭐⭐⭐ | ⭐⭐ |

---

## When to Use Each

### Use Full-Screen Setup When:
- ✅ First time configuring Alphaseek
- ✅ Want to see all options at once
- ✅ Prefer visual, guided experience
- ✅ Need to update multiple settings
- ✅ Want professional appearance
- ✅ Unsure what values to use

### Use Simple Setup When:
- ✅ Quick config changes
- ✅ Terminal doesn't support full-screen
- ✅ Prefer line-by-line flow
- ✅ Running via SSH
- ✅ Screen reader or accessibility needs
- ✅ Automation scripts

### Use Manual Config When:
- ✅ Expert user who knows TOML
- ✅ Copying config from documentation
- ✅ Version control requirements
- ✅ Bulk updates needed
- ✅ Debugging configuration
- ✅ Fastest possible updates

---

## Full-Screen Setup Flow

### 1. Launch
```bash
$ alphaseek --setup
```

### 2. Full Screen Appears
- Terminal clears
- Setup wizard fills screen
- All steps visible
- Header and footer shown

### 3. Navigate
- **Tab** to move between sections
- **↑↓** to select radio options
- **Type** in input fields
- **Enter** to submit

### 4. Configure
- Provider → Updates model list automatically
- API Key → Masked for security
- Model → Filtered by provider
- Storage → Keyring (recommended)
- Functions → Enable/disable
- Filesystem → Read-only or read/write

### 5. Save
- Click "Save & Start" button
- Validation runs
- Config saved
- Success message shown

### 6. Exit
- Screen clears
- Returns to normal terminal
- Ready to use Alphaseek!

---

## Visual Elements Explained

### Panel Structure
```
┌─────────────────────────────────┐
│ Step N: Title                   │  ← Blue border, yellow title
│ Description text here           │  ← Gray description
│                                 │
│   ● Selected option            │  ← Filled circle
│   ○ Unselected option          │  ← Empty circle
└─────────────────────────────────┘
```

### Radio Button States
- `●` - **Selected** (filled circle)
- `○` - **Unselected** (empty circle)
- `[Current]` - **Current value** (when re-configuring)
- `[Recommended]` - **Suggested option**

### Input Field
```
┌─────────────────────────────────┐
│ [sk-************************]  │  ← Masked password
└─────────────────────────────────┘

┌─────────────────────────────────┐
│ [text input here              ]│  ← Regular input
└─────────────────────────────────┘
```

### Buttons
```
[ Save & Start ]  ← Primary button (blue)
[ Cancel ]        ← Default button (gray)
```

### Notifications
```
✓ Configuration saved successfully!    (Green)
⚠ Warning: Using plain text storage    (Yellow)
✗ Error: Invalid API key format        (Red)
```

---

## Keyboard Navigation Reference

### Movement
| Key | Action |
|-----|--------|
| **Tab** | Next field/section |
| **Shift+Tab** | Previous field/section |
| **↑** | Previous option in radio group |
| **↓** | Next option in radio group |

### Actions
| Key | Action |
|-----|--------|
| **Enter** | Confirm selection / Submit form |
| **Space** | Toggle radio button |
| **Escape** | Cancel setup |
| **Ctrl+C** | Quit immediately |

### In Text Fields
| Key | Action |
|-----|--------|
| **←→** | Move cursor |
| **Home** | Start of line |
| **End** | End of line |
| **Backspace** | Delete previous character |
| **Delete** | Delete next character |

---

## Color Scheme

### Primary Colors
- 🔵 **Blue** - Borders, highlights, primary buttons
- 🟡 **Yellow** - Step titles, accents
- ⚪ **White/Gray** - Text, backgrounds
- 🟢 **Green** - Success messages, valid inputs
- 🔴 **Red** - Errors, invalid inputs
- 🟠 **Orange** - Warnings, cautions

### Text Styles
- **Bold** - Titles, labels, important text
- *Italic* - Help text, hints
- Dim/Muted - Descriptions, secondary info

---

## Tips & Tricks

### 💡 Pro Tips

1. **Quick Navigation**
   - Hold Tab to cycle through sections quickly
   - Use arrow keys to scan options

2. **Current Values**
   - Current config is always pre-selected
   - Press Enter to keep existing values

3. **Cancellation**
   - Escape at any time to cancel
   - No changes saved until you click "Save & Start"

4. **Model Updates**
   - Changing provider automatically updates model list
   - Previously selected model highlighted if available

5. **Validation**
   - API key must start with "sk-"
   - All required fields must be filled
   - Errors shown at top of screen

### ⚠️ Common Mistakes

1. ❌ **Forgetting to click Save**
   - Changes not saved until "Save & Start" clicked

2. ❌ **Wrong API Key Format**
   - Must start with "sk-"
   - Check provider website for correct format

3. ❌ **Not selecting a model**
   - Must choose a model before saving

---

## Screenshots (Conceptual)

### First Time User
```
All radio buttons empty
No pre-selected values
Default recommendations shown
Clear instructions
```

### Returning User
```
Current values pre-selected (●)
API key pre-filled (masked)
Current model highlighted
Easy to see what's configured
```

### After Provider Change
```
Model list updates automatically
First model selected by default
Current model re-selected if available
Smooth, reactive UI
```

---

## Summary

The **full-screen setup wizard** is the **best way** to configure Alphaseek:

### Why It's Great
1. 🖥️ **Immersive** - Takes over entire terminal
2. 📋 **Complete** - See all steps at once
3. 🎨 **Beautiful** - Professional, modern design
4. ⌨️ **Fast** - Keyboard-driven workflow
5. 💾 **Smart** - Remembers your settings
6. ✅ **Safe** - Validates everything
7. 👥 **Friendly** - Perfect for beginners
8. 🚀 **Powerful** - Fast for experts too

**The future of CLI configuration!** 🔥
