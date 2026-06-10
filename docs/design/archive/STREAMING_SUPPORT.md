# Streaming Support Implementation

**Date:** 2026-02-01  
**Status:** Implemented  
**Related Issue:** Multiple response handling and streaming support

## Overview

This document describes the implementation of streaming support and multiple response handling in Alphaseek. The changes ensure that:

1. **Multiple responses** from LLM providers are all returned to the user (not just the first one)
2. **Streaming responses** are supported for better user experience
3. **Backward compatibility** is maintained with existing code

## Changes Made

### 1. Updated Return Type: `str` → `list[str]`

All provider implementations now return a **list of strings** instead of a single concatenated string, allowing callers to access multiple responses individually.

#### Files Modified:

**`alphaseek/providers/base.py`:**
- `send_message()` return type changed from `str` to `list[str]`
- Added `send_message_stream()` abstract method for streaming support
- Returns `Iterator[tuple[int, str]]` where tuple is `(choice_index, content_chunk)`

**Provider implementations:**
- `alphaseek/providers/deepseek.py`
- `alphaseek/providers/openai_provider.py`
- `alphaseek/providers/kimi.py`
- `alphaseek/providers/custom.py`

Each provider now:
- Returns all response choices as separate list items
- Implements streaming via `send_message_stream()`
- Handles mock responses as lists for consistency

### 2. Streaming Support

#### Provider Level

All providers now implement `send_message_stream()` which:
- Takes the same `messages: list[Message]` parameter
- Yields `(choice_index, content_chunk)` tuples as the response streams
- Supports multiple choices (n > 1) by tracking the choice index
- Falls back to mock streaming when SDK is unavailable

**Example streaming implementation:**

```python
def send_message_stream(self, messages: list[Message]) -> Iterator[tuple[int, str]]:
    """Send messages and stream response(s)."""
    stream = self._client.chat.completions.create(
        model=self.config.model,
        messages=openai_messages,
        temperature=self.config.temperature,
        max_tokens=self.config.max_tokens,
        stream=True,  # Enable streaming
    )
    
    # Yield chunks with choice index
    for chunk in stream:
        if chunk.choices:
            for choice in chunk.choices:
                if choice.delta.content:
                    yield (choice.index, choice.delta.content)
```

#### Agent Level

**`alphaseek/agent.py`:**

Added `send_message_stream()` method to `AgentManager`:
- Yields `(choice_index, content_chunk, is_complete)` tuples
- `is_complete=True` signals the end of a choice's stream
- Accumulates content and saves to session after streaming completes
- Handles multiple choices with proper metadata

**Key features:**
- Tracks accumulated content for each choice
- Automatically adds assistant messages to session after streaming
- Maintains backward compatibility - existing `send_message()` still works
- Proper error handling and logging

### 3. Multiple Response Handling

When the API returns multiple choices (e.g., `n=2`):

**Non-streaming (`send_message()`):**
- Each response is stored as a separate assistant message in the session
- Metadata includes `response_index` and `total_responses`
- Display format shows "Response 1:", "Response 2:", etc. with separators

**Streaming (`send_message_stream()`):**
- Each choice streams with its index
- Caller can display multiple responses side-by-side or sequentially
- All choices are saved to session with proper metadata after streaming

### 4. Updated `AgentManager.send_message()`

The existing non-streaming method now:
- Receives `list[str]` from providers
- Handles single response (most common): returns content directly
- Handles multiple responses: saves each as separate message, returns formatted display

**Example handling:**

```python
responses = self._provider.send_message(messages)

if len(responses) == 1:
    # Single response - add one message
    self.session.add_message("assistant", responses[0], metadata=metadata)
    return responses[0]
else:
    # Multiple responses - add each with metadata
    for i, response in enumerate(responses, 1):
        response_metadata = {
            **metadata, 
            "response_index": i, 
            "total_responses": len(responses)
        }
        self.session.add_message("assistant", response, metadata=response_metadata)
    
    # Return formatted display
    formatted = [f"Response {i}:\n{r}" for i, r in enumerate(responses, 1)]
    return "\n\n---\n\n".join(formatted)
```

## Usage Examples

### Non-Streaming (Existing API)

