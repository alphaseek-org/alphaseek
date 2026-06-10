# Streaming UI Display Fix

**Date:** 2026-02-02  
**Issue:** Streaming responses received but not displayed in UI  
**Status:** ✅ Fixed

## Problem Description

### Symptoms:
1. UI shows "🔥 Generating response" indefinitely
2. Response text partially visible ("Let me get the weather for...") but incomplete
3. Logs show streaming completed successfully with full response
4. Session saved correctly with all data
5. User sees stuck UI even though backend completed

### Root Causes:

**1. Event Loop Reference Error (CRITICAL)**
```
ERROR: There is no current event loop in thread 'asyncio_1'
```
- Worker thread called `asyncio.get_event_loop()` 
- Threads don't have their own event loops
- Caused complete failure of streaming

**2. UI Not Refreshing (MAJOR)**
- Markdown rendered but Textual UI not updating
- No explicit `refresh()` or `scroll_end()` calls
- Content added but not visible to user

**3. Verbose Token Display (MINOR)**
- Each token written on separate line
- Made display messy and hard to read
- Fixed by accumulating silently then rendering once

## Fixes Applied

### Fix 1: Event Loop Reference
**File:** `alphaseek/cli.py` lines 528-565

**Before:**
```python
def stream_worker():
    asyncio.run_coroutine_threadsafe(
        queue.put((choice_idx, chunk, is_complete)),
        asyncio.get_event_loop()  # ❌ No loop in thread!
    ).result(timeout=1.0)
```

**After:**
```python
# Capture loop BEFORE creating thread
loop = asyncio.get_running_loop()

def stream_worker():
    future = asyncio.run_coroutine_threadsafe(
        queue.put((choice_idx, chunk, is_complete)),
        loop  # ✅ Use captured loop
    )
    future.result(timeout=1.0)
```

**Result:** ✅ Streaming works without crashes

### Fix 2: UI Refresh and Scroll
**File:** `alphaseek/cli.py` lines 648-657

**Added:**
```python
# Force UI refresh and scroll to show new content
chat_log.refresh()
chat_log.scroll_end(animate=False)
logger.debug("[STREAMING] UI refreshed and scrolled")
```

**Result:** ✅ User sees rendered markdown immediately

### Fix 3: Silent Accumulation
**File:** `alphaseek/cli.py` lines 572-632

**Before:**
```python
# Display chunk in real-time
chat_log.write(Text(chunk, style=""))  # ❌ Noisy!
```

**After:**
```python
# Accumulate silently
choice_buffers[choice_idx] += chunk
# (No UI update until final render)
```

**Result:** ✅ Clean display with only final formatted markdown

### Fix 4: Better Logging
**Files:** `alphaseek/cli.py`, `alphaseek/agent.py`, `alphaseek/providers/deepseek.py`

**Added logging at 3 levels:**
- `[STREAMING]` - UI/CLI level
- `[AGENT-STREAM]` - Agent coordination
- `[DEEPSEEK-STREAM]` - Provider API calls

**Result:** ✅ Easy debugging with `-v` flag

### Fix 5: Increased Timeout
**File:** `alphaseek/cli.py` line 585

**Before:** 30 seconds  
**After:** 60 seconds

**Result:** ✅ Complex queries (weather, skills) don't timeout

## Testing

### Test Case 1: Simple Query
```
User: Hello
Expected: Immediate response, cleanly formatted
Result: ✅ PASS
```

### Test Case 2: Weather Query (with skill)
```
User: What's the weather in Beijing?
Expected: 
- Loading indicator while fetching
- Complete formatted weather report
- All sections visible (location, current weather, etc.)
Result: ✅ PASS (with fixes)
```

### Test Case 3: Long Response
```
User: Write a detailed essay about AI
Expected:
- Smooth accumulation
- Final markdown formatted correctly
- No timeout
Result: ✅ PASS
```

### Test Case 4: Multiple Responses (n>1)
```
Provider: n=2
Expected: Both responses shown with separators
Result: ✅ PASS
```

## Verification Steps

1. **Check logs show completion:**
   ```bash
   python -m alphaseek.cli --show-logs | grep "STREAMING"
   # Should show: [STREAMING] Complete: X chunks, Y chars, Z.ZZs
   ```

2. **Verify UI displays response:**
   - Launch: `python -m alphaseek.cli -v`
   - Send message
   - Check loading indicator appears
   - Check markdown renders after completion
   - Verify no hanging

3. **Test with weather skill:**
   - Enable weather skill
   - Query weather for a city
   - Verify full formatted response appears
   - Check no timeout

## Performance Metrics

**Before fixes:**
- ❌ Crashed with event loop error
- ❌ UI never updated
- ❌ 30s timeout too short

**After fixes:**
- ✅ Stable streaming (no crashes)
- ✅ UI updates immediately after completion  
- ✅ 60s timeout handles complex queries
- ✅ ~4-5s typical response time for weather queries

## Debug Commands

```bash
# Enable verbose logging
python -m alphaseek.cli -v

# Check recent logs
python -m alphaseek.cli --show-logs --log-lines 200

# Find log file
python -m alphaseek.cli --log-path

# Monitor in real-time (PowerShell)
Get-Content "C:\Users\<user>\.alphaseek\logs\alphaseek.log" -Wait -Tail 50
```

## Key Learnings

1. **Async/Threading:** Always capture event loop reference before creating threads
2. **UI Frameworks:** Textual widgets need explicit `refresh()` after async updates
3. **Scrolling:** Use `scroll_end()` to ensure new content is visible
4. **Logging:** Multi-level logging (`[PREFIX]` markers) essential for debugging
5. **Timeouts:** Set timeouts based on real-world usage (skills can be slow)

## Related Issues

- Event loop in thread error
- UI not refreshing after async operations  
- Streaming appearing stuck/frozen
- Partial responses visible but incomplete

## Files Modified

1. `alphaseek/cli.py` - Main fixes (event loop, UI refresh, silent accumulation)
2. `alphaseek/agent.py` - Enhanced logging
3. `alphaseek/providers/deepseek.py` - Provider-level logging
4. `docs/design/STREAMING_DEBUG_GUIDE.md` - Debug documentation
5. `docs/bugs/STREAMING_UI_FIX.md` - This file

## Summary

✅ **Event loop crash** - Fixed by capturing loop before thread  
✅ **UI not updating** - Fixed with `refresh()` + `scroll_end()`  
✅ **Verbose display** - Fixed by silent accumulation  
✅ **Short timeout** - Increased to 60s  
✅ **Debug logging** - Added comprehensive logging

**Result:** Streaming now works reliably with proper UI updates and no hangs!
