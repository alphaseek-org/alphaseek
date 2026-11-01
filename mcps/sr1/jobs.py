"""Training jobs: start, report, cancel, and hand out checkpoints.

A job is a TrainingJob thread in this server process, so the server holds its Flame application and
sessions for the whole run. State that must outlive the process (job.json, metrics, checkpoint.json,
published.json, result.json) is written under <state dir>/sr1/<job_id>/. A job found on disk with no
live thread (the server restarted) is reported as failed unless it finished.
"""

from __future__ import annotations

import json
import os
import time
from pathlib import Path
from typing import Any, Callable, Mapping

import common
from common import NAME, ToolError
from training import TrainingJob

DEFAULT_BASE_MODEL = "Qwen/Qwen2.5-3B-Instruct"


class Jobs:
    def __init__(self, cluster: Callable[[], Any], *, factory: Callable[..., Any] = TrainingJob):
        self._cluster, self._factory = cluster, factory
        self._jobs: dict[str, Any] = {}

    @staticmethod
    def jobs_dir() -> Path:
        return common.state_dir() / "sr1"

    def folder(self, job_id: Any) -> Path:
        folder = self.jobs_dir() / str(job_id)
        if not (isinstance(job_id, str) and folder.parent == self.jobs_dir() and (folder / "job.json").is_file()):
            raise ToolError(f"unknown job_id {job_id!r}")
        return folder

    def start(self, args: Mapping[str, Any], *, now: Callable = time.gmtime) -> dict:
        namespace = os.environ.get("ALPHASEEK_HF_NAMESPACE")
        if not namespace or not NAME.fullmatch(namespace):
            raise ToolError("ALPHASEEK_HF_NAMESPACE is not configured")
        token = os.environ.get("HF_TOKEN")
        if not token:
            raise ToolError("HF_TOKEN is not configured")
        name = args.get("name") or os.environ.get("ALPHASEEK_HF_MODEL")
        if not isinstance(name, str) or not NAME.fullmatch(name):
            raise ToolError("name must be 1-96 characters of letters, digits, '.', '_' or '-'")
        base = args.get("base_model") or DEFAULT_BASE_MODEL
        if not isinstance(base, str) or not common.REPO_ID.fullmatch(base):
            raise ToolError("base_model must be a Hugging Face repo id like owner/name")
        values = dict(args)
        steps = common.bounded_int(values, "steps", 100, 1, 1000)
        prompts = common.bounded_int(values, "prompts_per_step", 64, 1, 512)
        group = common.bounded_int(values, "group_size", 5, 2, 16)
        limit = int(os.environ.get("ALPHASEEK_MAX_JOBS") or 1)
        if sum(1 for job in self._jobs.values() if job.running) >= limit:
            raise ToolError(f"{limit} training job(s) already running; check status or stop one")

        repo = f"{namespace}/{name}"
        job_id = f"sr1-{time.strftime('%Y%m%d-%H%M%S', now())}-{name[:24]}".lower()
        folder = self.jobs_dir() / job_id
        folder.mkdir(parents=True, exist_ok=False)
        job = self._factory(
            self._cluster(),
            folder,
            job_id=job_id,
            repo=repo,
            base_model=base,
            steps=steps,
            prompts_per_step=prompts,
            group_size=group,
            trainers=common.trainers(),
            hf_token=token,
        )
        meta = {"job_id": job_id, "repo": repo, "base_model": base, "steps": steps, "started": time.time()}
        (folder / "job.json").write_text(json.dumps(meta))
        self._jobs[job_id] = job
        job.start()
        return {**meta, "state": "running"}

    def status(self, job_id: Any = None) -> dict:
        if not job_id:
            found = sorted(p.name for p in self.jobs_dir().glob("sr1-*")) if self.jobs_dir().is_dir() else []
            return {"jobs": found}
        folder = self.folder(job_id)
        meta = json.loads((folder / "job.json").read_text())
        job = self._jobs.get(job_id)
        if job is not None:
            result = {**meta, "state": job.state, "latest": job.latest}
            if job.published:
                result["published"] = job.published
            if job.error:
                result["error"] = job.error
            return result
        # Not in this process: a finished job left result.json; anything else died with the old server.
        finished = folder / "result.json"
        outcome = (
            json.loads(finished.read_text())
            if finished.is_file()
            else {"state": "failed", "error": "the server restarted while the job was running"}
        )
        metrics = folder / "out" / "metrics.jsonl"
        lines = metrics.read_text().strip().splitlines() if metrics.is_file() else []
        result = {**meta, "state": outcome["state"], "latest": json.loads(lines[-1]) if lines else None}
        for key in ("error", "published"):
            if outcome.get(key):
                result[key] = outcome[key]
        return result

    def stop(self, job_id: Any) -> dict:
        self.folder(job_id)
        job = self._jobs.get(job_id)
        if job is None or not job.running:
            raise ToolError(f"job {job_id} is not running")
        job.cancel()  # takes effect at the next step; the run then closes its Flame sessions
        return {"job_id": job_id, "state": "stopping"}

    def checkpoint(self, job_id: Any) -> dict:
        """The latest checkpoint of a job: its base model, version, and the weights in the Flame cache."""
        path = self.folder(job_id) / "out" / "checkpoint.json"
        if not path.is_file():
            raise ToolError(f"job {job_id} has no checkpoint yet")
        return json.loads(path.read_text())

    def stop_all(self) -> None:
        for job in self._jobs.values():
            if job.running:
                job.cancel()
        for job in self._jobs.values():
            if job.running:
                job.thread.join(timeout=60)
