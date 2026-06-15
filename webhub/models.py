"""Data models for webhub."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from typing import Any


@dataclass
class SearchResult:
    title: str
    url: str
    body: str
    is_search_engine: bool = False


@dataclass(frozen=True)
class CrawlCandidate:
    url: str
    query: str
    title: str | None = None


@dataclass
class WebhubConfig:
    redis_url: str = "redis://localhost:6379"
    qdrant_url: str = "http://localhost:6333"
    collection_name: str = "alphaseek_knowledge"
    crawl_interval_seconds: int = 3600
    max_results_per_query: int = 10
    score_threshold: float = 0.7
    max_return_chars_per_result: int = 4000
    seed_queries: list[str] = field(default_factory=list)
    max_queries: int = 0


@dataclass
class WebhubStats:
    queries_processed: int = 0
    urls_crawled: int = 0
    urls_failed: int = 0
    embeddings_generated: int = 0
    errors: int = 0
    last_crawl_time: datetime | None = None

    def to_dict(self) -> dict[str, Any]:
        return {
            "queries_processed": self.queries_processed,
            "urls_crawled": self.urls_crawled,
            "urls_failed": self.urls_failed,
            "embeddings_generated": self.embeddings_generated,
            "errors": self.errors,
            "last_crawl_time": (
                self.last_crawl_time.isoformat()
                if self.last_crawl_time and isinstance(self.last_crawl_time, datetime)
                else self.last_crawl_time
            ),
        }
