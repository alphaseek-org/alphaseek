"""Web retrieval for the Search-R1 loop, as an alternative to a BM25 corpus.

`WebIndex(provider).search(queries, top_k)` has the same shape as `Bm25Index.search`: one list of
passages per query. A passage is "Title (URL): snippet", with the URL up front so the engine's word
limit never cuts it off; it travels with the text the model reads and the server reports it as a
source. Failures return no passages for that query, so one bad
request cannot take the question down. Runs on the rollout executor, which needs outbound network.

Providers: "ddg" (DuckDuckGo through the `ddgs` package; no API key, meant for testing and
light use since it is rate limited and unofficial).
"""

import time

RETRIES = 2
BACKOFF_SECONDS = 1.5
MAX_BODY_WORDS = 80


def _ddg(query: str, top_k: int) -> list[dict]:
    from ddgs import DDGS

    return DDGS().text(query, max_results=top_k) or []


PROVIDERS = {"ddg": _ddg}


def passage(result: dict) -> str:
    body = " ".join(str(result.get("body", "")).split()[:MAX_BODY_WORDS])
    return f"{str(result.get('title', '')).strip()} ({result.get('href', '')}): {body}"


class WebIndex:
    def __init__(self, provider: str = "ddg", sleep=time.sleep):
        if provider not in PROVIDERS:
            raise ValueError(f"unknown web search provider {provider!r}; use one of {sorted(PROVIDERS)}")
        self._fetch, self._sleep = PROVIDERS[provider], sleep

    def search(self, queries: list[str], top_k: int = 3) -> list[list[str]]:
        return [self._one(query, top_k) for query in queries]

    def _one(self, query: str, top_k: int) -> list[str]:
        for attempt in range(RETRIES + 1):
            try:
                return [passage(r) for r in self._fetch(query, top_k)[:top_k]]
            except Exception as error:  # rate limits and network errors are routine
                print(f"web search failed ({type(error).__name__}): {error}", flush=True)
                if attempt < RETRIES:
                    self._sleep(BACKOFF_SECONDS * (attempt + 1))
        return []
