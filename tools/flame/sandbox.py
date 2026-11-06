"""Stateful tools: run and run_code in one Flame sandbox (flamepy.agent.Sandbox) per process.

Files under /tmp and installed packages persist between calls. The sandbox is closed on exit.
"""

from __future__ import annotations

import asyncio
import threading
from typing import Any, Mapping

from . import common
from .common import RESULT_NOTE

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
        "files and packages earlier calls left under /tmp. Supply source in `code`, or an absolute "
        "host path to a self-contained Python `script` with its `args`. The script is copied into "
        "the remote /tmp before execution. "
        "It runs one call at a time: for several "
        "independent scripts or snippets use `run_codes`, which runs them in parallel. " + RESULT_NOTE
    ),
    "parameters": {
        "type": "object",
        "properties": {
            "code": {"type": "string", "description": "Script source. Only /tmp is writable."},
            "script": {
                "type": "string",
                "description": (
                    "Absolute host path to a self-contained UTF-8 Python script; a regular file of at most "
                    f"{common.MAX_SCRIPT_BYTES} bytes."
                ),
            },
            "args": {"type": "array", "items": {"type": "string"}, "description": "Arguments for script."},
            "language": common.language_property("Runtime for the script."),
            "cwd": {"type": "string", "description": "Optional working directory."},
            "timeout": common.timeout_property(),
        },
        "oneOf": [{"required": ["code"]}, {"required": ["script"]}],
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


def open_sandbox(sandbox_cls: Any) -> Any:
    """Reconnect to the sandbox, resume it, or create it.

    A closed sandbox keeps its id in Flame, so when a shared sandbox was closed the next one gets a
    numeric suffix (-1, -2, ...).
    """
    base_id = common.sandbox_id()
    for generation in range(common.MAX_GENERATIONS):
        sandbox_id = base_id if generation == 0 else f"{base_id}-{generation}"
        try:
            sandbox = sandbox_cls.connect(sandbox_id)
        except Exception as exc:
            code = common.error_code(exc)
            if code == "NOT_FOUND":
                return sandbox_cls.create(sandbox_id=sandbox_id, image=common.image())
            if code in ("INVALID_ARGUMENT", "INVALID_STATE"):  # closed, or not a sandbox: try the next one
                continue
            raise
        state = sandbox.state
        if state == "suspended":
            sandbox.resume()  # a resumed sandbox starts fresh
            return sandbox
        if state == "open":
            return sandbox
    raise common.ToolError(f"could not open a sandbox named {base_id}")


def get_sandbox(sandbox_cls: Any = None) -> Any:
    """This process's sandbox handle: opened on first use."""
    global _handle
    with _lock:
        if _handle is None:
            if sandbox_cls is None:
                from flamepy.agent import Sandbox as sandbox_cls
            _handle = open_sandbox(sandbox_cls)
        return _handle


def reset() -> None:
    """Forget the handle without closing it, so the next call opens the sandbox again."""
    global _handle
    with _lock:
        _handle = None


def with_sandbox(action: Any, sandbox_cls: Any = None) -> Any:
    """Run action(sandbox); if the sandbox was closed or deleted behind our back, reopen it and retry once."""
    try:
        return action(get_sandbox(sandbox_cls))
    except Exception as exc:
        if common.error_code(exc) not in common.STALE_CODES:
            raise
    reset()
    return action(get_sandbox(sandbox_cls))


def run(args: Mapping[str, Any], *, sandbox_cls: Any = None) -> str:
    cmd = common.text(args.get("cmd"), "cmd")
    result = with_sandbox(
        lambda sandbox: sandbox.run(cmd, cwd=args.get("cwd"), envs=common.run_envs(), timeout=args.get("timeout")),
        sandbox_cls,
    )
    return common.dumps(common.result_dict(result))


def run_code(args: Mapping[str, Any], *, sandbox_cls: Any = None) -> str:
    code, script = args.get("code") or None, args.get("script") or None  # an empty one counts as absent
    if (code is None) == (script is None):
        raise common.ToolError("give either code or script")
    language = common.language(args)
    if script is not None:
        if language != "python":
            raise common.ToolError("scripts run as python")
        code = common.script_source(script, args.get("args", []))
    else:
        code = common.text(code, "code")
    result = with_sandbox(
        lambda sandbox: sandbox.run_code(
            code, language=language, cwd=args.get("cwd"), envs=common.run_envs(), timeout=args.get("timeout")
        ),
        sandbox_cls,
    )
    return common.dumps(common.result_dict(result))


# Hermes also passes session_id/task_id; they do not select a sandbox.
async def handle_run(args: Mapping[str, Any] | None, **_kwargs: Any) -> str:
    return await asyncio.to_thread(run, args or {})


async def handle_run_code(args: Mapping[str, Any] | None, **_kwargs: Any) -> str:
    return await asyncio.to_thread(run_code, args or {})
