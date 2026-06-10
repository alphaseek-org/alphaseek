"""CLI bridge daemon for daily AlphaSeek industry analysis publishing."""

from __future__ import annotations

import logging
import os
import signal
import threading
from datetime import datetime, timedelta
from datetime import time as datetime_time
from pathlib import Path
from typing import Any

from alphaseek.agent import AgentExecutor
from alphaseek.config import Config
from alphaseek.session import SessionManager

logger = logging.getLogger(__name__)

DAILY_REPORT_SLUG = "ai-industry-analysis"
DAILY_REPORT_HOUR = 0
DAILY_REPORT_MINUTE = 5
DAILY_REPORT_AUTHOR = "AlphaSeek Research"
DAILY_REPORT_NOTES = "AI生成内容，仅供参考，不构成投资建议。市场有风险，入市需谨慎。"


class CliBridge:
    """Backend daemon that publishes a daily AI industry analysis post."""

    def __init__(
        self,
        config: Config,
        markdown_dir: Path | None = None,
        executor_cls: type[AgentExecutor] = AgentExecutor,
        session_manager_cls: type[SessionManager] = SessionManager,
    ):
        self.config = config
        self.markdown_dir = markdown_dir or self._default_markdown_dir()
        self.executor_cls = executor_cls
        self.session_manager_cls = session_manager_cls
        self._shutdown = threading.Event()

    def run(self) -> int:
        """Run the daily publishing daemon in the foreground.

        Returns:
            Exit code (0 for graceful shutdown, 1 for startup failure).
        """
        self._enable_debug_logging()

        if not self.config.api_key:
            logger.error("API key is not configured; CLI bridge daemon cannot start")
            print("Error: API key is not configured. Set ALPHASEEK_API_KEY in .env.")
            return 1

        self._install_signal_handlers()
        logger.info("CLI bridge daemon started")
        logger.info("Publishing daily AI industry analysis to %s", self.markdown_dir)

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

    def _enable_debug_logging(self) -> None:
        """Enable DEBUG logging while the CLI bridge is under investigation."""
        root_logger = logging.getLogger()
        root_logger.setLevel(logging.DEBUG)
        logging.getLogger("alphaseek").setLevel(logging.DEBUG)

        for handler in root_logger.handlers:
            if handler.level > logging.DEBUG:
                handler.setLevel(logging.DEBUG)

        logger.debug("CLI bridge DEBUG logging enabled for investigation")

    def run_once(self, now: datetime | None = None) -> Path | None:
        """Generate and publish today's report if it does not already exist.

        Args:
            now: Current local time. Defaults to system local time.

        Returns:
            Path to the written post, or None when today's post already exists.
        """
        current_time = now or self._now()
        post_path = self._post_path(current_time)

        if post_path.exists():
            logger.info("Daily report already exists: %s", post_path)
            return None

        logger.info("Generating daily AI industry analysis for %s", current_time.date())
        report_body = self._generate_report(current_time)
        post_content = self._build_post_content(current_time, report_body)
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

    def _generate_report(self, now: datetime) -> str:
        session_manager = self.session_manager_cls(self.config)
        session = session_manager.create_session(
            title=f"AI 行业分析日报 {now.date().isoformat()}"
        )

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

        executor = self.executor_cls(self.config, session_id=session.id)
        response_parts: list[str] = []
        try:
            for _choice_index, content_chunk, _is_complete in executor.send_message(prompt):
                if content_chunk:
                    response_parts.append(content_chunk)
        finally:
            close = getattr(executor, "close", None)
            if close:
                close()

        report_body = "".join(response_parts).strip()
        if not report_body:
            raise RuntimeError("agent returned an empty report")

        session.add_message(
            "assistant",
            report_body,
            metadata={
                "bridge": "cli",
                "workflow": "daily_ai_industry_analysis",
            },
        )
        session_manager.save_session(session)

        return report_body

    def _build_prompt(self, now: datetime) -> str:
        report_date = now.date().isoformat()
        return f"""You are AlphaSeek, a serious AI industry analysis publisher.

Prepare the daily AI industry analysis report for {report_date}.

CRITICAL: Your response must start DIRECTLY with the first section heading (e.g., "## 模型发布") or first content paragraph. Do NOT include ANY preamble, planning text, or meta-commentary.

FORBIDDEN - Never output text like:
- "Now I have comprehensive data"
- "Let me compile the report"
- "Based on the latest information"
- "Here is the report"
- Any sentence describing what you're about to do

Requirements:
- Return only the report content paragraphs that AlphaSeek will write into the Markdown article body.
- Write the report body in Chinese.
- Do not include title, main heading, edition number, author/byline, publication date, YAML front matter, file path, publication status, notes, disclaimers, or footnotes.
- Start directly from the first body section heading (## or ###) or first paragraph.
- Cover model releases, AI infrastructure, agent systems, enterprise adoption, policy, and market signals when relevant.
- Use public sources and links whenever possible. Do not fabricate precise numbers, dates, or citations.
- Distinguish between observed facts and analytical judgments.
- Keep the tone professional and concise, suitable for public research announcements.
"""

    def _build_post_content(self, now: datetime, report_body: str) -> str:
        title = f"AI 行业分析日报 - {now.year}年{now.month}月{now.day}日"
        body = self._normalize_report_body(report_body, title)
        edition = f"{now:%A, %B} {now.day}, {now.year}"
        front_matter = "\n".join(
            [
                "---",
                f'title: "{title}"',
                f"date: {now.strftime('%Y-%m-%d %H:%M:%S %z').strip()}",
                f'author: "{DAILY_REPORT_AUTHOR}"',
                f'edition: "{edition}"',
                f'notes: "{DAILY_REPORT_NOTES}"',
                "categories: [blog]",
                "tags: [ai, industry-analysis, agents]",
                "---",
                "",
            ]
        )
        metadata_block = "\n".join(
            [
                f"**声明：** {DAILY_REPORT_NOTES}",
                "",
                "---",
                "",
            ]
        )
        return f"{front_matter}{metadata_block}{body.rstrip()}\n"

    def _normalize_report_body(self, report_body: str, title: str) -> str:
        body = self._strip_markdown_wrapper(self._strip_front_matter(report_body)).strip()
        return body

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
