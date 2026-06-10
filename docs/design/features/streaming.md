# Streaming in Alphaseek: Real-time responses and multi-choice support

This document consolidates the streaming design for Alphaseek, describing how providers, the agent layer, and the CLI/UI coordinate to deliver real-time, multi-response interactions while remaining backward compatible with existing non-streaming usage.

Date: 2026-02-13

## Overview

- Real-time streaming of responses from LLM providers, including support for multiple response choices (e.g., when n > 1).
- A unified provider interface that exposes both streaming and non-streaming behavior while allowing callers to opt-in to streaming.
- Agent integration that can consume streaming data and persist results to sessions.
- CLI and UI integration so users see chunks as they arrive and benefits of a fluid UX.
- Debugging and instrumentation guidance to identify latency, bottlenecks, and failure modes in streaming paths.

This document is intended as the single source of truth for streaming in Alphaseek.

## API Surfaces

### Provider Interface
- Public API includes two methods:
  - `send_message(self, messages: list[Message]) -> list[str]`  (non-streaming)
  - `send_message_stream(self, messages: list[Message]) -> Iterator[tuple[int, str]]`  (streaming)
- Tuple format for streaming: `(choice_index, content_chunk)`
- Behavioral notes:
  - When providers return multiple choices (e.g., `n > 1`), all response contents are yielded as separate chunks, each associated with its choice index.
  - If streaming is unavailable (SDKs missing, etc.), providers can fall back to mock streaming or return the non-streaming form when appropriate.

Illustrative example (OpenAI-like provider):
```python
def send_message_stream(self, messages: list[Message]) -> Iterator[tuple[int, str]]:
    stream = self._client.chat.completions.create(
        model=self.config.model,
        messages=api_messages,
        temperature=self.config.temperature,
        max_tokens=self.config.max_tokens,
        stream=True,
    )
    for chunk in stream:
        if chunk.choices:
            for choice in chunk.choices:
                if choice.delta.content:
                    yield (choice.index, choice.delta.content)
```

### Agent API
- The AgentManager exposes a streaming API in addition to the existing non-streaming API:
  - `send_message(self, content: str) -> str`  (non-streaming, backward compatible)
  - `send_message_stream(self, content: str) -> Iterator[tuple[int, str, bool]]`  (streaming)
- Streaming yields: `(choice_index, content_chunk, is_complete)`
- Streaming semantics:
  - `is_complete` is set to True when the entire chunk stream for a given choice is finished.
- Behavior when multiple choices are returned by the provider:
  - Each choice streams independently and is saved to the session with metadata capturing `response_index` and `total_responses`.

Code sketch:
```python
for choice_idx, chunk, is_complete in agent.send_message_stream(message):
    if not is_complete:
        print(chunk, end="", flush=True)
```

### Multiple Response Handling
- Non-streaming path (`send_message()`):
  - Each response is stored as a separate assistant message in the session.
  - Metadata includes `response_index` and `total_responses`.
  - Display shows labeled blocks like "Response 1:", "Response 2:", etc.
- Streaming path (`send_message_stream()`):
  - Each choice streams with its index; caller can render side-by-side or sequentially.
  - After streaming completes for all choices, all responses are saved with the appropriate metadata.

### Bridge Integration
- Bridge callers consume streamed chunks or final responses and decide how to persist output.
- The CLI bridge runs as a backend daemon and writes the completed daily report as Markdown.
- On completion, the bridge persists the session for audit and debugging.

CLI usage example:
```bash
alphaseek
```

### Debugging Tips
- Enable verbose logging to observe streaming progress and chunk delivery:
  - Run with `-v` or set `ALPHASEEK_LOG_LEVEL=DEBUG`.
- Inspect logs for streaming markers and chunk timings (first chunk latency, inter-chunk gaps).
- If streaming stalls, check provider API latency, network connectivity, and whether a mock streaming fallback is in use.
- Validate the end-to-end streaming flow by issuing a simple request and watching for the final rendered markdown and session save.

### Code Examples
- Provider streaming, non-streaming, and agent streaming usage are demonstrated in the snippets above.
- Real-world integration uses: `ProviderFactory.create_provider(config)` and `AgentManager(config, session)`.

### API Reference (Concise)
- BaseProvider interface (illustrative):
```python
def send_message(self, messages: list[Message]) -> list[str]:
    pass  # non-streaming

def send_message_stream(self, messages: list[Message]) -> Iterator[tuple[int, str]]:
    pass  # streaming
```

- AgentManager (illustrative):
```python
def send_message(self, content: str) -> str:
    pass

def send_message_stream(self, content: str) -> Iterator[tuple[int, str, bool]]:
    pass  # (choice_index, content_chunk, is_complete)
```

## Backward Compatibility
- Existing non-streaming APIs remain functional; streaming augments UX, not replaces core behavior.
- Session storage remains compatible; multiple responses are labeled with `response_index` metadata where applicable.

## Future Considerations (High level)
- Async streaming with `async for` support.
- Token-by-token callbacks for analytics and progress metrics.
- Optional per-provider streaming configurations (e.g., buffer size, update rate).

## References from Consolidated Docs
- Streaming Implementation Summary (provider interface, agent updates, and CLI/UI integration).
- Streaming Debug Guide (logging, latency, and troubleshooting).
- Supporting documents demonstrate concrete examples for provider streaming and multi-response handling.
