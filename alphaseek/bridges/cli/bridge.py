"""CLI bridge daemon for daily AlphaSeek industry analysis publishing."""

from __future__ import annotations

import asyncio
import copy
import logging
import os
import re
import signal
import threading
import time
from datetime import datetime, timedelta
from datetime import time as datetime_time
from pathlib import Path
from typing import Any

from jinja2 import Environment, PackageLoader, StrictUndefined

from alphaseek.agent import AgentExecutor
from alphaseek.config import Config
from alphaseek.session import SessionManager

logger = logging.getLogger(__name__)

DAILY_REPORT_SLUG = "ai-industry-analysis"
DAILY_REPORT_HOUR = 0
DAILY_REPORT_MINUTE = 5
DAILY_REPORT_AUTHOR = "AlphaSeek Research"
DAILY_REPORT_NOTES = "AI生成内容，仅供参考，不构成投资建议。市场有风险，入市需谨慎。"
DAILY_REPORT_PROMPT_TEMPLATE = "daily_stock_report.md.j2"
DAILY_POST_TEMPLATE = "daily_post.md.j2"
DAILY_REPORT_MIN_TOOL_TURNS = 40
VENDOR_REPORT_FILENAME = "vendor_analysis.md"
VENDOR_REPORT_POLL_INTERVAL = 10  # seconds
VENDOR_REPORT_MAX_WAIT = 1800  # 30 minutes
SOURCE_SECTION_RE = re.compile(r"(?im)^#{2,3}\s*(数据来源|资料来源|来源|data sources|sources)\b")
SOURCE_URL_RE = re.compile(r"https?://[^\s<>)\]]+")
PROMPT_TEMPLATE_ENV = Environment(
    loader=PackageLoader("alphaseek.bridges.cli", "prompts"),
    autoescape=False,
    keep_trailing_newline=True,
    undefined=StrictUndefined,
)


