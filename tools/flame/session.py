"""Stateless, concurrent tool: run_codes fans snippets out through one Flame session.

Uses flamepy.agent.open_session. Snippets share no state; the session is closed on exit.
"""

from __future__ import annotations

import asyncio
import atexit
import os
import threading
from typing import Any, Mapping

from . import common
from .common import RUN_ENVS

MAX_CODES = 64

RUN_CODES_SCHEMA = {
    "name": "run_codes",
    "description": (
        "Run 1-64 independent Python or shell snippets concurrently, each on its own remote executor, "
        "and wait for all of them. Snippets are stateless: they share no files, `/tmp`, or ordering "
        "with each other or with the `run` sandbox, so each must be self-contained (install and "
        "import within the same snippet). Use it for fan-out work such as one snippet per company or "
        "data partition. Returns a JSON array in input order, each {exit_code, stdout, stderr}; "
        "exit_code -1 means that snippet could not run and stderr holds the error. One failing "
        "snippet does not fail the others."
    ),
    "parameters": {
        "type": "object",
        "properties": {
            "codes": {
                "type": "array",
                "minItems": 1,
                "maxItems": MAX_CODES,
                "items": {"type": "string"},
                "description": "Snippets to run, one per task.",
            },
            "language": common.language_property("Runtime for every snippet."),
            "timeout": common.timeout_property(),
        },
        "required": ["codes"],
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


def get_session(open_session: Any = None) -> Any:
    global _handle
    with _lock:
        if _handle is None:
            if open_session is None:
                from flamepy.agent import open_session
            limit = os.environ.get("ALPHASEEK_MAX_INSTANCES")
            _handle = open_session(
                ssn_id=f"alphaseek-session-{common.run_suffix()}",
                image=common.image(),
                max_instances=int(limit) if limit else None,
            )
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


def run_codes(args: Mapping[str, Any], *, open_session: Any = None) -> str:
    codes = args.get("codes")
    if not isinstance(codes, list) or not 1 <= len(codes) <= MAX_CODES:
        raise common.ToolError(f"codes must be a list of 1-{MAX_CODES} snippets")
    codes = [common.text(code, f"codes[{i}]") for i, code in enumerate(codes)]
    language, timeout = common.language(args), args.get("timeout")
    session = get_session(open_session)
    futures = [session.submit_code(code, language=language, envs=RUN_ENVS, timeout=timeout) for code in codes]
    results = []
    for future in futures:
        try:
            results.append(common.result_dict(future.result()))
        except Exception as exc:  # a snippet that could not run must not hide the others
            results.append({"exit_code": -1, "stdout": "", "stderr": f"{type(exc).__name__}: {exc}"})
    return common.dumps(results)


async def handle_run_codes(args: Mapping[str, Any] | None, **_kwargs: Any) -> str:
    return await asyncio.to_thread(run_codes, args or {})
