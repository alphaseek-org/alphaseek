# Flame Runtime Integration

## Status

Current architecture:

- `AgentExecutor` runs the root agent locally.
- `assign_tasks()` runs team-member agents locally through fresh `AgentExecutor` instances.
- `flamepy` is used by tools and storage integrations, not to host agents.

## Integration Points

### Script Tool Execution

`run_script` executes Python code through Flame flmexec. This keeps arbitrary code
execution out of the local Alphaseek process while preserving a simple tool API
for agents.

Relevant files:

- `alphaseek/functions/script.py`
- `alphaseek/functions/sandbox.py`
- `alphaseek/functions/manager.py`

### Session Cache References

Session storage may persist metadata and message payloads in Flame object cache.
When a bridge or session manager supplies a message `ObjectRef`, local agent
execution can load cached history on demand.

Relevant files:

- `alphaseek/agent/storage.py`
- `alphaseek/models.py`
- `alphaseek/agent/executor.py`

### Local Agent Execution

Agent execution is intentionally local:

```python
from alphaseek.agent import AgentExecutor

executor = AgentExecutor(config, session_id=session.id, messages_ref=messages_ref)
for choice_idx, chunk, is_complete in executor.send_message("Hello"):
    ...
```

Team delegation uses the same local executor path:

```python
team_manager.assign_tasks(
    ssn=session.id,
    assignments=[{"name": "alice", "task": "Review the market brief"}],
    messages_ref=messages_ref,
)
```

`messages_ref` is optional. If it is absent, delegated agents still run locally
with the task content provided to them.

## Non-Goals

- Do not use Flame Runner to host the root agent.
- Do not use Flame Runner to host team-member agents.
- Do not require a Flame message cache ref for `assign_tasks()`.

## Verification Targets

- Executor tests should not patch or instantiate Flame Runner APIs.
- Team delegation tests should pass with `messages_ref=None`.
- Script tool tests should continue to cover Flame-backed `run_script` behavior.
