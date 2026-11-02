"""A record of every `search` call, one JSON line each, so the quality of the search model can be measured.

The log lives next to the training jobs on the server's volume (`<state dir>/sr1/search_calls.jsonl`). A call is
`complete` when the model searched at least once and gave an answer; otherwise `reason` says why not: `no_search`
(it answered or gave up from memory), `no_answer` (it searched but never closed an <answer>, e.g. it ran out of
tokens), or `error`. Writing the log never fails a search.
"""

from __future__ import annotations

import json
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

import common

QUESTION_CHARS, ANSWER_CHARS, SOURCES = 500, 400, 10


def log_path() -> Path:
    return common.state_dir() / "sr1" / "search_calls.jsonl"


def assess(result: dict[str, Any]) -> tuple[bool, str | None]:
    """(complete, reason) of a search result."""
    if not result.get("searches"):
        return False, "no_search"
    if result.get("answer") in (None, ""):
        return False, "no_answer"
    return True, None


def entry(
    question: str, model: str, started: float, result: dict[str, Any] | None, error: str | None = None
) -> dict[str, Any]:
    complete, reason = (False, "error") if result is None else assess(result)
    result = result or {}
    return {
        "at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "model": model,
        "question": question[:QUESTION_CHARS],
        "searches": result.get("searches", 0),
        "turns": result.get("turns", 0),
        "answer": (result.get("answer") or "")[:ANSWER_CHARS] or None,
        "sources": list(result.get("sources") or [])[:SOURCES],
        "complete": complete,
        "reason": reason,
        "error": common.redact(error)[:300] if error else None,
        "seconds": round(time.monotonic() - started, 1),
    }


def record(item: dict[str, Any]) -> None:
    try:
        path = log_path()
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("a", encoding="utf-8") as log:
            log.write(json.dumps(item, ensure_ascii=False) + "\n")
    except OSError:
        pass


def summarize(items: list[dict[str, Any]]) -> dict[str, Any]:
    reasons = {"no_search": 0, "no_answer": 0, "error": 0}
    for item in items:
        if item.get("reason") in reasons:
            reasons[item["reason"]] += 1
    total = len(items)
    return {
        "calls": total,
        "complete": sum(1 for i in items if i.get("complete")),
        **reasons,
        "complete_rate": round(sum(1 for i in items if i.get("complete")) / total, 3) if total else None,
    }


def read(hours: float, now: datetime | None = None) -> list[dict[str, Any]]:
    """The logged calls of the last `hours` hours, oldest first."""
    cutoff = ((now or datetime.now(timezone.utc)) - timedelta(hours=hours)).strftime("%Y-%m-%dT%H:%M:%SZ")
    try:
        lines = log_path().read_text(encoding="utf-8").splitlines()
    except OSError:
        return []
    items = []
    for line in lines:
        try:
            item = json.loads(line)
        except ValueError:
            continue
        if item.get("at", "") >= cutoff:
            items.append(item)
    return items
