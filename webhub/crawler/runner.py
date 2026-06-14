from __future__ import annotations

import logging
from collections.abc import Callable
from typing import Any

logger = logging.getLogger(__name__)

RUNNER_NAME = "webhub-crawler"
RUNNER_DEPENDENCIES = [
    "selenium>=4.20.0",
    "trafilatura>=1.12.0",
    "beautifulsoup4>=4.12.0",
    "redis>=5.0.0",
    "qdrant-client>=1.7.0",
    "openai>=1.0.0",
]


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
        if not items:
            return []

        try:
            from flamepy.runner import Runner
        except ImportError as e:
            error = f"flamepy.runner is required for Webhub crawling: {e}"
            return [error_result(item, error) for item in items]

        logger.info(log_message)
        call_kwargs = kwargs or {}

        try:
            with Runner(
                self.name,
                dependencies=self.dependencies,
                python_version=self.python_version,
            ) as runner:
                service = runner.service(task, autoscale=True)
                futures = [service(item, *args, **call_kwargs) for item in items]
                return runner.get(futures)
        except Exception as e:
            return [error_result(item, str(e)) for item in items]
