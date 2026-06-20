"""Webhub - Web search, crawling, and RAG knowledge base management.

A CLI tool and library that:
1. Reads queries from Redis
2. Uses DuckDuckGo (ddgs) to search
3. If results point to search engines, extracts links from Selenium-rendered pages
4. Dispatches one Flame runner task per candidate URL
5. Runner tasks check Redis link status, crawl, embed, upsert to Qdrant, and update link status
6. Updates query crawl metadata in Redis
"""

from __future__ import annotations

from webhub.crawl import CrawlTaskConfig, CrawlTaskOutcome, search_and_crawl
from webhub.embedding import EmbeddingService
from webhub.models import (
    CrawlCandidate,
    SearchResult,
    WebhubConfig,
    WebhubStats,
)
from webhub.query import QueryManager
from webhub.vector import VectorStore

__version__ = "0.2.0"
__all__ = [
    "CrawlCandidate",
    "CrawlTaskConfig",
    "CrawlTaskOutcome",
    "EmbeddingService",
    "QueryManager",
    "SearchResult",
    "VectorStore",
    "WebhubConfig",
    "WebhubStats",
    "__version__",
    "search_and_crawl",
]
