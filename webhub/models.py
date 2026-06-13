"""Data models for webhub."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


@dataclass
class SearchResult:
    """Single search result from DDGS."""

    title: str
    url: str
    body: str
    is_search_engine: bool = False


@dataclass
class CrawlResult:
    """Result from crawling a single URL."""

    url: str
    content: str | None = None
    status: str = "pending"
    error: str | None = None


@dataclass
class QueryResult:
    """Complete result for a single query."""

    query: str
    search_results: list[SearchResult] = field(default_factory=list)
    extracted_links: list[str] = field(default_factory=list)
    crawl_results: list[CrawlResult] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return {
            "query": self.query,
            "search_results": [
                {"title": r.title, "url": r.url, "body": r.body, "is_search_engine": r.is_search_engine}
                for r in self.search_results
            ],
            "extracted_links": self.extracted_links,
            "crawl_results": [
                {"url": r.url, "content": r.content, "status": r.status, "error": r.error}
                for r in self.crawl_results
            ],
        }
