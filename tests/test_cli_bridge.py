"""Tests for the CLI publishing daemon bridge."""

from __future__ import annotations

import logging
import re
import sys
from argparse import Namespace
from datetime import UTC, datetime
from pathlib import Path

import pytest

import alphaseek.cli as cli_module
from alphaseek.bridges.cli import CliBridge
from alphaseek.bridges.cli.bridge import DAILY_REPORT_MIN_TOOL_TURNS, DAILY_REPORT_PROMPT_TEMPLATE
from alphaseek.config import Config
from alphaseek.models import DEFAULT_MODEL_TAG, ModelConfig, Session


class FakeExecutor:
    instances: list[FakeExecutor] = []

    def __init__(self, config: Config, session_id: str | None = None, messages_ref: any = None):
        self.config = config
        self.session_id = session_id
        self.messages_ref = messages_ref
        self.closed = False
        FakeExecutor.instances.append(self)

    async def send_message(self, content: str, member: str | None = None):
        assert "daily AI stock-market macro analysis report" in content
        assert "not an AI industry news roundup" in content
        assert "identify the current macroeconomics analyst with role `macroeco`" in content
        assert (
            "delegate exactly once to that analyst through the team-delegation capability"
            in content
        )
        assert "Send exactly one assignment to the selected macroeconomics analyst" in content
        assert "assign_tasks" not in content
        assert "klaus" not in content.lower()
        assert "TASK: Analyze the macroeconomic backdrop" in content
        assert "both the United States and China" in content
        assert "GDP" in content
        assert "unemployment" in content
        assert "economic-cycle forecast" in content
        assert "bank rates / central-bank policy rates" in content
        assert "for every material data point, indicator, or factual claim" in content
        assert "Both you and the delegated macroeconomics analyst must include sources" in content
        assert "source name and public URL where available" in content
        assert "Do not return a report without source URLs" in content
        assert "Add a final Data Sources section as part of the report body" in content
        assert "- REPO:" not in content
        assert "- ISSUE:" not in content
        assert "- PR:" not in content
        assert "Use the macroeconomics analyst's findings as the analytical backbone" in content
        assert "AI company or industry developments only when they are clearly material" in content
        assert "Cover model releases" not in content
        assert "Write the report body in Chinese" in content
        assert "CRITICAL" in content
        assert "FORBIDDEN" in content
        assert member is None
        yield (
            0,
            (
                "---\ntitle: ignored\n---\n"
                "## Market Signals\n\nAI industry update.\n\n"
                "## 数据来源\n\n"
                "- [FRED GDPC1](https://fred.stlouisfed.org/series/GDPC1): "
                "US GDP, 2026-06-10 observation context.\n"
            ),
            False,
        )
        yield (0, "", True)

    def close(self) -> None:
        self.closed = True


class FakeExecutorWithoutSourceUrls(FakeExecutor):
    async def send_message(self, content: str, member: str | None = None):
        assert member is None
        yield (
            0,
            (
                "## Market Signals\n\nMacro report without usable source URLs.\n\n"
                "## 数据来源\n\n"
                "- FRED GDPC1: US GDP.\n"
            ),
            False,
        )
        yield (0, "", True)


class FakeSessionManager:
    saved_sessions: list[Session] = []

    def __init__(self, config: Config):
        self.config = config

    def create_session(self, title: str = "New Conversation") -> Session:
        return Session.create_new(title=title, provider_config=self.config.get_provider_config())

    def save_session(self, session: Session) -> None:
        FakeSessionManager.saved_sessions.append(session)


def make_config() -> Config:
    config = Config()
    config.provider = "custom"
    config.api_key = "test-key"
    config.model_configs = [
        ModelConfig(
            name="Test Model",
            model="test-model",
            endpoint="/v1/chat/completions",
            tags=[DEFAULT_MODEL_TAG],
        )
    ]
    return config


