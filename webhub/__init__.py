"""Webhub - Web search and crawling CLI with JavaScript support.

A CLI tool that:
1. Reads queries from query.txt (one per line)
2. Uses DuckDuckGo (ddgs) to search
3. If results point to search engines, uses Selenium to extract links
4. Crawls all links using Selenium + trafilatura for JS-rendered content
"""

from __future__ import annotations

__version__ = "0.1.0"
__all__ = ["__version__"]
