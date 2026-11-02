"""The network the search benchmark needs: the LLM that normalizes ledger rows, and a page fetcher for grounding.

Standard library only. Both are injected into the harvester and scorer so tests run offline.
"""

from __future__ import annotations

import http.client
import json
import os
import re
import time
import urllib.request

from sr1_train import call_tool


def llm_settings(config_text: str) -> dict:
    """The model name and endpoint of a Hermes config.yaml (the chart writes `model:` with default and base_url)."""
    model = re.search(r"^\s+default:\s*[\"']?([^\"'\n]+)", config_text, re.MULTILINE)
    base = re.search(r"^\s+base_url:\s*[\"']?([^\"'\n]+)", config_text, re.MULTILINE)
    return {"model": model.group(1).strip() if model else "", "base_url": base.group(1).strip() if base else ""}


def chat(settings: dict, system: str, user: str, timeout: int = 180) -> str:
    """One chat completion against an OpenAI-compatible endpoint; the key comes from ALPHASEEK_LLM_API_KEY."""
    body = json.dumps(
        {
            "model": settings["model"],
            "temperature": 0,
            "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}],
        }  # fmt: skip
    ).encode()
    request = urllib.request.Request(
        settings["base_url"].rstrip("/") + "/chat/completions",
        data=body,
        headers={
            "Authorization": f"Bearer {os.environ.get('ALPHASEEK_LLM_API_KEY', '')}",
            "Content-Type": "application/json",
        },
    )
    for attempt in range(3):  # a dropped connection or a rate limit is retried
        try:
            with urllib.request.urlopen(request, timeout=timeout) as response:
                return json.loads(response.read())["choices"][0]["message"]["content"]
        except (OSError, http.client.HTTPException):
            if attempt == 2:
                raise
            time.sleep(5 * (attempt + 1))
    raise RuntimeError("unreachable")


class Fetcher:
    """Reads a page as text: through the crawler MCP when its URL is set, else directly. Paced, cached."""

    def __init__(self, crawler_url: str = "", token: str = "", spacing: float = 1.0, user_agent: str = ""):
        self.crawler_url, self.token, self.spacing = crawler_url, token, spacing
        self.user_agent = user_agent or "alphaseek-bench"
        self.cache: dict[str, tuple[bool, str]] = {}
        self.failures: list[str] = []  # why pages could not be read, so a broken fetcher is not mistaken for a result
        self.last = 0.0

    def get(self, url: str) -> tuple[bool, str]:
        """(resolved, text): resolved is False when the page could not be read."""
        if url in self.cache:
            return self.cache[url]
        wait = self.last + self.spacing - time.monotonic()
        if wait > 0:
            time.sleep(wait)
        try:
            result = self.crawl(url) if self.crawler_url else self.direct(url)
            if not result[0]:
                self.failures.append(f"{url}: not resolved")
        except Exception as error:
            result = (False, "")
            self.failures.append(f"{url}: {type(error).__name__}: {str(error)[:150]}")
        self.last = time.monotonic()
        self.cache[url] = result
        return result

    def crawl(self, url: str) -> tuple[bool, str]:
        reply = call_tool(self.crawler_url, self.token, "crawl", {"urls": [url], "max_chars": 100000})
        # One URL comes back as that page's dict (the server returns each list item as its own content block); a list
        # or {"result": [...]} is read too.
        if isinstance(reply, dict) and "result" in reply:
            reply = reply["result"]
        page = (reply[0] if reply else {}) if isinstance(reply, list) else reply
        return ("error" not in page and page.get("status", 200) < 400, page.get("content", "") or "")

    def direct(self, url: str) -> tuple[bool, str]:
        request = urllib.request.Request(url, headers={"User-Agent": self.user_agent})
        with urllib.request.urlopen(request, timeout=60) as response:
            return True, response.read(2_000_000).decode("utf-8", "replace")
