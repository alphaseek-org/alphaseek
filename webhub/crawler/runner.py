from __future__ import annotations

import logging
import os
from collections.abc import Callable
from typing import Any

logger = logging.getLogger(__name__)

RUNNER_NAME = "webhub-crawler"
RUNNER_DEPENDENCIES = [
    "playwright>=1.40.0",
    "trafilatura>=1.12.0",
    "beautifulsoup4>=4.12.0",
    "redis>=5.0.0",
    "qdrant-client>=1.7.0",
    "openai>=1.0.0",
]

_cached_runner: Any = None


def _get_debug_keep_runner() -> bool:
    return os.environ.get("WEBHUB_DEBUG_KEEP_RUNNER", "").lower() in ("1", "true", "yes")


class FlameRunnerDispatcher:
    def __init__(
        self,
        *,
        name: str = RUNNER_NAME,
        dependencies: list[str] | None = None,
        python_version: str = "3.12",
    ):
        self.name = name
        self.dependencies = dependencies or RUNNER_DEPENDENCIES
        self.python_version = python_version

    def run(
        self,
        task: Callable[..., Any],
        items: list[Any],
        *,
        args: tuple[Any, ...] = (),
        kwargs: dict[str, Any] | None = None,
        error_result: Callable[[Any, str], dict[str, Any]],
        log_message: str,
    ) -> list[dict[str, Any]]:
        global _cached_runner

        if not items:
            return []

        try:
            from flamepy.runner import Runner
        except ImportError as e:
            error = f"flamepy.runner is required for Webhub crawling: {e}"
            return [error_result(item, error) for item in items]

        logger.info(log_message)
        call_kwargs = kwargs or {}
        keep_runner = _get_debug_keep_runner()

        try:
            if keep_runner and _cached_runner is not None:
                runner = _cached_runner
                service = runner.service(task, autoscale=True)
                futures = [service(item, *args, **call_kwargs) for item in items]
                return runner.get(futures)

            runner = Runner(
                self.name,
                dependencies=self.dependencies,
                python_version=self.python_version,
            )

            if keep_runner:
                runner.__enter__()
                _cached_runner = runner
                logger.info("DEBUG: Keeping runner open for reuse")
                service = runner.service(task, autoscale=True)
                futures = [service(item, *args, **call_kwargs) for item in items]
                return runner.get(futures)

            with runner:
                service = runner.service(task, autoscale=True)
                futures = [service(item, *args, **call_kwargs) for item in items]
                return runner.get(futures)
        except Exception as e:
            return [error_result(item, str(e)) for item in items]
