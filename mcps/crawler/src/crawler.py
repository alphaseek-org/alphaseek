"""Crawler service: fetches pages on Flame executors, autoscaled with the pending calls."""

from runtime import RESREQ, WARMUP, service


@service(resreq=RESREQ, warmup=WARMUP)
class Crawler:
    def fetch(self, url: str, max_chars: int = 30_000) -> dict:
        import traceback

        from fetch import fetch_page

        try:
            return fetch_page(url, max_chars=max_chars)
        except Exception:
            # Flame reports a failed task without its cause; keep the traceback in the log.
            print(traceback.format_exc(), flush=True)
            raise
