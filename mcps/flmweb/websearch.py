"""Web search in the server process: DuckDuckGo and other free engines through the `ddgs` package (no API key).

The free engines rate limit (HTTP 429/202), so a search tries ddgs's own engine rotation first and then
each engine alone, with a pause between failures, and a successful answer is cached for a while (the same
question is often asked again). The server needs outbound network. Returns title, url and snippet for each
hit; the pages are read on Flame executors through the crawler session.
"""

import threading
import time

ENGINES = ("auto", "duckduckgo", "startpage", "yahoo", "mojeek")  # tried in turn until one answers
BACKOFF_SECONDS = 1.5
MAX_SNIPPET_WORDS = 80
CACHE_SECONDS = 20 * 60
CACHE_ENTRIES = 256

_cache: dict[tuple[str, int], tuple[float, list[dict]]] = {}
_lock = threading.Lock()


def _ddg(query: str, max_results: int, backend: str) -> list[dict]:
    from ddgs import DDGS

    return DDGS().text(query, max_results=max_results, backend=backend) or []


def hit(result: dict) -> dict:
    return {
        "title": str(result.get("title", "")).strip(),
        "url": str(result.get("href", "")).strip(),
        "snippet": " ".join(str(result.get("body", "")).split()[:MAX_SNIPPET_WORDS]),
    }


def clear_cache() -> None:
    with _lock:
        _cache.clear()


def _cached(key: tuple[str, int], now: float) -> list[dict] | None:
    with _lock:
        entry = _cache.get(key)
        if entry and now - entry[0] < CACHE_SECONDS:
            return [dict(h) for h in entry[1]]
        _cache.pop(key, None)
    return None


def _remember(key: tuple[str, int], hits: list[dict], now: float) -> None:
    with _lock:
        if len(_cache) >= CACHE_ENTRIES:
            _cache.pop(min(_cache, key=lambda k: _cache[k][0]), None)
        _cache[key] = (now, [dict(h) for h in hits])


def search(
    query: str, max_results: int = 10, *, fetch=_ddg, sleep=time.sleep, clock=time.monotonic
) -> list[dict]:
    """The hits for the query, without those that have no URL; [] when every engine answered with nothing.

    Raises RuntimeError naming each engine and why it failed when none of them answered.
    """
    key = (" ".join(query.lower().split()), max_results)
    cached = _cached(key, clock())
    if cached is not None:
        return cached
    failures = []
    answered = False
    for position, engine in enumerate(ENGINES):
        if position:
            sleep(BACKOFF_SECONDS)
        try:
            hits = [hit(result) for result in fetch(query, max_results, engine)[:max_results]]
        except Exception as error:  # rate limits and network errors are routine
            print(f"web search failed on {engine} ({type(error).__name__}): {error}", flush=True)
            failures.append(f"{engine}: {type(error).__name__}: {str(error)[:120]}")
            continue
        answered = True
        hits = [h for h in hits if h["url"]]
        if hits:
            _remember(key, hits, clock())
            return hits
        failures.append(f"{engine}: no results")
    if answered:
        return []
    raise RuntimeError("every search engine failed (" + "; ".join(failures) + ")")
