"""Definitions shared by the sandbox and session tools."""

from __future__ import annotations

import json
import os
import re
import stat
from pathlib import Path
from typing import Any, Mapping

LANGUAGES = ("python", "shell")
DEFAULT_IMAGE = "python:3.12-slim"
MAX_SCRIPT_BYTES = 1024 * 1024

# The sandbox root filesystem is read-only and only /tmp is writable: point pip at /tmp so
# `pip install pkg` works and the package imports in later calls.
RUN_ENVS = {"PIP_TARGET": "/tmp/site-packages", "PYTHONPATH": "/tmp/site-packages"}
# Settings the sandbox gets from this process's environment when set: the support email that outside services such as SEC EDGAR require of their clients.
FORWARDED_ENVS = ("ALPHASEEK_SUPPORT_EMAIL",)


def run_envs() -> dict[str, str]:
    return {**RUN_ENVS, **{name: os.environ[name] for name in FORWARDED_ENVS if os.environ.get(name)}}


RESULT_NOTE = "Returns JSON {exit_code, stdout, stderr}; a nonzero exit_code is a normal result, not a tool failure."


class ToolError(Exception):
    """Expected, model-readable failure."""


def flame_id() -> str:
    """The name of the shared sandbox and session: ALPHASEEK_FLAME_ID (the chart sets <namespace>-<release>)."""
    raw = os.environ.get("ALPHASEEK_FLAME_ID", "").strip().lower()
    return re.sub(r"[^a-z0-9-]+", "-", raw).strip("-") or "default"


# Flame errors that mean a cached handle is closed, suspended, or deleted behind our back.
STALE_CODES = ("INVALID_STATE", "NOT_FOUND")
MAX_GENERATIONS = 20


def sandbox_id() -> str:
    return f"alphaseek-sandbox-{flame_id()}"


def session_id() -> str:
    return f"alphaseek-session-{flame_id()}"


def image() -> str:
    return os.environ.get("ALPHASEEK_SANDBOX_IMAGE") or DEFAULT_IMAGE


def error_code(exc: Exception) -> str | None:
    return getattr(getattr(exc, "code", None), "name", None)


def timeout_property() -> dict[str, Any]:
    return {"type": "number", "exclusiveMinimum": 0, "description": "Optional timeout in seconds."}


def language_property(description: str) -> dict[str, Any]:
    return {"type": "string", "enum": list(LANGUAGES), "default": "python", "description": description}


def text(value: Any, name: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise ToolError(f"{name} must be a non-empty string")
    return value


def language(args: Mapping[str, Any]) -> str:
    value = args.get("language", "python")
    if value not in LANGUAGES:
        raise ToolError(f"language must be one of {', '.join(LANGUAGES)}")
    return value


def result_dict(result: Any) -> dict[str, Any]:
    return {"exit_code": result.exit_code, "stdout": result.stdout_text(), "stderr": result.stderr_text()}


def dumps(payload: Any) -> str:
    return json.dumps(payload, ensure_ascii=False)


def script_roots() -> list[Path]:
    """The host directories a script may be read from: ALPHASEEK_SCRIPT_ROOTS (os.pathsep-separated) when set; else
    ALPHASEEK_ROOT (the deployment's repository, where a step's own scripts are) and the agent's workspace,
    $HERMES_HOME/workspace (where a run writes its reports and the scripts it proposes, and tests them)."""
    configured = os.environ.get("ALPHASEEK_SCRIPT_ROOTS")
    if not configured:
        home = os.environ.get("HERMES_HOME") or "/opt/data"
        configured = os.pathsep.join(
            [os.environ.get("ALPHASEEK_ROOT") or "/opt/alphaseek", os.path.join(home, "workspace")]
        )
    return [Path(root).resolve() for root in configured.split(os.pathsep) if root]


def script_source(script: Any, argv: Any) -> str:
    """Copy an absolute host Python script under a script root into the remote /tmp and execute it with arguments."""
    path = Path(text(script, "script"))
    if not path.is_absolute():
        raise ToolError("script must be an absolute host path")
    path = path.resolve()
    if not any(path.is_relative_to(root) for root in script_roots()):
        raise ToolError("script must be under a script directory of this deployment")
    if argv is None:
        argv = []
    if not isinstance(argv, list) or not all(isinstance(arg, str) for arg in argv):
        raise ToolError("args must be a list of strings")
    try:
        flags = os.O_RDONLY | os.O_NONBLOCK | getattr(os, "O_CLOEXEC", 0) | getattr(os, "O_NOFOLLOW", 0)
        descriptor = os.open(path, flags)
        try:
            info = os.fstat(descriptor)
            if not stat.S_ISREG(info.st_mode):
                raise ToolError(f"script must be a regular file: {path}")
            if info.st_size > MAX_SCRIPT_BYTES:
                raise ToolError(f"script exceeds {MAX_SCRIPT_BYTES} bytes: {path}")
            with os.fdopen(descriptor, "rb", closefd=False) as stream:
                contents = stream.read(MAX_SCRIPT_BYTES + 1)
            if len(contents) > MAX_SCRIPT_BYTES:
                raise ToolError(f"script exceeds {MAX_SCRIPT_BYTES} bytes: {path}")
            source = contents.decode("utf-8")
        finally:
            os.close(descriptor)
    except (OSError, UnicodeError, ValueError) as exc:
        raise ToolError(f"cannot read script {path}: {exc}") from None
    return (
        "import os, runpy, sys, tempfile\n"
        "folder = tempfile.mkdtemp(prefix='alphaseek-script-', dir='/tmp')\n"
        f"target = os.path.join(folder, {path.name!r})\n"
        f"with open(target, 'w', encoding='utf-8') as f: f.write({source!r})\n"
        f"sys.argv = [target] + {argv!r}\n"
        "runpy.run_path(target, run_name='__main__')\n"
    )
