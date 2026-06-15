from __future__ import annotations

import logging
from collections import deque
from collections.abc import Callable
from typing import Any

from webhub.crawler.utils import _extract_links_from_search_engine
from webhub.search import is_search_engine_url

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
    ) -> list[dict[str, Any]]:
        if not items:
            return []

        try:
            from flamepy.runner import Runner
        except ImportError as e:
            error = f"flamepy.runner is required for Webhub crawling: {e}"
            return [error_result(item, error) for item in items]

        call_kwargs = kwargs or {}

        runner = Runner(
            self.name,
            dependencies=self.dependencies,
            python_version=self.python_version,
        )

        try:
            with runner:
                service = runner.service(task, autoscale=True)
                queue: deque[Any] = deque(items)
                futures: list[Any] = []
                search_engine_count = 0

                while queue:
                    item = queue.popleft()
                    url = item.get("url", "") if isinstance(item, dict) else str(item)

                    if is_search_engine_url(url):
                        search_engine_count += 1
                        query = item.get("query", "") if isinstance(item, dict) else ""
                        extracted = _extract_links_from_search_engine(url, query)
                        queue.extend(extracted)
                    else:
                        futures.append(service(item, *args, **call_kwargs))

                if search_engine_count > 0:
                    logger.info(f"Processed {search_engine_count} search engine URLs, {len(futures)} tasks submitted")

                return runner.get(futures) if futures else []
        except Exception as e:
            return [error_result(item, str(e)) for item in items]
