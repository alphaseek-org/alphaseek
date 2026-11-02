"""Definitions shared by the sandbox and session tools."""

from __future__ import annotations

import json
import os
import re
from pathlib import Path
from typing import Any, Mapping

LANGUAGES = ("python", "shell")
DEFAULT_IMAGE = "python:3.12-slim"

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


def scripts_dir() -> str:
    """Where skills are installed; a skill's scripts are run from there."""
    return os.environ.get("ALPHASEEK_SKILLS_DIR", "/opt/alphaseek/skills")


def script_source(script: Any, argv: Any) -> str:
    """Python that writes a skill's script into the sandbox's /tmp and runs it with argv, so it can start itself again.

    The script is `<skill>/scripts/<name>.py` under the skills directory.
    """
    root = os.path.realpath(scripts_dir())
    path = os.path.realpath(os.path.join(root, text(script, "script")))
    parts = os.path.relpath(path, root).split(os.sep)
    if not path.startswith(root + os.sep) or not path.endswith(".py") or len(parts) != 3 or parts[1] != "scripts":
        raise ToolError(f"script must be <skill>/scripts/<name>.py under the skills directory: {script}")
    if not isinstance(argv, list) or not all(isinstance(a, str) for a in argv):
        raise ToolError("args must be a list of strings")
    try:
        source = Path(path).read_text(encoding="utf-8")
    except OSError:
        raise ToolError(f"no such script: {script}") from None
    name = os.path.relpath(path, root)
    return (
        "import os, runpy, sys\n"
        f"target = os.path.join('/tmp/alphaseek', {name!r})\n"
        "os.makedirs(os.path.dirname(target), exist_ok=True)\n"
        f"open(target, 'w', encoding='utf-8').write({source!r})\n"
        f"sys.argv = [target] + {argv!r}\n"
        "runpy.run_path(target, run_name='__main__')\n"
    )
