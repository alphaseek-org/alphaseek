"""The server's Flame application, embedded with flamepy.app.

flamepy.app keeps one application per process. The server initializes it once and holds it until it
exits; the crawler service is one instance (a Flame session) of it, autoscaled by Flame with the
pending calls and closed on shutdown. The service is declared with the `@service` decorator in
src/runtime.py, which the server initializes before importing `crawler`.

The application name carries a hash of the executor-side code, so a changed package registers a new
application instead of reusing a stale one. flamepy.app packages the current working directory: the
server must run with the package root (this directory) as its cwd; `start` enforces that.
"""

from __future__ import annotations

import hashlib
import os
import threading
from typing import Any

import common


def code_hash() -> str:
    digest = hashlib.sha256()
    for path in sorted([common.ROOT / "pyproject.toml", *common.SRC.glob("*.py")]):
        digest.update(path.name.encode())
        digest.update(path.read_bytes())
    return digest.hexdigest()[:10]


class Cluster:
    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._app: Any = None
        self._crawler: Any = None
        self.name = f"alphaseek-crawler-{code_hash()}"

    def start(self) -> None:
        with self._lock:
            if self._app is not None:
                return
            common.use_src()
            os.chdir(common.ROOT)  # flamepy.app packages the working directory
            os.environ["ALPHASEEK_APP"] = self.name
            import runtime  # initializes the Flame application (app.init) before the service is declared

            self._app = runtime.app

    def crawler(self) -> Any:
        """The shared crawler service instance, created on first use."""
        self.start()
        with self._lock:
            if self._crawler is None:
                from crawler import Crawler

                self._crawler = Crawler.remote()
            return self._crawler

    def close(self) -> None:
        with self._lock:
            crawler, self._crawler = self._crawler, None
            app, self._app = self._app, None
        try:
            if crawler is not None:
                crawler.close()
        finally:
            if app is not None:
                app.destroy()


_cluster: Cluster | None = None


def cluster() -> Cluster:
    global _cluster
    if _cluster is None:
        _cluster = Cluster()
    return _cluster
