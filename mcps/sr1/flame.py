"""The server's Flame application, embedded with flamepy.app.

flamepy.app keeps one application per process. The server initializes it once and holds it until it
exits, so every deep-search model and every training run is a service instance (a Flame session)
of the same application. A search model's session is closed when the server exits, a training run's when it is done. Nothing is launched as a subprocess.

The services are declared with the `@service` decorator in src/runtime.py, which the server initializes
before importing the service modules; the executor counts are the server's ALPHASEEK_ROLLOUTS and
ALPHASEEK_TRAINERS. The application name carries a hash of the executor-side code, so a changed package registers a new
application instead of reusing a stale one. flamepy.app packages the current working directory:
the server must run with the package root (this directory) as its cwd; `start` enforces that.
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
    """Declares and creates the Rollout and Trainer services of the process-wide Flame app."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._app: Any = None
        self.name = f"alphaseek-sr1-{code_hash()}"

    def start(self) -> None:
        with self._lock:
            if self._app is not None:
                return
            common.use_src()
            os.chdir(common.ROOT)  # flamepy.app packages the working directory
            os.environ["ALPHASEEK_APP"] = self.name
            import runtime  # initializes the Flame application (app.init) before the services are declared

            self._app = runtime.app

    def rollout(self, model: str, corpus: list[str], web: str | None = None) -> Any:
        """A rollout service: one vLLM engine per GPU executor, ALPHASEEK_ROLLOUTS up front, autoscaled.

        Retrieval is BM25 over `corpus`, or the web provider `web` (then `corpus` is ignored)."""
        self.start()
        from rollout import Rollout

        return Rollout.remote(model, corpus, self.name, web=web, token=os.environ.get("HF_TOKEN"))

    def trainer(self, model: str, lr: float, kl_coef: float, run: str) -> Any:
        """A trainer gang of ALPHASEEK_TRAINERS GPU executors."""
        self.start()
        from trainer import Trainer

        return Trainer.remote(model, lr, kl_coef, run=run, token=os.environ.get("HF_TOKEN"))

    def get(self, futures: list) -> list:
        return self._app.get(futures)

    def put(self, value: Any) -> Any:
        return self._app.put(value)

    def shared_ref(self) -> dict:
        """An empty shared cache object, which the trainer replicas use to find each other."""
        from flamepy.core import ObjectKey, put_object

        ref = put_object(ObjectKey.for_shared(self.name).to_prefix(), b"")
        return {"endpoint": ref.endpoint, "key": ref.key, "version": ref.version}

    def register_checkpoint_app(self) -> None:
        """Register the placeholder application that owns published weights, once."""
        import flamepy
        from constants import CHECKPOINT_PREFIX_APP

        try:
            registered = flamepy.get_application(CHECKPOINT_PREFIX_APP) is not None
        except Exception:
            registered = False
        if not registered:
            flamepy.register_application(
                CHECKPOINT_PREFIX_APP,
                flamepy.ApplicationAttributes(description="Search-R1 checkpoints: holds cache objects, never runs"),
            )

    @staticmethod
    def close_instance(instance: Any) -> None:
        try:
            instance.close()
        except Exception:  # best effort: the session may already be gone
            pass

    def close(self) -> None:
        with self._lock:
            app, self._app = self._app, None
        if app is not None:
            app.destroy()


_cluster: Cluster | None = None


def cluster() -> Cluster:
    global _cluster
    if _cluster is None:
        _cluster = Cluster()
    return _cluster
