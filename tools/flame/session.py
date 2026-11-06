"""Stateless, concurrent tool: run_codes fans snippets out through one Flame session.

Uses flamepy.agent.open_session. Snippets share no state; the session is closed on exit.
"""

from __future__ import annotations

import asyncio
import os
import threading
from typing import Any, Mapping

from . import common

MAX_CODES = 64

RUN_CODES_SCHEMA = {
    "name": "run_codes",
    "description": (
        "Run 1-64 independent Python or shell snippets concurrently, each on its own "
        "remote executor, and wait for all of them. Supply source snippets in `codes`, or "
        "absolute host paths to self-contained Python `scripts` with their arguments. "
        "Script sources are copied into the remote /tmp before execution. Runs are "
        "stateless: they share no files, `/tmp`, or ordering with each other or with the `run` sandbox, so "
        "each must be self-contained (install and import within the same snippet). Use it for fan-out work "
        "such as one run per company, series or data partition, where each run is independent. Do not "
        "fan out calls to one source that limits its request rate (it answers 429 or blocks): send "
        "those one after another with `run_code`. Returns a JSON array in input order, each "
        "{exit_code, stdout, stderr}; exit_code -1 means that run could not start and stderr holds the "
        "error. One failing run does not fail the others."
    ),
    "parameters": {
        "type": "object",
        "properties": {
            "codes": {
                "type": "array",
                "minItems": 1,
                "maxItems": MAX_CODES,
                "items": {"type": "string"},
                "description": "Source snippets to run, one per task.",
            },
            "scripts": {
                "type": "array",
                "minItems": 1,
                "maxItems": MAX_CODES,
                "items": {
                    "type": "object",
                    "properties": {
                        "script": {
                            "type": "string",
                            "description": (
                                "Absolute host path to a UTF-8 Python script; a regular file of at most "
                                f"{common.MAX_SCRIPT_BYTES} bytes."
                            ),
                        },
                        "args": {"type": "array", "items": {"type": "string"}},
                    },
                    "required": ["script"],
                    "additionalProperties": False,
                },
                "description": "Self-contained Python scripts to copy and run, one per task.",
            },
            "language": common.language_property("Runtime for every snippet."),
            "timeout": common.timeout_property(),
        },
        "oneOf": [{"required": ["codes"]}, {"required": ["scripts"]}],
        "additionalProperties": False,
    },
}

_lock = threading.Lock()
_handle: Any = None


def check_available() -> bool:
    try:
        from flamepy.agent import open_session  # noqa: F401
    except Exception:
        return False
    return True


def session_state(session_id: str) -> str:
    """The Flame session's state (open, suspending, suspended, closed); raises NOT_FOUND when it does not exist."""
    from flamepy.core.client import get_session as core_get_session
    from flamepy.core.types import SessionState

    return SessionState(int(core_get_session(session_id).state)).name.lower()


def get_session(open_session: Any = None, state_of: Any = None) -> Any:
    """This process's session handle: reopened, or created, on first use.

    A closed session keeps its id in Flame, so when a shared session was closed the next one gets a
    numeric suffix (-1, -2, ...).
    """
    global _handle
    with _lock:
        if _handle is None:
            if open_session is None:
                from flamepy.agent import open_session
            state_of = state_of or session_state
            limit = os.environ.get("ALPHASEEK_MAX_INSTANCES")
            base_id = common.session_id()
            for generation in range(common.MAX_GENERATIONS):
                ssn_id = base_id if generation == 0 else f"{base_id}-{generation}"
                try:
                    state = state_of(ssn_id)
                except Exception as exc:
                    if common.error_code(exc) != "NOT_FOUND":
                        raise
                    state = None  # no such session yet: open_session creates it
                if state == "closed":
                    continue
                _handle = open_session(ssn_id=ssn_id, image=common.image(), max_instances=int(limit) if limit else None)
                break
            else:
                raise common.ToolError(f"could not open a session named {base_id}")
        return _handle


def reset() -> None:
    """Forget the handle without closing it, so the next call opens the session again."""
    global _handle
    with _lock:
        _handle = None


def run_codes(args: Mapping[str, Any], *, open_session: Any = None, state_of: Any = None) -> str:
    codes, scripts = args.get("codes"), args.get("scripts")
    if (codes is None) == (scripts is None):
        raise common.ToolError("give either codes or scripts")
    language = common.language(args)
    if scripts is not None:
        if not isinstance(scripts, list) or not 1 <= len(scripts) <= MAX_CODES:
            raise common.ToolError(f"scripts must be a list of 1-{MAX_CODES} entries")
        if language != "python":
            raise common.ToolError("scripts run as python")
        codes = []
        for entry in scripts:
            if not isinstance(entry, Mapping):
                raise common.ToolError("each script entry must be an object with script and optional args")
            codes.append(common.script_source(entry.get("script"), entry.get("args", [])))
    else:
        if not isinstance(codes, list) or not 1 <= len(codes) <= MAX_CODES:
            raise common.ToolError(f"codes must be a list of 1-{MAX_CODES} snippets")
        codes = [common.text(code, f"codes[{i}]") for i, code in enumerate(codes)]
    timeout = args.get("timeout")

    def submit_all() -> list:
        session = get_session(open_session, state_of)
        return [session.submit_code(code, language=language, envs=common.run_envs(), timeout=timeout) for code in codes]

    try:
        futures = submit_all()
    except Exception as exc:  # the session was closed or deleted behind our back: reopen once
        if common.error_code(exc) not in common.STALE_CODES:
            raise
        reset()
        futures = submit_all()
    results = []
    for future in futures:
        try:
            results.append(common.result_dict(future.result()))
        except Exception as exc:  # a snippet that could not run must not hide the others
            results.append({"exit_code": -1, "stdout": "", "stderr": f"{type(exc).__name__}: {exc}"})
    return common.dumps(results)


async def handle_run_codes(args: Mapping[str, Any] | None, **_kwargs: Any) -> str:
    return await asyncio.to_thread(run_codes, args or {})
