"""A Search-R1 training run, driven in-process with flamepy.app (after Flame's examples/rl/search-r1).

The run holds two service instances of the server's Flame application, a trainer gang and a rollout
service, and closes them when it ends. Each step: sample prompts, fan rollouts out to the GPU
executors, compute GRPO advantages, update the trainers, and publish the new weights through the
Flame object cache. At the end the trained model is uploaded to Hugging Face by trainer rank 0.
It runs in its own thread; `cancel` stops it at the next step.
"""

from __future__ import annotations

import json
import random
import threading
import time
import traceback
from pathlib import Path
from typing import Any, Callable

import common

PROMPTS_PER_TASK = 4
MAX_TURNS = 4
LR = 1e-6
KL = 0.001
TRAIN_QUESTIONS = 8000
DEV_QUESTIONS = 500
EVAL_EVERY = 20
EVAL_SIZE = 200
CKPT_EVERY = 20


class Cancelled(Exception):
    pass


def chunks(items: list, size: int) -> list[list]:
    return [items[i : i + size] for i in range(0, len(items), size)]


def gather(futures: list, retry: Callable[[int], Any]) -> tuple[list, int]:
    """Results of futures; a failed call is retried once through `retry(i)`, then dropped."""
    results, dropped = [], 0
    for i, future in enumerate(futures):
        for attempt in (future, None):
            try:
                results.append((attempt or retry(i)).get())
                break
            except Exception as error:  # a lost executor must not stop the run
                print(f"rollout call {i} failed: {error}", flush=True)
        else:
            dropped += 1
    return results, dropped


def rollout_round(
    rollout: Any, parts: list, weights: Any, version: int, n: int, temperature: float
) -> tuple[list, int]:
    """One rollout call per part of the batch, retried once if it fails. Returns (results, dropped)."""

    def call(i: int) -> Any:
        return rollout.generate(parts[i], weights, version, n, MAX_TURNS, temperature)

    return gather([call(i) for i in range(len(parts))], call)


