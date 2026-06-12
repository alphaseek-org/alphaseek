"""Agent module for Alphaseek.

This module provides agent execution and storage capabilities:
- AgentStorageBackend: Session storage using Flame's object cache
- AgentExecutor: High-level executor for bridges (CLI, GitHub, etc.)

Usage:
    from alphaseek.agent import AgentStorageBackend

    # Storage backend for distributed session persistence
    backend = AgentStorageBackend()

    # High-level executor (recommended for bridges)
    from alphaseek.agent import AgentExecutor

    executor = AgentExecutor(config, session_id=session.id)
    async for choice_idx, chunk, is_complete in executor.send_message("Hello"):
        print(chunk, end="")
    executor.close()
"""

from alphaseek.agent.executor import AgentExecutor
from alphaseek.agent.storage import AgentStorageBackend, SessionRefs

__all__ = [
    # Storage
    "AgentStorageBackend",
    "SessionRefs",
    # Execution
    "AgentExecutor",
]