def test_run_once_writes_daily_post(tmp_path: Path):
    FakeExecutor.instances.clear()
    FakeSessionManager.saved_sessions.clear()

    bridge = CliBridge(
        make_config(),
        markdown_dir=tmp_path,
        executor_cls=FakeExecutor,
        session_manager_cls=FakeSessionManager,
    )

    post_path = bridge.run_once(datetime(2026, 6, 10, 9, 30, tzinfo=UTC))

    assert post_path == tmp_path / "2026-06-10-ai-industry-analysis.md"
    content = post_path.read_text(encoding="utf-8")
    assert 'title: "AI 行业分析日报 - 2026年6月10日"' in content
    assert 'author: "AlphaSeek Research"' in content
    assert 'edition: "Wednesday, June 10, 2026"' in content
    assert 'notes: "AI生成内容，仅供参考，不构成投资建议。市场有风险，入市需谨慎。"' in content
    assert "categories: [blog]" in content
    assert "title: ignored" not in content
    assert "# AI 行业分析日报 - 2026年6月10日" not in content
    assert "**声明：** AI生成内容，仅供参考，不构成投资建议。市场有风险，入市需谨慎。" in content
    assert "**Edition:**" not in content
    assert "**Author:**" not in content
    assert "## Market Signals" in content
    assert "## 数据来源" in content
    assert "https://fred.stlouisfed.org/series/GDPC1" in content

    assert len(FakeExecutor.instances) == 1
    assert FakeExecutor.instances[0].closed is True
    # Session is saved twice: once after user message, once after assistant response
    assert len(FakeSessionManager.saved_sessions) == 2
    assert len(FakeSessionManager.saved_sessions[-1].messages) == 2


def test_prompt_requests_content_only(tmp_path: Path):
    bridge = CliBridge(
        make_config(),
        markdown_dir=tmp_path,
        executor_cls=FakeExecutor,
        session_manager_cls=FakeSessionManager,
    )

    prompt = bridge._build_prompt(datetime(2026, 6, 10, 9, 30, tzinfo=UTC))

    assert "Return only the report content paragraphs" in prompt
    assert "daily AI stock-market macro analysis report" in prompt
    assert "not an AI industry news roundup" in prompt
    assert "identify the current macroeconomics analyst with role `macroeco`" in prompt
    assert "delegate exactly once to that analyst through the team-delegation capability" in prompt
    assert "Send exactly one assignment to the selected macroeconomics analyst" in prompt
    assert "assign_tasks" not in prompt
    assert "klaus" not in prompt.lower()
    assert (
        "TASK: Analyze the macroeconomic backdrop needed for the 2026-06-10 stock market analysis"
        in prompt
    )
    assert "Focus on both the United States and China" in prompt
    assert "must cover the United States and China" in prompt
    assert "GDP and growth momentum, unemployment and labor-market conditions, inflation" in prompt
    assert "next 3-12 month economic-cycle forecast" in prompt
    assert (
        "including GDP, unemployment, economic-cycle forecast, and bank rates / central-bank policy rates"
        in prompt
    )
    assert "for every material data point, indicator, or factual claim" in prompt
    assert "Both you and the delegated macroeconomics analyst must include sources" in prompt
    assert "source name and public URL where available" in prompt
    assert "name the data source and release/date context" in prompt
    assert "Do not return a report without source URLs" in prompt
    assert "Source names without URLs are not sufficient" in prompt
    assert "Add a final Data Sources section as part of the report body" in prompt
    assert "- REPO:" not in prompt
    assert "- ISSUE:" not in prompt
    assert "- PR:" not in prompt
    assert "Use the macroeconomics analyst's findings as the analytical backbone" in prompt
    assert (
        "Make the primary sections cover United States and China macro regimes, GDP/growth momentum, unemployment and labor markets"
        in prompt
    )
    assert "AI company or industry developments only when they are clearly material" in prompt
    assert "Cover model releases" not in prompt
    assert "AI infrastructure, agent systems, enterprise adoption" not in prompt
    assert "Write the report body in Chinese" in prompt
    assert not re.search(r"[\u4e00-\u9fff]", prompt)
    assert "CRITICAL" in prompt
    assert "FORBIDDEN" in prompt
    assert "Now I have comprehensive data" in prompt
    assert "Let me compile the report" in prompt
    assert "Do not include title" in prompt
    assert "edition number" in prompt


