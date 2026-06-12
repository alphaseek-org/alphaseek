"""Tests for local agent execution."""

from __future__ import annotations

import sys
from datetime import datetime
from types import ModuleType, SimpleNamespace
from typing import Any

from alphaseek.models import Message


class DummyFunctionManager:
    def list_functions(self) -> list[str]:
        return []


class CapturingProvider:
    def __init__(self):
        self.messages: list[Message] = []

    async def send_message(self, messages: list[Message]):
        self.messages = messages
        yield 0, "local-response"


async def test_remote_runner_api_removed():
    """Agent execution should not expose Flame Runner wrappers."""
    import alphaseek.agent.executor as executor_mod

    old_agent_name = "_Remote" + "Agent"
    assert not hasattr(executor_mod, old_agent_name)
    assert not hasattr(executor_mod, old_agent_name + "Runner")
    assert not hasattr(executor_mod, old_agent_name + "Service")
    assert not hasattr(executor_mod, "_RunnerError")
    assert not hasattr(executor_mod, "Runner")


async def test_local_agent_create_and_state():
    from alphaseek.agent.executor import _LocalAgent
    from alphaseek.config import Config
    from alphaseek.models import AgentSessionContext

    context = AgentSessionContext(config=Config())
    agent = _LocalAgent(context)

    assert agent._context is context
    assert agent._loaded_messages is None
    assert agent.get_state() == {
        "message_count": 0,
        "has_messages_ref": False,
    }


async def test_function_prompt_omits_tool_names():
    from alphaseek.agent.executor import _LocalAgent
    from alphaseek.config import Config
    from alphaseek.models import AgentSessionContext

    class NamedFunctionManager:
        def list_functions(self):
            return ["read_file", "assign_tasks", "run_script"]

        def get_function_info(self, name):
            return {"description": f"description for {name}"}

    agent = _LocalAgent(AgentSessionContext(config=Config()))

    prompt = agent._build_functions_prompt(NamedFunctionManager())

    assert prompt is not None
    assert "Available Capabilities" in prompt
    assert "read_file" not in prompt
    assert "assign_tasks" not in prompt
    assert "run_script" not in prompt


async def test_skills_prompt_omits_loader_tool_name():
    from alphaseek.agent.executor import _LocalAgent
    from alphaseek.config import Config
    from alphaseek.models import AgentSessionContext

    skill = SimpleNamespace(
        id="weather",
        metadata=SimpleNamespace(
            name="Weather",
            description="Weather analysis guidance",
            tags=[],
        ),
    )
    skill_manager = SimpleNamespace(list_skills=lambda enabled_only=True: [skill])
    agent = _LocalAgent(AgentSessionContext(config=Config(), skill_manager=skill_manager))

    prompt = agent._build_skills_prompt()

    assert prompt is not None
    assert "Weather" in prompt
    assert "weather" in prompt
    assert "load_skill" not in prompt


async def test_local_agent_loads_messages_from_optional_flame_ref(monkeypatch):
    from alphaseek.agent.executor import _LocalAgent
    from alphaseek.config import Config
    from alphaseek.models import AgentSessionContext

    cached_message = Message(
        role="user",
        content="cached context",
        timestamp=datetime.now(),
    ).to_dict()

    fake_flamepy = ModuleType("flamepy")
    fake_flamepy.__path__ = []
    fake_core = ModuleType("flamepy.core")
    fake_core.get_object = lambda ref: {"messages": [cached_message]}
    monkeypatch.setitem(sys.modules, "flamepy", fake_flamepy)
    monkeypatch.setitem(sys.modules, "flamepy.core", fake_core)

    messages_ref = SimpleNamespace(key="messages-key")
    agent = _LocalAgent(AgentSessionContext(config=Config(), messages_ref=messages_ref))

    assert agent._load_messages_from_ref() == [cached_message]
    assert agent._load_messages_from_ref() == [cached_message]


async def test_local_agent_chat_merges_cached_messages(monkeypatch):
    from alphaseek.agent.executor import _LocalAgent
    from alphaseek.config import Config
    from alphaseek.models import AgentSessionContext

    config = Config()
    config.system_prompt = ""
    team_manager = SimpleNamespace(get_team_context=lambda: "")
    agent = _LocalAgent(AgentSessionContext(config=config, team_manager=team_manager))

    cached_message = Message(
        role="user",
        content="cached context",
        timestamp=datetime.now(),
    ).to_dict()
    provider = CapturingProvider()

    monkeypatch.setattr(agent, "_load_messages_from_ref", lambda: [cached_message])
    monkeypatch.setattr(
        agent,
        "_create_components",
        lambda member_name=None: (DummyFunctionManager(), provider),
    )

    response = await agent.chat(
        [Message(role="user", content="new task", timestamp=datetime.now())],
    )

    assert response == "local-response"
    assert [m.content for m in provider.messages] == ["cached context", "new task"]


async def test_agent_executor_uses_local_agent(monkeypatch):
    import alphaseek.agent.executor as executor_mod
    from alphaseek.config import Config

    captured: dict[str, Any] = {}

    class FakeLocalAgent:
        def __init__(self, context):
            captured["context"] = context

        async def chat(self, messages, member=None):
            captured["messages"] = messages
            captured["member"] = member
            return "executor-response"

    monkeypatch.setattr(executor_mod, "_LocalAgent", FakeLocalAgent)

    messages_ref = SimpleNamespace(key="messages-key")
    executor = executor_mod.AgentExecutor(
        Config(),
        session_id="session-1",
        messages_ref=messages_ref,
    )

    chunks = [chunk async for chunk in executor.send_message("hello", member="klaus")]

    assert captured["context"].session_id == "session-1"
    assert captured["context"].messages_ref is messages_ref
    assert captured["member"] == "klaus"
    assert captured["messages"][0].content == "hello"
    assert chunks == [(0, "executor-response", False), (0, "", True)]