class CliBridge:
    """Backend daemon that publishes a daily AI industry analysis post."""

    def __init__(
        self,
        config: Config,
        markdown_dir: Path | None = None,
        executor_cls: type[AgentExecutor] = AgentExecutor,
        session_manager_cls: type[SessionManager] = SessionManager,
        debug_mode: bool = False,
    ):
        self.config = self._config_for_daily_report(config)
        self.markdown_dir = markdown_dir or self._default_markdown_dir()
        self.executor_cls = executor_cls
        self.session_manager_cls = session_manager_cls
        self.debug_mode = debug_mode
        self._shutdown = threading.Event()

    def run(self) -> int:
        """Run the daily publishing daemon in the foreground.

        Returns:
            Exit code (0 for graceful shutdown, 1 for startup failure).
        """
        if not self.config.api_key:
            logger.error("API key is not configured; CLI bridge daemon cannot start")
            print("Error: API key is not configured. Set ALPHASEEK_API_KEY in .env.")
            return 1

        self._install_signal_handlers()
        logger.info("CLI bridge daemon started")
        logger.info("Publishing daily AI industry analysis to %s", self.markdown_dir)
        if self.debug_mode:
            logger.info("CLI bridge debug mode enabled; existing daily reports will regenerate")

        try:
            while not self._shutdown.is_set():
                wait_seconds = self._run_scheduled_once()
                logger.info("Next CLI bridge check in %.0f seconds", wait_seconds)
                self._shutdown.wait(wait_seconds)
        except KeyboardInterrupt:
            logger.info("CLI bridge daemon interrupted")
        finally:
            logger.info("CLI bridge daemon stopped")

        return 0

    def run_once(self, now: datetime | None = None) -> Path | None:
        """Generate and publish today's report.

        Args:
            now: Current local time. Defaults to system local time.

        Returns:
            Path to the written post, or None when today's post already exists in normal mode.
        """
        current_time = now or self._now()
        post_path = self._post_path(current_time)

        if post_path.exists():
            if self.debug_mode:
                logger.info("Debug mode: regenerating existing daily report: %s", post_path)
            else:
                logger.info("Daily report already exists: %s", post_path)
                return None

        logger.info("Generating daily AI industry analysis for %s", current_time.date())
        self._drive_pm_workflow(current_time)

        vendor_report_path = self._vendor_report_path(current_time)
        if not self._wait_for_vendor_report(vendor_report_path):
            raise RuntimeError(f"Vendor report not found after PM workflow: {vendor_report_path}")

        post_content = self._build_post_content(current_time, vendor_report_path)
        self._write_post(post_path, post_content)
        logger.info("Published daily AI industry analysis: %s", post_path)
        return post_path

    def _run_scheduled_once(self) -> float:
        try:
            self.run_once()
            return self._seconds_until_next_daily_run()
        except Exception as e:
            logger.error("Daily AI industry analysis failed: %s", e, exc_info=True)
            return max(float(self.config.bridge_check_interval), 300.0)

    def _drive_pm_workflow(self, now: datetime) -> None:
        """Drive the PM to orchestrate report generation.

        The PM delegates to specialists who write files to _data/reports/{date}/.
        We don't expect meaningful content from the PM response itself.
        """
        session_manager = self.session_manager_cls(self.config)
        session = session_manager.create_session(title=f"AI 行业分析日报 {now.date().isoformat()}")

        prompt = self._build_prompt(now)
        session.add_message(
            "user",
            prompt,
            metadata={
                "bridge": "cli",
                "workflow": "daily_ai_industry_analysis",
                "report_date": now.date().isoformat(),
            },
        )

        session_manager.save_session(session)

        messages_ref = None
        storage = getattr(session_manager, "storage", None)
        if storage and hasattr(storage, "get_messages_ref"):
            messages_ref = storage.get_messages_ref(session.id)
            logger.debug(f"Got messages_ref for session {session.id}: {messages_ref}")

        executor = self.executor_cls(self.config, session_id=session.id, messages_ref=messages_ref)

        pm_member = self._find_pm_member(executor)
        if pm_member:
            logger.info(f"Using PM member '{pm_member}' as report orchestrator")
        else:
            logger.warning("No PM member found, running without member context")

        try:
            response_parts = asyncio.run(
                self._collect_executor_response(executor, prompt, member=pm_member)
            )
        finally:
            close = getattr(executor, "close", None)
            if close:
                close()

        pm_response = "".join(response_parts).strip()
        logger.info("PM workflow completed: %s", pm_response[:200] if pm_response else "(no response)")

        session.add_message(
            "assistant",
            pm_response or "(PM workflow completed)",
            metadata={
                "bridge": "cli",
                "workflow": "daily_ai_industry_analysis",
            },
        )
        session_manager.save_session(session)

    def _vendor_report_path(self, now: datetime) -> Path:
        return self._reports_dir(now) / VENDOR_REPORT_FILENAME

    def _reports_dir(self, now: datetime) -> Path:
        return self.markdown_dir.parent / "_data" / "reports" / now.date().isoformat()

    def _wait_for_vendor_report(self, vendor_report_path: Path, timeout: float | None = None) -> bool:
        """Wait for the vendor report file to appear.

        Returns True if file exists, False if timeout exceeded.
        """
        timeout = timeout or VENDOR_REPORT_MAX_WAIT
        elapsed = 0.0
        while elapsed < timeout:
            if vendor_report_path.exists():
                logger.info("Found vendor report: %s", vendor_report_path)
                return True
            time.sleep(VENDOR_REPORT_POLL_INTERVAL)
            elapsed += VENDOR_REPORT_POLL_INTERVAL
            logger.debug("Waiting for vendor report... (%.0fs elapsed)", elapsed)
        logger.error("Timeout waiting for vendor report: %s", vendor_report_path)
        return False

    def _find_pm_member(self, executor: Any) -> str | None:
        """Find the team member with the PM role.

        Args:
            executor: AgentExecutor instance with team_manager

        Returns:
            Member name with PM role, or None if not found
        """
        try:
            team_manager = getattr(executor.context, "team_manager", None)
            if not team_manager:
                return None

            members = team_manager.discover_members()
            for member_id, member in members.items():
                if member.metadata.role and member.metadata.role.lower() == "pm":
                    return member_id
            return None
        except Exception as e:
            logger.warning(f"Failed to find PM member: {e}")
            return None

    async def _collect_executor_response(
        self, executor: Any, prompt: str, member: str | None = None
    ) -> list[str]:
        response_parts: list[str] = []
        async for _choice_index, content_chunk, _is_complete in executor.send_message(
            prompt, member=member
        ):
            if content_chunk:
                response_parts.append(content_chunk)
        return response_parts

    def _build_prompt(self, now: datetime) -> str:
        report_date = now.date().isoformat()
        template = PROMPT_TEMPLATE_ENV.get_template(DAILY_REPORT_PROMPT_TEMPLATE)
        return template.render(report_date=report_date)

    def _build_post_content(self, now: datetime, vendor_report_path: Path) -> str:
        report_content = vendor_report_path.read_text(encoding="utf-8").strip()
        report_content = self._normalize_report_body(report_content, "")
        self._validate_report_sources(report_content)

        title = f"AI 行业分析日报 - {now.year}年{now.month}月{now.day}日"
        edition = f"{now:%A, %B} {now.day}, {now.year}"

        template = PROMPT_TEMPLATE_ENV.get_template(DAILY_POST_TEMPLATE)
        return template.render(
            title=title,
            date=now.strftime("%Y-%m-%d %H:%M:%S %z").strip(),
            author=DAILY_REPORT_AUTHOR,
            edition=edition,
            notes=DAILY_REPORT_NOTES,
            report_date=now.date().isoformat(),
            report_content=report_content,
        )

    def _normalize_report_body(self, report_body: str, title: str) -> str:
        body = self._strip_markdown_wrapper(self._strip_front_matter(report_body)).strip()
        return body

    def _validate_report_sources(self, report_body: str) -> None:
        body = self._normalize_report_body(report_body, "")
        if not SOURCE_SECTION_RE.search(body):
            raise RuntimeError("agent report is missing a data sources section")
        if not SOURCE_URL_RE.search(body):
            raise RuntimeError("agent report is missing public source URLs")

    @staticmethod
    def _config_for_daily_report(config: Config) -> Config:
        report_config = copy.copy(config)
        report_config.max_tool_turns = max(config.max_tool_turns, DAILY_REPORT_MIN_TOOL_TURNS)
        return report_config

    def _write_post(self, post_path: Path, content: str) -> None:
        post_path.parent.mkdir(parents=True, exist_ok=True)
        tmp_path = post_path.with_suffix(post_path.suffix + ".tmp")
        tmp_path.write_text(content, encoding="utf-8")
        tmp_path.replace(post_path)

    def _post_path(self, now: datetime) -> Path:
        return self.markdown_dir / f"{now.date().isoformat()}-{DAILY_REPORT_SLUG}.md"

    def _default_markdown_dir(self) -> Path:
        if markdown_dir := os.getenv("ALPHASEEK_MARKDOWN_DIR"):
            return Path(markdown_dir).expanduser()

        site_posts = Path.cwd() / "alphaseek-org.github.io" / "_posts"
        if site_posts.exists():
            return site_posts

        return Path.cwd() / "_posts"

    def _seconds_until_next_daily_run(self) -> float:
        now = self._now()
        next_date = now.date() + timedelta(days=1)
        next_run = datetime.combine(
            next_date,
            datetime_time(hour=DAILY_REPORT_HOUR, minute=DAILY_REPORT_MINUTE),
            tzinfo=now.tzinfo,
        )
        return max(60.0, (next_run - now).total_seconds())

    def _now(self) -> datetime:
        return datetime.now().astimezone()

    def _install_signal_handlers(self) -> None:
        if threading.current_thread() is not threading.main_thread():
            return

        for sig in (signal.SIGINT, signal.SIGTERM):
            signal.signal(sig, self._handle_signal)

    def _handle_signal(self, signum: int, _frame: Any) -> None:
        logger.info("CLI bridge daemon received signal %s", signum)
        self._shutdown.set()

    @staticmethod
    def _strip_front_matter(content: str) -> str:
        stripped = content.lstrip()
        if not stripped.startswith("---"):
            return content

        lines = stripped.splitlines()
        if not lines or lines[0].strip() != "---":
            return content

        for index, line in enumerate(lines[1:], start=1):
            if line.strip() == "---":
                return "\n".join(lines[index + 1 :])

        return content

    @staticmethod
    def _strip_markdown_wrapper(content: str) -> str:
        stripped = content.strip()
        if not stripped.startswith("```"):
            return content

        lines = stripped.splitlines()
        if len(lines) >= 2 and lines[-1].strip() == "```":
            return "\n".join(lines[1:-1])

        return content