def test_prompt_template_lives_under_cli_bridge_prompts():
    template_path = Path("alphaseek/bridges/cli/prompts") / DAILY_REPORT_PROMPT_TEMPLATE

    assert template_path.is_file()
    template = template_path.read_text(encoding="utf-8")
    assert "{{ report_date }}" in template
    assert "daily AI stock-market macro analysis report" in template


def test_cli_bridge_uses_daily_report_tool_turn_budget(tmp_path: Path):
    config = make_config()
    config.max_tool_turns = 12

    bridge = CliBridge(
        config,
        markdown_dir=tmp_path,
        executor_cls=FakeExecutor,
        session_manager_cls=FakeSessionManager,
    )

    assert config.max_tool_turns == 12
    assert bridge.config is not config
    assert bridge.config.max_tool_turns == DAILY_REPORT_MIN_TOOL_TURNS


def test_cli_bridge_preserves_higher_configured_tool_turn_budget(tmp_path: Path):
    config = make_config()
    config.max_tool_turns = DAILY_REPORT_MIN_TOOL_TURNS + 5

    bridge = CliBridge(
        config,
        markdown_dir=tmp_path,
        executor_cls=FakeExecutor,
        session_manager_cls=FakeSessionManager,
    )

    assert bridge.config.max_tool_turns == DAILY_REPORT_MIN_TOOL_TURNS + 5


def test_run_once_rejects_report_without_source_urls(tmp_path: Path):
    FakeExecutor.instances.clear()
    FakeSessionManager.saved_sessions.clear()
    bridge = CliBridge(
        make_config(),
        markdown_dir=tmp_path,
        executor_cls=FakeExecutorWithoutSourceUrls,
        session_manager_cls=FakeSessionManager,
    )

    with pytest.raises(RuntimeError, match="missing public source URLs"):
        bridge.run_once(datetime(2026, 6, 10, 9, 30, tzinfo=UTC))

    assert not (tmp_path / "2026-06-10-ai-industry-analysis.md").exists()
    # Session is saved before validation, so one session exists with only user message
    assert len(FakeSessionManager.saved_sessions) == 1


def test_enable_debug_logging_sets_root_handlers(tmp_path: Path):
    bridge = CliBridge(
        make_config(),
        markdown_dir=tmp_path,
        executor_cls=FakeExecutor,
        session_manager_cls=FakeSessionManager,
    )
    root_logger = logging.getLogger()
    alphaseek_logger = logging.getLogger("alphaseek")
    previous_level = root_logger.level
    previous_alphaseek_level = alphaseek_logger.level
    previous_handlers = list(root_logger.handlers)
    handler = logging.NullHandler()
    handler.setLevel(logging.WARNING)

    try:
        root_logger.handlers = [handler]
        root_logger.setLevel(logging.WARNING)

        bridge._enable_debug_logging()

        assert root_logger.level == logging.DEBUG
        assert logging.getLogger("alphaseek").level == logging.DEBUG
        assert handler.level == logging.DEBUG
    finally:
        root_logger.handlers = previous_handlers
        root_logger.setLevel(previous_level)
        alphaseek_logger.setLevel(previous_alphaseek_level)


def test_run_once_skips_existing_post(tmp_path: Path):
    FakeExecutor.instances.clear()
    existing = tmp_path / "2026-06-10-ai-industry-analysis.md"
    existing.write_text("existing", encoding="utf-8")

    bridge = CliBridge(
        make_config(),
        markdown_dir=tmp_path,
        executor_cls=FakeExecutor,
        session_manager_cls=FakeSessionManager,
    )

    post_path = bridge.run_once(datetime(2026, 6, 10, 9, 30, tzinfo=UTC))

    assert post_path is None
    assert existing.read_text(encoding="utf-8") == "existing"
    assert FakeExecutor.instances == []


