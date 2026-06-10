# Streaming-Only Refactor - In Progress

**Date:** 2026-02-02  
**Status:** 🚧 In Progress  
**Related:** `docs/design/UNIVERSAL_FUNCTION_CALLING_COMPLETE.md`

## Goal

Simplify the provider interface by using **streaming as the only method** for all providers:
1. Remove synchronous `send_message()` method that returns `list[str]`
2. Rename `send_message_stream()` to `send_message()`
3. Make the streaming method support function calling
4. All providers always stream responses

## Completed So Far ✅

### 1. BaseProvider
- [x] Updated abstract method signature: `send_message() -> Iterator[tuple[int, str]]`
- [x] Removed old `send_message_stream()` abstract method

### 2. OpenAI Provider
- [x] Replaced sync `send_message()` with streaming version
- [x] Added function calling support in streaming mode
- [x] Removed old `send_message_stream()` method
- [x] Removed `_handle_function_call()` helper

### 3. Kimi Provider
- [x] Replaced sync `send_message()` with streaming version
- [x] Added function calling support in streaming mode
- [x] Removed old `send_message_stream()` method

### 4. DeepSeek Provider
- [x] Replaced sync `send_message()` with streaming version
- [x] Added function calling support in streaming mode
- [x] Removed old `send_message_stream()` method

### 5. Custom Provider
- [x] Replaced sync `send_message()` with streaming version
- [x] Added function calling support in streaming mode
- [x] Removed old `send_message_stream()` method

## Remaining Work 🚧

### 6. AgentManager
- [ ] Remove old sync `send_message()` method
- [ ] Rename `send_message_stream()` to `send_message()`
- [ ] Update any internal calls to use streaming

### 7. CLI
- [ ] Update to use `send_message()` instead of `send_message_stream()`

### 8. Tests
- [ ] Update all tests to use streaming interface
- [ ] Remove tests for sync `send_message()`
- [ ] Update mocks to return iterators

### 9. Documentation
- [ ] Update all documentation to reflect streaming-only interface
- [ ] Update examples

## Implementation Details

### Streaming with Function Calling

All providers now implement this pattern:

```python
def send_message(self, messages: list[Message]) -> Iterator[tuple[int, str]]:
    """Stream messages with automatic function calling support."""
    
    # 1. Stream initial response
    for chunk in api_stream:
        # Detect function calls in stream
        if chunk.delta.function_call:
            function_name = chunk.delta.function_call.name
            function_args += chunk.delta.function_call.arguments
        
        # Stream content
        if chunk.delta.content:
            yield (choice_idx, chunk.delta.content)
    
    # 2. If function call detected, execute it
    if function_name:
        result = self._execute_function_call(function_name, function_args)
        
        # Add function call and result to messages
        messages.append({"role": "assistant", "function_call": {function_name, function_args}})
        messages.append({"role": "function", "name": function_name, "content": json.dumps(result)})
        
        # 3. Stream final response with function result
        for chunk in final_stream:
            if chunk.delta.content:
                yield (choice_idx, chunk.delta.content)
```

### Benefits

1. **Simpler API:** One method instead of two
2. **Better UX:** Everything streams by default
3. **Less Code:** No need to maintain two code paths
4. **Consistent:** Same behavior across all providers

### Migration Path

For code that needs non-streaming responses, collect the stream:

```python
# Old way:
response = agent.send_message("Hello")

# New way:
chunks = []
for choice_idx, chunk, is_complete in agent.send_message("Hello"):
    chunks.append(chunk)
response = "".join(chunks)
```

## Next Steps

1. Update AgentManager to remove sync method and rename streaming method
2. Update CLI to use new method name
3. Fix all tests
4. Update documentation
5. Test end-to-end

## Files Modified

- `alphaseek/providers/base.py` - Updated abstract method
- `alphaseek/providers/openai_provider.py` - Streaming with functions
- `alphaseek/providers/kimi.py` - Streaming with functions
- `alphaseek/providers/deepseek.py` - Streaming with functions
- `alphaseek/providers/custom.py` - Streaming with functions
- `alphaseek/agent.py` - (TODO)
- `alphaseek/cli.py` - (TODO)
- `tests/` - (TODO)

---

**Status:** Providers updated, AgentManager and tests remaining
