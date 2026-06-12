"""Tests for AgentProvider tool integration."""

from __future__ import annotations

import asyncio
from typing import Any

import alphaseek.providers.agent_provider as agent_provider_mod
from alphaseek.providers.agent_provider import AgentProvider


class FakeFunctionTool:
    def __init__(self, **kwargs: Any):
        self.__dict__.update(kwargs)


async def test_function_tool_awaits_async_function_manager(monkeypatch):
    """Agents SDK tool callbacks should await async function execution directly."""

    class FakeFunctionManager:
        def __init__(self) -> None:
            self.calls: list[tuple[str, dict[str, Any]]] = []

        async def execute(self, name: str, args: dict[str, Any]) -> dict[str, Any]:
            asyncio.get_running_loop()
            self.calls.append((name, args))
            return {"success": True, "tool": name, "args": args}

    monkeypatch.setattr(agent_provider_mod, "FunctionTool", FakeFunctionTool)

    function_manager = FakeFunctionManager()
    provider = object.__new__(AgentProvider)
    provider.function_manager = function_manager

    tool = provider._create_function_tool(
        {
            "name": "assign_tasks",
            "description": "Delegate work",
            "parameters": {"type": "object", "properties": {}, "required": []},
        }
    )

    result = await tool.on_invoke_tool(None, '{"value": 1}')

    assert result == {"success": True, "tool": "assign_tasks", "args": {"value": 1}}
    assert function_manager.calls == [("assign_tasks", {"value": 1})]