class TrainingJob:
    def __init__(
        self,
        cluster: Any,
        folder: Path,
        *,
        job_id: str,
        repo: str,
        base_model: str,
        steps: int,
        prompts_per_step: int,
        group_size: int,
        trainers: int,
        hf_token: str,
        seed: int = 0,
    ):
        self.cluster, self.folder = cluster, folder
        self.job_id, self.repo, self.base_model = job_id, repo, base_model
        self.steps, self.prompts_per_step, self.group_size = steps, prompts_per_step, group_size
        self.trainers, self.seed = trainers, seed
        self._hf_token = hf_token
        self.state = "running"
        self.error: str | None = None
        self.latest: dict | None = None
        self.published: dict | None = None
        self._cancel = threading.Event()
        self.thread = threading.Thread(target=self._run, name=job_id, daemon=True)

    def start(self) -> None:
        self.thread.start()

    def cancel(self) -> None:
        self._cancel.set()

    @property
    def running(self) -> bool:
        return self.thread.is_alive()

    def _check(self) -> None:
        if self._cancel.is_set():
            raise Cancelled()

    def _run(self) -> None:
        try:
            self._train()
            self.state = "published"
        except Cancelled:
            self.state = "stopped"
        except Exception as error:
            self.state = "failed"
            self.error = common.redact(f"{type(error).__name__}: {error}")
            print(common.redact(traceback.format_exc()), flush=True)
        finally:
            (self.folder / "result.json").write_text(
                json.dumps({"state": self.state, "error": self.error, "published": self.published})
            )

    def _record(self, log: Any, step: int, version: int, **fields: Any) -> None:
        line = {"step": step, "version": version, **fields}
        log.write(json.dumps(line) + "\n")
        log.flush()
        self.latest = line

    def _train(self) -> None:
        common.use_src()
        from data import load_hotpotqa
        from grpo import advantages

        cluster, out = self.cluster, self.folder / "out"
        out.mkdir(parents=True, exist_ok=True)
        rng = random.Random(self.seed)
        run = self.job_id.replace("sr1-", "")[:24]
        train, dev, corpus = load_hotpotqa(TRAIN_QUESTIONS, DEV_QUESTIONS, self.seed)
        dev = dev[:EVAL_SIZE]
        self._check()

        trainer = cluster.trainer(self.base_model, LR, KL, run)
        rollout = cluster.rollout(self.base_model, corpus)
        log = None
        try:
            if self.trainers > 1:
                self._form_group(trainer)
            cluster.register_checkpoint_app()
            weights, version = None, 0
            log = (out / "metrics.jsonl").open("a")

            def evaluate() -> float:
                results, _ = rollout_round(rollout, chunks(dev, PROMPTS_PER_TASK), weights, version, 1, 0.0)
                rewards = [t["reward"] for part in results for t in part]
                return sum(rewards) / max(1, len(rewards))

            def checkpoint(step: int) -> None:
                (out / "checkpoint.json").write_text(
                    json.dumps({"model": self.base_model, "step": step, "version": version, "ref": weights})
                )

            self._record(log, 0, 0, eval_em=evaluate(), note="base model")
            for step in range(1, self.steps + 1):
                self._check()
                started = time.time()
                batch = rng.sample(train, min(self.prompts_per_step, len(train)))
                parts = chunks(batch, PROMPTS_PER_TASK)
                rollout_started = time.time()
                results, dropped = rollout_round(rollout, parts, weights, version, self.group_size, 1.0)
                rollout_seconds = time.time() - rollout_started
                if sum(len(r) for r in results) < 0.9 * len(batch) * self.group_size:
                    print(f"step {step}: too few trajectories ({dropped} calls dropped); skipping", flush=True)
                    continue
                samples, metrics = advantages([t for part in results for t in part])
                total_tokens = sum(sum(s["mask"]) for s in samples)
                # Task input is limited to 128 KB, so the batch goes through the cache.
                batch_ref = cluster.put(samples)
                updates = cluster.get([trainer.update(batch_ref, total_tokens) for _ in range(self.trainers)])
                weights = self._publish_weights(trainer, step)
                version = step
                fields = {
                    **metrics,
                    **updates[0],
                    "dropped": dropped,
                    "step_seconds": time.time() - started,
                    "rollout_seconds": rollout_seconds,
                }
                if step % EVAL_EVERY == 0:
                    fields["eval_em"] = evaluate()
                self._record(log, step, version, **fields)
                if step % CKPT_EVERY == 0 or step == self.steps:
                    checkpoint(step)
            if version != self.steps:
                weights = self._publish_weights(trainer, self.steps)
                version = self.steps
            self._record(log, self.steps, version, eval_em=evaluate(), note="final")
            checkpoint(self.steps)
            self._check()
            self._upload(trainer)
        finally:
            if log is not None:
                log.close()
            cluster.close_instance(trainer)
            cluster.close_instance(rollout)

    def _form_group(self, trainer: Any) -> None:
        """Join the trainer executors into one NCCL group (see Trainer.join)."""
        members = self.cluster.shared_ref()
        port = random.randint(20000, 40000)  # one rendezvous port: every member must dial the same one
        self.cluster.get([trainer.join(members, self.trainers, port) for _ in range(self.trainers)])

    def _publish_weights(self, trainer: Any, version: int) -> dict:
        """The replicas are identical and rank 0 publishes, so the export goes to every replica."""
        for _ in range(3):
            answers = [r for r in self.cluster.get([trainer.export(version) for _ in range(self.trainers)]) if r]
            if answers:
                return answers[0]
        raise RuntimeError("no trainer replica published the weights")

    def _upload(self, trainer: Any) -> None:
        answers = self.cluster.get([trainer.publish(self.repo, self._hf_token, True) for _ in range(self.trainers)])
        published = next((a for a in answers if a), None)
        if published is None:
            raise RuntimeError("no trainer replica published the model")
        self.published = {**published, "step": self.steps}
        (self.folder / "out" / "published.json").write_text(json.dumps(self.published))
