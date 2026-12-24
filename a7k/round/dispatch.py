"""Route Hermes assignments to run-scoped Flame agent sessions."""

import base64
import json
import os
import secrets
import time
from pathlib import Path

from runtime import identifier, read_artifact

# Flame can unpack the private image root as 0700. Allow traversal after
# dropping privileges. This command runs only inside the agent session.
COMMAND = """if [ "$(id -u)" = 0 ] && [ "$(stat -c %a /)" = 700 ]; then chmod o+x / || exit 1; fi
exec /opt/hermes/.venv/bin/python /opt/alphaseek/a7k/round/worker.py"""
REMOTE_ROLES = {"exec", "eval", "oppo", "epsilon"}


def open_role():
    from flamepy import VolumeMount
    from flamepy.agent.session import open_session

    return open_session(
        image=os.environ["ALPHASEEK_IMAGE"], volumes={os.environ["ALPHASEEK_VOLUME"]: VolumeMount(mount_path="/shared")}
    )


def response(future, deadline):
    result = future.result(timeout=max(0, deadline - time.monotonic()))
    if not result.ok:
        raise RuntimeError(f"remote command exited {result.exit_code}")
    data = json.loads(result.stdout_text())
    if not isinstance(data, dict):
        raise ValueError("invalid remote response")
    return data


class Team:
    def __init__(self, run: Path, config):
        self.run = run
        self.sessions = {}
        self.used = set()
        self.reports = {}
        self.history = []
        self.env = {
            key: os.environ[key]
            for key in (
                "ALPHASEEK_LLM_MODEL",
                "ALPHASEEK_LLM_API_KEY",
                "ALPHASEEK_LLM_BASE_URL",
                "ALPHASEEK_LLM_API_MODE",
                "ALPHASEEK_MCP_TOKEN",
                "FIRECRAWL_API_KEY",
                "ALPHASEEK_SUPPORT_EMAIL",
            )
            if key in os.environ
        }
        self.env.update({k: v for k, v in os.environ.items() if k.startswith("ALPHASEEK_LLM_API_KEY_")})
        # runsc splits environment entries at commas.
        # Transport the original YAML without exposing separators to its parser.
        self.env.update(
            A7K_CONFIG_B64=base64.b64encode(config.encode()).decode(),
            ALPHASEEK_RUN=run.name,
            ALPHASEEK_INTENT=run.parent.name,
        )

    def close(self):
        for session in self.sessions.values():
            try:
                session.close()
            except Exception as exc:
                print(f"session cleanup failed: {type(exc).__name__}", flush=True)

    def submit(self, task, seconds, probe=False):
        data = dict(task, intent=self.run.parent.name, run_id=self.run.name)
        env = {} if probe else dict(self.env, A7K_TIMEOUT=str(seconds))
        return self.sessions[task["role"]].submit_code(
            COMMAND, input=json.dumps(data).encode(), envs=env, timeout=seconds
        )

    def start(self, roles, *, retry=True):
        new = set(roles) - self.sessions.keys()
        if not new:
            return
        nonce = secrets.token_hex(12)
        folder = self.run / ".probe" / nonce
        folder.mkdir(parents=True)
        challenge = secrets.token_hex()
        (folder / "challenge").write_text(challenge)
        # Leave time for a cold image pull before the 60-second probe executes.
        deadline = time.monotonic() + 600
        probes = {}
        for role in sorted(new):
            try:
                self.sessions[role] = open_role()
                probes[role] = self.submit({"role": role, "probe": nonce, "task_id": "probe"}, 60, True)
            except Exception as exc:
                raise RuntimeError(f"cannot open/probe {role} on volume {os.environ.get('ALPHASEEK_VOLUME')}") from exc
        for role, future in probes.items():
            try:
                data = response(future, deadline)
                if data != {"status": "ready", "role": role} or read_artifact(folder, role) != f"{role}:{challenge}":
                    raise ValueError("challenge mismatch")
            except Exception as exc:
                # Only the read/write challenge can be retried safely on a lost watch.
                # A fresh nonce isolates any late reply. Never replay research.
                if retry and "RST_STREAM" in str(exc):
                    self.sessions[role].close()
                    del self.sessions[role]
                    self.start([role], retry=False)
                    continue
                raise RuntimeError(
                    f"NFS probe failed for {role} at {folder} on volume {os.environ.get('ALPHASEEK_VOLUME')}"
                ) from exc

    def assign(self, tasks):
        if not isinstance(tasks, list) or not tasks:
            raise ValueError("expected assignments")
        batch = set()
        for task in tasks:
            if not isinstance(task, dict) or set(task) != {"task_id", "role", "inputs", "description"}:
                raise ValueError("invalid assignment fields")
            key = identifier(task["task_id"])
            role = identifier(task["role"])
            if role not in REMOTE_ROLES or key in self.used or key in batch:
                raise ValueError("unknown role or reused task ID")
            batch.add(key)
            if not isinstance(task["description"], str) or not task["description"].strip():
                raise ValueError("missing task description")
            refs = task["inputs"]
            if not isinstance(refs, list) or any(r not in self.reports and r != "snapshot/goal.md" for r in refs):
                raise ValueError("unaccepted input")
            if role == "epsilon" and any(r != "snapshot/goal.md" for r in refs):
                raise ValueError("exploration requires goal alone")
            if role == "oppo" and any(r.startswith("eval/") for r in refs):
                raise ValueError("opposition must be independent")
            if role == "eval" and not any(r.startswith("exec/") for r in refs):
                raise ValueError("evaluation requires research findings")
        self.used.update(batch)
        self.start(t["role"] for t in tasks)
        pending = []
        for task in tasks:
            try:
                # Give every submission its own timeout, including time to return the result.
                expires = time.monotonic() + 930
                pending.append((task, self.submit(task, 900), expires))
            except Exception as exc:
                self.record(task, {"error": type(exc).__name__})
        for task, future, expires in pending:
            try:
                result = response(future, expires)
                key, role = task["task_id"], task["role"]
                if result.get("task_id") != key or result.get("status") != "complete":
                    raise ValueError("missing completion")
                refs = result["artifacts"]
                if not isinstance(refs, list) or not refs:
                    raise ValueError("missing artifacts")
                base = self.run / role / key
                if base.resolve().parent.parent != self.run.resolve() or base.is_symlink() or base.parent.is_symlink():
                    raise ValueError("invalid task directory")
                outputs = {}
                for ref in refs:
                    if ref != f"{role}/{key}/{identifier(Path(ref).name)}":
                        raise ValueError("wrong output directory")
                    outputs[ref] = read_artifact(self.run, ref)
                self.reports.update(outputs)
                self.record(task, {"artifacts": refs})
            except Exception as exc:
                self.record(task, {"error": type(exc).__name__})

    def record(self, task, outcome):
        entry = dict(task, session=self.sessions[task["role"]].id, **outcome)
        self.history.append(entry)
        with (self.run / "trace.jsonl").open("a") as log:
            print(json.dumps(entry), file=log)
