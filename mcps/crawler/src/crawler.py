"""Crawler service: fetches pages on Flame executors, autoscaled with the pending calls."""

from runtime import RESREQ, WARMUP, service


@service(resreq=RESREQ, warmup=WARMUP)
class Crawler:
    def fetch(self, url: str, max_chars: int = 30_000) -> dict:
        import traceback

        from fetch import fetch_page

        try:
            return fetch_page(url, max_chars=max_chars)
        except Exception as error:
            # Flame reports a task that raised as "failed without error message", so the caller could not
            # tell a refused address from a 404. Return the reason as the result, and keep the traceback.
            print(traceback.format_exc(), flush=True)
            return {"url": url, "error": f"{type(error).__name__}: {error}"}
