from __future__ import annotations

import logging
from collections.abc import Callable
from typing import Any

logger = logging.getLogger(__name__)

RUNNER_NAME = "webhub"
RUNNER_DEPENDENCIES = [
    "ddgs>=6.0.0",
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
        crawl_config: dict[str, Any],
        *,
        name: str = RUNNER_NAME,
        dependencies: list[str] | None = None,
        python_version: str = "3.12",
    ):
        self.crawl_config = crawl_config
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
                futures = [service(item, *args, **call_kwargs) for item in items]
                return runner.get(futures) if futures else []
        except Exception as e:
            return [error_result(item, str(e)) for item in items]

    def search_and_crawl(
        self,
        queries: list[str],
        *,
        max_results_per_query: int = 10,
        crawl_timeout: int = 30,
    ) -> list[dict[str, Any]]:
        if not queries:
            return []

        try:
            from flamepy.runner import Runner
        except ImportError as e:
            logger.error(f"flamepy.runner is required for Webhub: {e}")
            return []

        from webhub.crawler.task import crawl_and_save, search_query

        runner = Runner(
            self.name,
            dependencies=self.dependencies,
            python_version=self.python_version,
        )

        try:
            with runner:
                search_service = runner.service(search_query, autoscale=True)
                crawl_service = runner.service(crawl_and_save, autoscale=True)

                search_futures = [
                    search_service(query, max_results=max_results_per_query)
                    for query in queries
                ]

                logger.info(f"Dispatched {len(search_futures)} search queries to Flame")

                crawl_futures: list[Any] = []
                seen_urls: set[str] = set()

                try:
                    for future in runner.select(search_futures):
                        try:
                            results = future.get()
                            if not results:
                                continue

                            for result in results:
                                url = result.get("url", "")
                                if not url or url in seen_urls:
                                    continue
                                seen_urls.add(url)

                                candidate = {
                                    "url": url,
                                    "query": result.get("query", ""),
                                    "title": result.get("title"),
                                }
                                crawl_futures.append(
                                    crawl_service(
                                        candidate, self.crawl_config, timeout=crawl_timeout
                                    )
                                )
                        except Exception as e:
                            logger.warning(f"Search result processing failed: {e}")
                            continue
                except Exception as e:
                    logger.warning(f"Search pipeline interrupted: {e}, proceeding with {len(crawl_futures)} crawl tasks")

                logger.info(f"Dispatched {len(crawl_futures)} crawl tasks to Flame")

                return runner.get(crawl_futures) if crawl_futures else []

        except Exception as e:
            logger.error(f"Search and crawl failed: {e}")
            return []