def test_run_once_debug_mode_regenerates_existing_post(tmp_path: Path):
    FakeExecutor.instances.clear()
    FakeSessionManager.saved_sessions.clear()
    existing = tmp_path / "2026-06-10-ai-industry-analysis.md"
    existing.write_text("existing", encoding="utf-8")

    bridge = CliBridge(
        make_config(),
        markdown_dir=tmp_path,
        executor_cls=FakeExecutor,
        session_manager_cls=FakeSessionManager,
        debug_mode=True,
    )

    post_path = bridge.run_once(datetime(2026, 6, 10, 9, 30, tzinfo=UTC))

    assert post_path == existing
    content = existing.read_text(encoding="utf-8")
    assert content != "existing"
    assert "## Market Signals" in content
    assert len(FakeExecutor.instances) == 1
    # Session is saved twice: once after user message, once after assistant response
    assert len(FakeSessionManager.saved_sessions) == 2


def test_run_once_debug_mode_preserves_existing_post_when_new_report_invalid(tmp_path: Path):
    FakeExecutor.instances.clear()
    FakeSessionManager.saved_sessions.clear()
    existing = tmp_path / "2026-06-10-ai-industry-analysis.md"
    existing.write_text("existing", encoding="utf-8")

    bridge = CliBridge(
        make_config(),
        markdown_dir=tmp_path,
        executor_cls=FakeExecutorWithoutSourceUrls,
        session_manager_cls=FakeSessionManager,
        debug_mode=True,
    )

    with pytest.raises(RuntimeError, match="missing public source URLs"):
        bridge.run_once(datetime(2026, 6, 10, 9, 30, tzinfo=UTC))

    assert existing.read_text(encoding="utf-8") == "existing"
    # Session is saved before validation, so one session exists with only user message
    assert len(FakeSessionManager.saved_sessions) == 1


def test_parse_args_accepts_debug_flag(monkeypatch):
    monkeypatch.setattr(sys, "argv", ["alphaseek", "--debug"])

    args = cli_module.parse_args()

    assert args.debug is True


def test_run_cli_bridge_passes_debug_flag(monkeypatch):
    created_debug_modes: list[bool] = []

    class FakeBridge:
        def __init__(self, config: Config, debug_mode: bool = False):
            self.config = config
            self.debug_mode = debug_mode
            created_debug_modes.append(debug_mode)

        def run(self) -> int:
            return 0

    monkeypatch.setattr(cli_module, "CliBridge", FakeBridge)
    args = Namespace(daemon=False, debug=True)

    result = cli_module._run_cli_bridge(args, make_config())

    assert result == 0
    assert created_debug_modes == [True]


def test_run_cli_bridge_passes_debug_env(monkeypatch):
    created_debug_modes: list[bool] = []

    class FakeBridge:
        def __init__(self, config: Config, debug_mode: bool = False):
            self.config = config
            self.debug_mode = debug_mode
            created_debug_modes.append(debug_mode)

        def run(self) -> int:
            return 0

    monkeypatch.setattr(cli_module, "CliBridge", FakeBridge)
    monkeypatch.setenv("ALPHASEEK_DEBUG", "true")
    args = Namespace(daemon=False, debug=False)

    result = cli_module._run_cli_bridge(args, make_config())

    assert result == 0
    assert created_debug_modes == [True]


def test_run_cli_bridge_debug_env_can_disable(monkeypatch):
    created_debug_modes: list[bool] = []

    class FakeBridge:
        def __init__(self, config: Config, debug_mode: bool = False):
            self.config = config
            self.debug_mode = debug_mode
            created_debug_modes.append(debug_mode)

        def run(self) -> int:
            return 0

    monkeypatch.setattr(cli_module, "CliBridge", FakeBridge)
    monkeypatch.setenv("ALPHASEEK_DEBUG", "0")
    args = Namespace(daemon=False, debug=False)

    result = cli_module._run_cli_bridge(args, make_config())

    assert result == 0
    assert created_debug_modes == [False]
