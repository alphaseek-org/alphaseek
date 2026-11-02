"""Prometheus metrics of the sr1 server, served at /metrics.

A `search` call is `complete` when the model searched at least once and answered; otherwise the reason says why not
(`no_search`, `no_answer`, `error`; see calls.py). The counters let a dashboard or an alert watch the rates, and the
eval of an a-share run reads them directly (the cluster's Prometheus runs in agent mode and has no query API).
"""

from __future__ import annotations

from typing import Any, Callable

from prometheus_client import CONTENT_TYPE_LATEST, CollectorRegistry, Counter, Gauge, Histogram, generate_latest

REGISTRY = CollectorRegistry()

CALLS = Counter(
    "sr1_search_calls",
    "search calls by model, whether they were complete, and why not",
    ["model", "complete", "reason"],
    registry=REGISTRY,
)
QUERIES = Histogram(
    "sr1_search_queries",
    "web searches made per search call",
    buckets=(0, 1, 2, 3, 4, 6, 8),
    registry=REGISTRY,
)
DURATION = Histogram(
    "sr1_search_duration_seconds",
    "wall time of a search call",
    buckets=(1, 2, 5, 10, 30, 60, 120, 300, 600),
    registry=REGISTRY,
)
LOADED = Gauge("sr1_loaded_models", "search models whose session is open", registry=REGISTRY)


def observe(item: dict[str, Any]) -> None:
    """Count one call, from the entry calls.entry made for it."""
    CALLS.labels(item["model"], str(item["complete"]).lower(), item["reason"] or "none").inc()
    QUERIES.observe(item["searches"])
    DURATION.observe(item["seconds"])


def track_loaded(count: Callable[[], int]) -> None:
    LOADED.set_function(count)


def exposition() -> tuple[bytes, str]:
    return generate_latest(REGISTRY), CONTENT_TYPE_LATEST
