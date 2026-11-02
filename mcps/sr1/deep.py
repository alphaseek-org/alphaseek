"""Deep-search models: one rollout service instance per (model, retriever), kept for as long as the server runs.

Each entry is a service instance of the server's Flame application: a vLLM engine on a GPU executor
plus its retriever, a BM25 index of a corpus or a web search provider (executors then need outbound
network). Its session is opened by the first question for a model and closed only when the server exits,
so only that first question pays the load. A search never carries weights: each executor loads the model's latest revision when it starts, and keeps it while it
runs, so an executor that Flame starts later picks up a newer publish and a running one is unchanged. Entries are
bounded in number because each holds a GPU: past the limit a new model is refused, none is closed.

One question runs on one executor at a time, but several questions run at once: each is a task of the model's
session, handed to Flame without queueing here. Flame (autoscaling, no instance cap) starts more executors for the
tasks that are pending, each of the size the service declares (a GPU, and the model loads on its first question), and
when no GPU is free it starts none and the tasks wait. The scheduling is Flame's, not this server's.
"""

from __future__ import annotations

import asyncio
import os
import re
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


class LoadedModel:
    def __init__(self, key: tuple, instance: Any, passages: int):
        self.key, self.instance, self.passages = key, instance, passages
        self.in_flight = 0


class DeepSearch:
    def __init__(
        self,
        cluster: Callable[[], Any],
        *,
        load: Callable[[dict], list[str]] = load_corpus,
        limit: int | None = None,
    ):
        self._cluster, self._load = cluster, load
        self.limit = limit if limit is not None else int(os.environ.get("ALPHASEEK_DEEP_MAX_MODELS") or 2)
        self._models: dict[tuple, LoadedModel] = {}
        self._guard = asyncio.Lock()

    async def ask(
        self,
        model: str,
        corpus: dict | None,
        question: str,
        max_turns: int,
        web: str | None = None,
    ) -> dict:
        loaded = await self._load_model(model, corpus, web)
        item = {"id": "question", "question": question}
        loaded.in_flight += 1
        try:
            future = loaded.instance.generate([item], None, 0, 1, max_turns, 0.0)
            trajectory = (await asyncio.to_thread(future.get))[0]
        except Exception as error:
            raise ToolError(common.redact(f"{type(error).__name__}: {error}")) from error
        finally:
            loaded.in_flight -= 1
        result = {
            "answer": trajectory["answer"],
            "searches": trajectory["searches"],
            "turns": trajectory["turns"],
            "reasoning": trajectory["text"],
            "model": model,
        }
        if web:
            return {**result, "retriever": f"web:{web}", "sources": sources(trajectory["text"])}
        return {**result, "retriever": "corpus", "corpus": corpus["dataset"]}

    async def _load_model(self, model: str, corpus: dict | None, web: str | None) -> LoadedModel:
        key = (
            (model, "web", web)
            if web
            else (model, corpus["dataset"], corpus["config"], corpus["split"], corpus["column"], corpus["limit"])
        )
        async with self._guard:
            loaded = self._models.get(key)
            if loaded is not None:
                return loaded
            if len(self._models) >= self.limit:
                raise ToolError(f"{self.limit} search models are already loaded; no more can be started")
            passages = [] if web else await asyncio.to_thread(self._load, corpus)
            # The service instance is a Flame session; the model loads on its executor at the first question.
            instance = await asyncio.to_thread(self._cluster().rollout, model, passages, web)
            loaded = self._models[key] = LoadedModel(key, instance, len(passages))
            return loaded

    async def close_all(self) -> None:
        for loaded in list(self._models.values()):
            self._models.pop(loaded.key, None)
            await asyncio.to_thread(self._cluster().close_instance, loaded.instance)

    def status(self) -> list[dict[str, Any]]:
        return [
            {
                "model": w.key[0],
                "retriever": f"web:{w.key[2]}" if w.key[1] == "web" else "corpus",
                "corpus": None if w.key[1] == "web" else w.key[1],
                "passages": w.passages,
                "busy": w.in_flight > 0,
                "in_flight": w.in_flight,
            }
            for w in self._models.values()
        ]

    def close_all_sync(self) -> None:
        """Close every model's session; used when the server shuts down."""
        for loaded in list(self._models.values()):
            self._cluster().close_instance(loaded.instance)
        self._models.clear()
