"""Stateful tools: run and run_code in one Flame sandbox (flamepy.agent.Sandbox) per process.

Files under /tmp and installed packages persist between calls. The sandbox is closed on exit.
"""

from __future__ import annotations

import asyncio
import atexit
import threading
from typing import Any, Mapping

from . import common
from .common import RESULT_NOTE, RUN_ENVS

RUN_SCHEMA = {
    "name": "run",
    "description": (
        "Run a shell command in a remote stateful sandbox, away from the local machine. All run and "
        "run_code calls share one sandbox and run one at a time, so files under /tmp and packages "
        "installed with `pip install` persist between calls. Use it for multi-step work where each "
        "step builds on the last. " + RESULT_NOTE
    ),
    "parameters": {
        "type": "object",
        "properties": {
            "cmd": {"type": "string", "description": "Shell command. Only /tmp is writable."},
            "cwd": {"type": "string", "description": "Optional working directory."},
            "timeout": common.timeout_property(),
        },
        "required": ["cmd"],
        "additionalProperties": False,
    },
}

RUN_CODE_SCHEMA = {
    "name": "run_code",
    "description": (
        "Run a Python or shell script in the same remote stateful sandbox as `run`, so it sees the "
        "files and packages earlier calls left under /tmp. " + RESULT_NOTE
    ),
    "parameters": {
        "type": "object",
        "properties": {
            "code": {"type": "string", "description": "Script source. Only /tmp is writable."},
            "language": common.language_property("Runtime for the script."),
            "cwd": {"type": "string", "description": "Optional working directory."},
            "timeout": common.timeout_property(),
        },
        "required": ["code"],
        "additionalProperties": False,
    },
}

_lock = threading.Lock()
_handle: Any = None


def check_available() -> bool:
    try:
        from flamepy.agent import Sandbox  # noqa: F401
    except Exception:
        return False
    return True


def get_sandbox(sandbox_cls: Any = None) -> Any:
    """Reconnect to this run's sandbox or create it."""
    global _handle
    with _lock:
        if _handle is None:
            if sandbox_cls is None:
                from flamepy.agent import Sandbox as sandbox_cls
            sandbox_id = f"alphaseek-sandbox-{common.run_suffix()}"
            try:
                _handle = sandbox_cls.connect(sandbox_id)
            except Exception as exc:
                if common.error_code(exc) != "NOT_FOUND":
                    raise
                _handle = sandbox_cls.create(sandbox_id=sandbox_id, image=common.image())
        return _handle


def close() -> None:
    global _handle
    handle, _handle = _handle, None
    if handle is not None:
        try:
            handle.close()
        except Exception:  # best effort at interpreter exit
            pass


atexit.register(close)


def run(args: Mapping[str, Any], *, sandbox_cls: Any = None) -> str:
    result = get_sandbox(sandbox_cls).run(
        common.text(args.get("cmd"), "cmd"), cwd=args.get("cwd"), envs=RUN_ENVS, timeout=args.get("timeout")
    )
    return common.dumps(common.result_dict(result))


def run_code(args: Mapping[str, Any], *, sandbox_cls: Any = None) -> str:
    result = get_sandbox(sandbox_cls).run_code(
        common.text(args.get("code"), "code"),
        language=common.language(args),
        cwd=args.get("cwd"),
        envs=RUN_ENVS,
        timeout=args.get("timeout"),
    )
    return common.dumps(common.result_dict(result))


# Hermes also passes session_id/task_id; they do not select a sandbox.
async def handle_run(args: Mapping[str, Any] | None, **_kwargs: Any) -> str:
    return await asyncio.to_thread(run, args or {})


async def handle_run_code(args: Mapping[str, Any] | None, **_kwargs: Any) -> str:
    return await asyncio.to_thread(run_code, args or {})