```python
from alphaseek import Config, SessionManager, AgentManager

config = Config.load()
session_manager = SessionManager(config)
session = session_manager.create_session(title="Example")
agent = AgentManager(config, session)

# Send message - automatically handles multiple responses
response = agent.send_message("What are three ways to sort a list in Python?")
print(response)

# Save session
session_manager.save_session()
```

### Streaming (New API)

```python
from alphaseek import Config, SessionManager, AgentManager

config = Config.load()
session_manager = SessionManager(config)
session = session_manager.create_session(title="Streaming Example")
agent = AgentManager(config, session)

# Send message with streaming
print("Assistant: ", end="", flush=True)

for choice_idx, chunk, is_complete in agent.send_message_stream("Write a haiku."):
    if is_complete:
        continue  # Choice finished
    
    # Print chunks as they arrive
    print(chunk, end="", flush=True)

print()  # New line after streaming

# Save session (caller's responsibility after streaming)
session_manager.save_session()
```

### Handling Multiple Choices

```python
# For streaming with multiple choices
current_choice = 0
for choice_idx, chunk, is_complete in agent.send_message_stream(message):
    if is_complete:
        continue
    
    if choice_idx != current_choice:
        print(f"\n\n--- Response {choice_idx + 1} ---\n")
        current_choice = choice_idx
    
    print(chunk, end="", flush=True)
```

## API Reference

### BaseProvider

```python
def send_message(self, messages: list[Message]) -> list[str]:
    """Send messages and get complete response(s)."""

def send_message_stream(self, messages: list[Message]) -> Iterator[tuple[int, str]]:
    """Send messages and stream response(s).
    
    Yields:
        (choice_index, content_chunk) tuples
    """
```

### AgentManager

```python
def send_message(self, content: str) -> str:
    """Send message and get complete response.
    
    Returns formatted string, saves to session automatically.
    """

def send_message_stream(self, content: str) -> Iterator[tuple[int, str, bool]]:
    """Send message and stream response(s).
    
    Yields:
        (choice_index, content_chunk, is_complete) tuples
        
    Note: Caller must save session after streaming completes.
    """
```

## Backward Compatibility

All existing code continues to work without changes:
- `send_message()` still returns a string for display
- Session saving behavior is unchanged for non-streaming
- Multiple responses are handled transparently
- Providers fall back gracefully when streaming is not available

## Testing

Created example demonstrating streaming:
- `examples/streaming_example.py` - Shows streaming with real-time display
- Existing examples (`basic_usage.py`, `resume_session.py`) continue to work unchanged

## Future Enhancements

Possible improvements:
1. Add `n` parameter to control number of choices
2. Support async streaming with `async/await`
3. Add streaming to terminal UI (Textual)
4. Support token-by-token callbacks for custom handling
5. Add streaming progress indicators

## Technical Notes

### Choice Index
- Choice indices start at 0
- When `n=1` (default), only index 0 is used
- When `n>1`, indices 0, 1, 2, ... are used

### Session Storage
- Each response choice is stored as a separate message
- Metadata includes provider, model, and response index
- Non-streaming: saves automatically
- Streaming: caller must save after iteration completes

### Error Handling
- Network errors during streaming yield error message with `is_complete=True`
- Session is in valid state even if streaming fails partway
- Keyboard interrupt during streaming still allows session save

## CLI Integration

### Textual UI (Default)

The Alphaseek CLI now uses streaming by default in the Textual UI:

**Implementation:** `alphaseek/cli.py` - `ChatApp.on_input_submitted()`

- Streams responses in real-time using `AgentManager.send_message_stream()`
- Shows loading indicator (🔥) while waiting
- Accumulates chunks and renders final markdown
- Handles multiple response choices with separators
- Automatically saves session after streaming completes

**User Experience:**
- Immediate feedback when message is sent
- Smooth display of streaming content
- Final markdown rendering for proper formatting
- Automatic session persistence

### Command-Line Usage

```bash
# Launch Textual UI with streaming (default)
alphaseek

# Start new session with streaming
alphaseek --new

# Resume specific session with streaming
alphaseek --session <session-id>
```

## Summary

The streaming support implementation:
✅ Returns all response choices (not just first one)  
✅ Supports real-time streaming for better UX  
✅ **Uses streaming by default in CLI/UI**  
✅ Maintains backward compatibility  
✅ Properly tracks multiple choices with metadata  
✅ Works across all providers (OpenAI, DeepSeek, Kimi, Custom)  
✅ Includes comprehensive examples and documentation  
