# Step-by-Step Setup Wizard

**Date:** 2026-02-02  
**Version:** 0.1.0+  
**Status:** ✅ Implemented

## Overview

The full-screen setup wizard now uses a **step-by-step approach**, showing only one step at a time for a focused, guided configuration experience.

## Visual Flow

### Step 1: Provider Selection

```
┌────────────────────────────────────────────────┐
│         🔥 Alphaseek Setup Wizard               │
├────────────────────────────────────────────────┤
│              Step 1 of 6                       │
├────────────────────────────────────────────────┤
│                                                │
│   ┏━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━┓   │
│   ┃                                        ┃   │
│   ┃  Step 1: Select LLM Provider          ┃   │
│   ┃                                        ┃   │
│   ┃  Choose which AI provider to use      ┃   │
│   ┃                                        ┃   │
│   ┃    ○ OpenAI (GPT-4, GPT-3.5)         ┃   │
│   ┃    ● Kimi/Moonshot AI ← Selected     ┃   │
│   ┃    ○ Anthropic (Claude)              ┃   │
│   ┃    ○ Custom (OpenAI-compatible)      ┃   │
│   ┃                                        ┃   │
│   ┗━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━┛   │
│                                                │
│                                                │
├────────────────────────────────────────────────┤
│  [Previous]    [Next]          [Cancel]       │
│   (disabled)   (primary)        (default)      │
└────────────────────────────────────────────────┘
     ^C Quit │ ESC Cancel │ TAB Navigate
```

---

### Step 2: API Key

```
┌────────────────────────────────────────────────┐
│         🔥 Alphaseek Setup Wizard               │
├────────────────────────────────────────────────┤
│              Step 2 of 6                       │
├────────────────────────────────────────────────┤
│                                                │
│   ┏━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━┓   │
│   ┃                                        ┃   │
│   ┃  Step 2: API Key                      ┃   │
│   ┃                                        ┃   │
│   ┃  Enter your API key (will be masked)  ┃   │
│   ┃                                        ┃   │
│   ┃  ┌────────────────────────────────┐  ┃   │
│   ┃  │ sk-************************   │  ┃   │
│   ┃  └────────────────────────────────┘  ┃   │
│   ┃                                        ┃   │
│   ┗━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━┛   │
│                                                │
│                                                │
├────────────────────────────────────────────────┤
│  [Previous]    [Next]          [Cancel]       │
│   (enabled)    (primary)        (default)      │
└────────────────────────────────────────────────┘
```

---

### Step 3: Model Selection

```
┌────────────────────────────────────────────────┐
│         🔥 Alphaseek Setup Wizard               │
├────────────────────────────────────────────────┤
│              Step 3 of 6                       │
├────────────────────────────────────────────────┤
│                                                │
│   ┏━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━┓   │
│   ┃                                        ┃   │
│   ┃  Step 3: Select Model                 ┃   │
│   ┃                                        ┃   │
│   ┃  Choose the model to use              ┃   │
│   ┃                                        ┃   │
│   ┃    ● kimi-k2.5 [Recommended]         ┃   │
│   ┃    ○ kimi-k2                         ┃   │
│   ┃    ○ moonshot-v1-8k                  ┃   │
│   ┃    ○ moonshot-v1-32k                 ┃   │
│   ┃                                        ┃   │
│   ┗━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━┛   │
│                                                │
│                                                │
├────────────────────────────────────────────────┤
│  [Previous]    [Next]          [Cancel]       │
└────────────────────────────────────────────────┘
```

---

### Step 4: Storage Method

```
┌────────────────────────────────────────────────┐
│         🔥 Alphaseek Setup Wizard               │
├────────────────────────────────────────────────┤
│              Step 4 of 6                       │
├────────────────────────────────────────────────┤
│                                                │
│   ┏━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━┓   │
│   ┃                                        ┃   │
│   ┃  Step 4: API Key Storage              ┃   │
│   ┃                                        ┃   │
│   ┃  Where should we store your API key?  ┃   │
│   ┃                                        ┃   │
│   ┃    ● System keyring (Secure - Rec)   ┃   │
│   ┃    ○ Config file (~/.alphaseek/)      ┃   │
│   ┃    ○ Don't save (env variable)       ┃   │
│   ┃                                        ┃   │
│   ┗━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━┛   │
│                                                │
│                                                │
├────────────────────────────────────────────────┤
│  [Previous]    [Next]          [Cancel]       │
└────────────────────────────────────────────────┘
```

