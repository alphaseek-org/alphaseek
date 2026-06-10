"""Tests for the CLI publishing daemon bridge."""

from __future__ import annotations

import logging
from datetime import UTC, datetime
from pathlib import Path

from alphaseek.bridges.cli import CliBridge
from alphaseek.config import Config
from alphaseek.models import DEFAULT_MODEL_TAG, ModelConfig, Session


class FakeExecutor:
    instances: list[FakeExecutor] = []

    def __init__(self, config: Config, session_id: str | None = None):
        self.config = config
        self.session_id = session_id
        self.closed = False
        FakeExecutor.instances.append(self)

    def send_message(self, content: str, member: str | None = None):
        assert "每日 AI 行业分析报告" in content
        assert "报告正文使用中文撰写" in content
        assert "绝不要包含过程叙述" in content
        assert "Now I have comprehensive data" in content
        assert "Let me compile the report" in content
        assert member is None
        yield (0, "---\ntitle: ignored\n---\n## Market Signals\n\nAI industry update.", False)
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
    assert 'notes: "仅供参考，不构成投资建议。"' in content
    assert "categories: [blog]" in content
    assert "title: ignored" not in content
    assert "# AI 行业分析日报 - 2026年6月10日" not in content
    assert "**声明：** 仅供参考，不构成投资建议。" in content
    assert "**Edition:**" not in content
    assert "**Author:**" not in content
    assert "## Market Signals" in content

    assert len(FakeExecutor.instances) == 1
    assert FakeExecutor.instances[0].closed is True
    assert len(FakeSessionManager.saved_sessions) == 1
    assert len(FakeSessionManager.saved_sessions[0].messages) == 2


def test_prompt_requests_content_only(tmp_path: Path):
    bridge = CliBridge(
        make_config(),
        markdown_dir=tmp_path,
        executor_cls=FakeExecutor,
        session_manager_cls=FakeSessionManager,
    )

    prompt = bridge._build_prompt(datetime(2026, 6, 10, 9, 30, tzinfo=UTC))

    assert "只返回 AlphaSeek 将写入 Markdown 文章正文的报告内容段落" in prompt
    assert "报告正文使用中文撰写" in prompt
    assert "不要包含标题" in prompt
    assert "期号" in prompt
    assert "作者/署名" in prompt
    assert "发布日期" in prompt
    assert "备注" in prompt
    assert "免责声明" in prompt
    assert "不要总结报告" in prompt
    assert "绝不要包含过程叙述" in prompt
    assert "Now I have comprehensive data" in prompt
    assert "Let me compile the report" in prompt
    assert "文件路径" in prompt
    assert "创建或发布" in prompt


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
