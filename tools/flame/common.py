"""Definitions shared by the sandbox and session tools."""

from __future__ import annotations

import json
import os
import re
from typing import Any, Mapping

LANGUAGES = ("python", "shell")
DEFAULT_IMAGE = "python:3.12-slim"

# The sandbox root filesystem is read-only and only /tmp is writable: point pip at /tmp so
# `pip install pkg` works and the package imports in later calls.
RUN_ENVS = {"PIP_TARGET": "/tmp/site-packages", "PYTHONPATH": "/tmp/site-packages"}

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
