"""Warm deep-search models: one rollout service instance per (model, retriever), held until idle.

Each entry is a service instance of the server's Flame application: a vLLM engine on a GPU executor
plus its retriever, a BM25 index of a corpus or a web search provider (executors then need outbound
network). It stays loaded (and holds its GPU) until it has been idle for the
idle timeout or the server exits, so only the first question for a model pays the load. A model
follows a training run by receiving the run's latest weights with each question; the engine applies
them in place when the version changes. Entries are bounded in number because each holds a GPU.
"""

from __future__ import annotations

import asyncio
import os
import re
import time
from typing import Any, Callable

import common
from common import ToolError


def load_corpus(corpus: dict) -> list[str]:
    from datasets import load_dataset

    data = load_dataset(corpus["dataset"], corpus["config"], split=corpus["split"])
    if corpus["column"] not in data.column_names:
        raise ToolError(f"column {corpus['column']!r} not in {corpus['dataset']}; columns: {data.column_names}")
    passages = [str(text).strip() for text in data[corpus["column"]][: corpus["limit"]] if str(text).strip()]
    if not passages:
        raise ToolError(f"no passages in {corpus['dataset']}[{corpus['column']}]")
    return passages


# "Doc 1: Title (URL): snippet"; the URL may itself contain parentheses, e.g. Wikipedia titles.
SOURCE = re.compile(r"\((https?://\S+?)\): ")


def sources(reasoning: str) -> list[str]:
    """The URLs in the <information> blocks the model read, in order, without repeats."""
    found = []
    for block in re.findall(r"<information>(.*?)</information>", reasoning, re.DOTALL):
        for url in SOURCE.findall(block):
            if url not in found:
                found.append(url)
    return found


class WarmModel:
    def __init__(self, key: tuple, instance: Any, passages: int):
        self.key, self.instance, self.passages = key, instance, passages
        self.lock = asyncio.Lock()
        self.last_used = time.monotonic()


class DeepSearch:
    def __init__(
        self,
        cluster: Callable[[], Any],
        *,
        load: Callable[[dict], list[str]] = load_corpus,
        idle_seconds: float | None = None,
        limit: int | None = None,
    ):
        self._cluster, self._load = cluster, load
        self.idle_seconds = (
            idle_seconds if idle_seconds is not None else float(os.environ.get("ALPHASEEK_DEEP_IDLE_SECONDS") or 900)
        )
        self.limit = limit if limit is not None else int(os.environ.get("ALPHASEEK_DEEP_MAX_MODELS") or 2)
        self._models: dict[tuple, WarmModel] = {}
        self._guard = asyncio.Lock()
        self._reaper: asyncio.Task | None = None

    async def ask(
        self,
        model: str,
        corpus: dict | None,
        question: str,
        max_turns: int,
        checkpoint: dict | None = None,
        web: str | None = None,
    ) -> dict:
        warm = await self._warm(model, corpus, web)
        item = {"id": "question", "question": question}
        weights, version = (checkpoint["ref"], checkpoint["version"]) if checkpoint else (None, 0)
        async with warm.lock:
            warm.last_used = time.monotonic()
            try:
                future = warm.instance.generate([item], weights, version, 1, max_turns, 0.0)
                trajectory = (await asyncio.to_thread(future.get))[0]
            except Exception as error:
                raise ToolError(common.redact(f"{type(error).__name__}: {error}")) from error
            finally:
                warm.last_used = time.monotonic()
        result = {
            "answer": trajectory["answer"],
            "searches": trajectory["searches"],
            "turns": trajectory["turns"],
            "reasoning": trajectory["text"],
            "model": model,
            "weights_version": version if weights else None,
        }
        if web:
            return {**result, "retriever": f"web:{web}", "sources": sources(trajectory["text"])}
        return {**result, "retriever": "corpus", "corpus": corpus["dataset"]}

    async def _warm(self, model: str, corpus: dict | None, web: str | None) -> WarmModel:
        key = (
            (model, "web", web)
            if web
            else (model, corpus["dataset"], corpus["config"], corpus["split"], corpus["column"], corpus["limit"])
        )
        async with self._guard:
            if self._reaper is None:
                self._reaper = asyncio.create_task(self._reap())
            warm = self._models.get(key)
            if warm is not None:
                return warm
            await self._make_room()
            passages = [] if web else await asyncio.to_thread(self._load, corpus)
            # The service instance is a Flame session; the model loads on its executor at the first question.
            instance = await asyncio.to_thread(self._cluster().rollout, model, passages, web)
            warm = self._models[key] = WarmModel(key, instance, len(passages))
            return warm

    async def _make_room(self) -> None:
        if len(self._models) < self.limit:
            return
        idle = [w for w in self._models.values() if not w.lock.locked()]
        if not idle:
            raise ToolError(f"all {self.limit} warm models are busy; try again shortly")
        await self._release(min(idle, key=lambda w: w.last_used))

    async def _release(self, warm: WarmModel) -> None:
        self._models.pop(warm.key, None)
        await asyncio.to_thread(self._cluster().close_instance, warm.instance)

    async def _reap(self) -> None:
        while True:
            await asyncio.sleep(min(30.0, max(0.05, self.idle_seconds / 2)))
            now = time.monotonic()
            for warm in list(self._models.values()):
                if not warm.lock.locked() and now - warm.last_used > self.idle_seconds:
                    await self._release(warm)

    async def close_all(self) -> None:
        if self._reaper is not None:
            self._reaper.cancel()
        for warm in list(self._models.values()):
            await self._release(warm)

    def status(self) -> list[dict[str, Any]]:
        now = time.monotonic()
        return [
            {
                "model": w.key[0],
                "retriever": f"web:{w.key[2]}" if w.key[1] == "web" else "corpus",
                "corpus": None if w.key[1] == "web" else w.key[1],
                "passages": w.passages,
                "idle_seconds": round(now - w.last_used),
                "busy": w.lock.locked(),
            }
            for w in self._models.values()
        ]

    def close_all_sync(self) -> None:
        """Release every warm model; used when the server shuts down."""
        for warm in list(self._models.values()):
            self._cluster().close_instance(warm.instance)
        self._models.clear()
