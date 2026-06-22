"""Tests for the CLI publishing daemon bridge."""

from __future__ import annotations

import sys
from argparse import Namespace
from datetime import UTC, datetime
from pathlib import Path

import pytest

import alphaseek.cli as cli_module
from alphaseek.bridges.cli import CliBridge
from alphaseek.bridges.cli.bridge import (
    DAILY_REPORT_MIN_TOOL_TURNS,
    DAILY_REPORT_PROMPT_TEMPLATE,
    VENDOR_REPORT_FILENAME,
)
from alphaseek.config import Config
from alphaseek.models import DEFAULT_MODEL_TAG, ModelConfig, Session


class FakeContext:
    def __init__(self):
        self.team_manager = FakeTeamManager()


class FakeTeamManager:
    def discover_members(self):
        return {}


class FakeExecutor:
    instances: list[FakeExecutor] = []

    def __init__(self, config: Config, session_id: str | None = None, messages_ref: any = None):
        self.config = config
        self.session_id = session_id
        self.messages_ref = messages_ref
        self.closed = False
        self.context = FakeContext()
        FakeExecutor.instances.append(self)

    async def send_message(self, content: str, member: str | None = None):
        yield (0, "Daily report workflow complete. vendor_analysis.md saved.", False)
        yield (0, "", True)

    def close(self) -> None:
        self.closed = True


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


def setup_vendor_report(tmp_path: Path, date_str: str) -> Path:
    """Create the expected vendor_analysis.md file that PM would generate."""
    reports_dir = tmp_path.parent / "_data" / "reports" / date_str
    reports_dir.mkdir(parents=True, exist_ok=True)
    vendor_report = reports_dir / VENDOR_REPORT_FILENAME
    vendor_report.write_text(
        "## AI 厂商分析\n\n"
        "### 市场环境\n\nAI industry update.\n\n"
        "## 数据来源\n\n"
        "- [FRED GDPC1](https://fred.stlouisfed.org/series/GDPC1): "
        "US GDP, 2026-06-10 observation context.\n",
        encoding="utf-8",
    )
    return vendor_report


def test_run_once_writes_daily_post(tmp_path: Path):
    FakeExecutor.instances.clear()
    FakeSessionManager.saved_sessions.clear()
    setup_vendor_report(tmp_path, "2026-06-10")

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
    assert "**声明：** AI生成内容，仅供参考，不构成投资建议。市场有风险，入市需谨慎。" in content
    assert "## AI 厂商分析" in content
    assert "## 数据来源" in content
    assert "https://fred.stlouisfed.org/series/GDPC1" in content

    assert len(FakeExecutor.instances) == 1
    assert FakeExecutor.instances[0].closed is True
    assert len(FakeSessionManager.saved_sessions) == 2


def test_prompt_instructs_pm_to_orchestrate(tmp_path: Path):
    bridge = CliBridge(
        make_config(),
        markdown_dir=tmp_path,
        executor_cls=FakeExecutor,
        session_manager_cls=FakeSessionManager,
    )

    prompt = bridge._build_prompt(datetime(2026, 6, 10, 9, 30, tzinfo=UTC))

    assert "Project Manager" in prompt
    assert "orchestrate" in prompt.lower()
    assert "Do NOT return the report content" in prompt
    assert "2026-06-10" in prompt


def test_prompt_template_lives_under_cli_bridge_prompts():
    template_path = Path("alphaseek/bridges/cli/prompts") / DAILY_REPORT_PROMPT_TEMPLATE

    assert template_path.is_file()
    template = template_path.read_text(encoding="utf-8")
    assert "{{ report_date }}" in template
    assert "orchestrate" in template.lower()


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
    reports_dir = tmp_path.parent / "_data" / "reports" / "2026-06-10"
    reports_dir.mkdir(parents=True, exist_ok=True)
    vendor_report = reports_dir / VENDOR_REPORT_FILENAME
    vendor_report.write_text(
        "## AI 厂商分析\n\nReport without usable source URLs.\n\n"
        "## 数据来源\n\n- FRED GDPC1: US GDP.\n",
        encoding="utf-8",
    )

    bridge = CliBridge(
        make_config(),
        markdown_dir=tmp_path,
        executor_cls=FakeExecutor,
        session_manager_cls=FakeSessionManager,
    )

    with pytest.raises(RuntimeError, match="missing public source URLs"):
        bridge.run_once(datetime(2026, 6, 10, 9, 30, tzinfo=UTC))

    assert not (tmp_path / "2026-06-10-ai-industry-analysis.md").exists()


def test_run_once_raises_when_vendor_report_missing(tmp_path: Path, monkeypatch):
    FakeExecutor.instances.clear()
    FakeSessionManager.saved_sessions.clear()

    bridge = CliBridge(
        make_config(),
        markdown_dir=tmp_path,
        executor_cls=FakeExecutor,
        session_manager_cls=FakeSessionManager,
    )

    monkeypatch.setattr(bridge, "_wait_for_vendor_report", lambda path, timeout=None: False)

    with pytest.raises(RuntimeError, match="Vendor report not found"):
        bridge.run_once(datetime(2026, 6, 10, 9, 30, tzinfo=UTC))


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
    setup_vendor_report(tmp_path, "2026-06-10")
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
    assert "## AI 厂商分析" in content
    assert len(FakeExecutor.instances) == 1
    assert len(FakeSessionManager.saved_sessions) == 2


def test_run_once_debug_mode_preserves_existing_post_when_new_report_invalid(tmp_path: Path):
    FakeExecutor.instances.clear()
    FakeSessionManager.saved_sessions.clear()
    reports_dir = tmp_path.parent / "_data" / "reports" / "2026-06-10"
    reports_dir.mkdir(parents=True, exist_ok=True)
    vendor_report = reports_dir / VENDOR_REPORT_FILENAME
    vendor_report.write_text(
        "## AI 厂商分析\n\nReport without source URLs.\n\n"
        "## 数据来源\n\n- No URLs here.\n",
        encoding="utf-8",
    )
    existing = tmp_path / "2026-06-10-ai-industry-analysis.md"
    existing.write_text("existing", encoding="utf-8")

    bridge = CliBridge(
        make_config(),
        markdown_dir=tmp_path,
        executor_cls=FakeExecutor,
        session_manager_cls=FakeSessionManager,
        debug_mode=True,
    )

    with pytest.raises(RuntimeError, match="missing public source URLs"):
        bridge.run_once(datetime(2026, 6, 10, 9, 30, tzinfo=UTC))

    assert existing.read_text(encoding="utf-8") == "existing"


def test_wait_for_vendor_report_finds_existing_file(tmp_path: Path):
    reports_dir = tmp_path / "_data" / "reports" / "2026-06-10"
    reports_dir.mkdir(parents=True, exist_ok=True)
    vendor_report = reports_dir / VENDOR_REPORT_FILENAME
    vendor_report.write_text("test content", encoding="utf-8")

    bridge = CliBridge(make_config(), markdown_dir=tmp_path / "_posts")
    result = bridge._wait_for_vendor_report(vendor_report, timeout=1.0)

    assert result is True


def test_wait_for_vendor_report_times_out(tmp_path: Path):
    reports_dir = tmp_path / "_data" / "reports" / "2026-06-10"
    reports_dir.mkdir(parents=True, exist_ok=True)
    vendor_report = reports_dir / VENDOR_REPORT_FILENAME

    bridge = CliBridge(make_config(), markdown_dir=tmp_path / "_posts")
    result = bridge._wait_for_vendor_report(vendor_report, timeout=0.1)

    assert result is False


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