---

### Step 5: Built-in Functions

```
┌────────────────────────────────────────────────┐
│         🔥 Alphaseek Setup Wizard               │
├────────────────────────────────────────────────┤
│              Step 5 of 6                       │
├────────────────────────────────────────────────┤
│                                                │
│   ┏━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━┓   │
│   ┃                                        ┃   │
│   ┃  Step 5: Built-in Functions           ┃   │
│   ┃                                        ┃   │
│   ┃  Enable AI to read/write files?       ┃   │
│   ┃                                        ┃   │
│   ┃    ● Yes (Recommended - AI features)  ┃   │
│   ┃    ○ No (Safer but limited)          ┃   │
│   ┃                                        ┃   │
│   ┗━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━┛   │
│                                                │
│                                                │
├────────────────────────────────────────────────┤
│  [Previous]    [Next]          [Cancel]       │
└────────────────────────────────────────────────┘
```

---

### Step 6: Filesystem Mode (Final Step)

```
┌────────────────────────────────────────────────┐
│         🔥 Alphaseek Setup Wizard               │
├────────────────────────────────────────────────┤
│              Step 6 of 6                       │
├────────────────────────────────────────────────┤
│                                                │
│   ┏━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━┓   │
│   ┃                                        ┃   │
│   ┃  Step 6: Filesystem Access Mode       ┃   │
│   ┃                                        ┃   │
│   ┃  Choose filesystem permissions         ┃   │
│   ┃                                        ┃   │
│   ┃    ● Read/Write (AI can modify files) ┃   │
│   ┃    ○ Read-only (Safer)               ┃   │
│   ┃                                        ┃   │
│   ┗━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━┛   │
│                                                │
│                                                │
├────────────────────────────────────────────────┤
│  [Previous]  [Finish & Save]    [Cancel]     │
│              (success button)                  │
└────────────────────────────────────────────────┘
```

---

## Key Features

### 1. One Step at a Time
- 🎯 **Focused** - User sees only current step
- 📺 **Clean** - No visual clutter
- 🧠 **Less cognitive load** - Think about one thing at a time
- ✨ **Better UX** - Professional wizard experience

### 2. Navigation Controls

#### Previous Button
- **Disabled** on Step 1
- **Enabled** on Steps 2-6
- Allows going back to change settings
- Data is preserved when going back

#### Next Button
- **Label changes** on last step:
  - Steps 1-5: "Next"
  - Step 6: "Finish & Save"
- **Validates** before advancing
- **Stores data** from current step

#### Cancel Button
- Available on all steps
- Exits without saving
- No confirmation (can add later)

### 3. Progress Indicator
```
Step 1 of 6
Step 2 of 6
Step 3 of 6
...
Step 6 of 6
```

- Always visible at top
- Clear indication of position
- Shows total steps

### 4. Step Validation

Each step validates before advancing:

| Step | Validation |
|------|-----------|
| **Step 1** | Provider must be selected |
| **Step 2** | API key must start with "sk-" |
| **Step 3** | Model must be selected |
| **Step 4** | Storage method (has default) |
| **Step 5** | Functions setting (has default) |
| **Step 6** | Filesystem mode (has default) |

### 5. Data Flow

```
Step 1 → Save to setup_data["provider"]
         ↓
      Update model list
         ↓
Step 2 → Save to setup_data["api_key"]
         ↓
Step 3 → Save to setup_data["model"]
         ↓
Step 4 → Save to setup_data["storage"]
         ↓
Step 5 → Save to setup_data["functions"]
         ↓
Step 6 → Save to setup_data["filesystem_mode"]
         ↓
      Finish & Save
         ↓
      Update config object
         ↓
      Save to keyring/config/env
         ↓
      Exit with success
```

## User Experience

### First-Time User Journey

```
1. Launch: alphaseek --setup
   ↓
2. See Step 1 (Provider)
   - Select with arrow keys
   - Click Next
   ↓
3. See Step 2 (API Key)
   - Type (masked)
   - Validates on Next
   ↓
4. See Step 3 (Model)
   - Models loaded for selected provider
   - Select with arrow keys
   ↓
5. See Step 4 (Storage)
   - Select storage method
   ↓
6. See Step 5 (Functions)
   - Enable/disable functions
   ↓
7. See Step 6 (Filesystem)
   - Choose read-only or read/write
   - Button says "Finish & Save"
   ↓
8. Configuration saved
   ↓
9. Success message
   ↓
10. Ready to use!
```

### Returning User Journey

```
1. Launch: alphaseek --setup
   ↓
2. See Step 1 with current provider pre-selected
   - Can change or click Next
   ↓
3. See Step 2 with current API key pre-filled (masked)
   - Can change or click Next
   ↓
4-6. Similar flow with current values pre-selected
   ↓
7. Finish & Save with updated config
```

### Going Back to Change Settings

```
User is on Step 4
   ↓
Realizes they selected wrong provider
   ↓
Clicks "Previous" 3 times
   ↓
Back to Step 1
   ↓
Changes provider
   ↓
Clicks "Next"
   ↓
Step 2 shows previous API key
   ↓
Clicks "Next" through remaining steps
```

## Technical Implementation

### Step Visibility

```python
def _show_step(self, step_num: int):
    """Show specific step and hide others."""
    # Hide all steps
    for i in range(self.total_steps):
        self.query_one(f"#step_{i + 1}").add_class("hidden")
    
    # Show current step
    self.query_one(f"#step_{step_num + 1}").remove_class("hidden")
    
    # Update progress
    self.query_one("#progress").update(f"Step {step_num + 1} of 6")
    
    # Update button states
    self.query_one("#prev_btn").disabled = (step_num == 0)
    if step_num == 5:
        self.query_one("#next_btn").label = "Finish & Save"
```

### Step Validation

```python
def _validate_current_step(self) -> tuple[bool, str]:
    """Validate current step before advancing."""
    if self.current_step == 0:
        # Check provider selected
        ...
    elif self.current_step == 1:
        # Check API key format
        ...
    # etc.
```

### Data Storage

```python
def _save_step_data(self):
    """Save data from current step."""
    if self.current_step == 0:
        self.setup_data["provider"] = ...
        # Update model list
        self._update_model_list(...)
    # etc.
```

## Advantages

### vs All-Steps-Visible

| Feature | Step-by-Step | All at Once |
|---------|-------------|-------------|
| **Focus** | ✅✅✅ High | ⚠️ Can be overwhelming |
| **Clarity** | ✅✅✅ Very clear | ⚠️ Cluttered |
| **Ease of Use** | ✅✅✅ Beginner-friendly | ⚠️ Expert-friendly |
| **Error Prevention** | ✅✅ Validates each step | ⚠️ Validates at end |
| **Flexibility** | ✅✅ Easy to go back | ✅ See all at once |
| **Professional Look** | ✅✅✅ Polished wizard | ✅✅ Dashboard style |

### Why Step-by-Step is Better

1. **Focus** - User thinks about one thing at a time
2. **Guidance** - Clear progression through setup
3. **Validation** - Catches errors early
4. **Less Overwhelming** - Especially for beginners
5. **Professional** - Standard wizard UX pattern
6. **Mobile-Friendly** - Works in smaller terminals
7. **Easier to Navigate** - Clear Next/Previous flow

## Keyboard Shortcuts

| Key | Action |
|-----|--------|
| **Tab** | Navigate within step |
| **↑↓** | Select radio options |
| **Enter** | Click focused button |
| **Space** | Toggle radio button |
| **Escape** | Cancel (any step) |
| **Ctrl+C** | Quit immediately |

## Future Enhancements

Possible improvements:

- [ ] **Progress dots** - Visual dots showing steps (●●●○○○)
- [ ] **Step summary** - Show configured values before final save
- [ ] **Skip optional steps** - Allow skipping with defaults
- [ ] **Help tooltips** - Context-sensitive help per step
- [ ] **Keyboard shortcuts** - Ctrl+N for Next, Ctrl+P for Previous
- [ ] **Auto-advance** - Move to next step after selection (optional)
- [ ] **Save draft** - Save incomplete configuration
- [ ] **Resume setup** - Continue incomplete setup later

## Summary

The **step-by-step wizard** provides a **focused, professional configuration experience**:

✅ **One step at a time** - No overwhelm  
✅ **Previous/Next navigation** - Full control  
✅ **Progress indicator** - Know your position  
✅ **Real-time validation** - Catch errors early  
✅ **Smart defaults** - Current config pre-loaded  
✅ **Professional UX** - Industry-standard wizard pattern  

**The best way to configure Alphaseek!** 🔥
