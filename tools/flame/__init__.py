"""Hermes directory plugin: Flame-backed tools, split like flamepy.agent.

sandbox.py: run, run_code (stateful)    session.py: run_codes (stateless, concurrent)

Hermes replaces PYTHONPATH with its own dependency environment when it starts, so packages installed next to
the plugin (flamepy, in the AlphaSeek image) are not importable from the process the plugin runs in, and the
tools would silently not register. The plugin therefore appends the directory itself. It is appended, not
inserted, so Hermes's own packages win for any dependency both have.
"""

import os
import sys

PYLIBS = os.environ.get("ALPHASEEK_PYLIBS", "/opt/alphaseek/pylibs")
if os.path.isdir(PYLIBS) and PYLIBS not in sys.path:
    sys.path.append(PYLIBS)

from . import sandbox, session  # noqa: E402

TOOLSET = "flame"

TOOLS = (
    (sandbox.RUN_SCHEMA, sandbox.handle_run, sandbox.check_available),
    (sandbox.RUN_CODE_SCHEMA, sandbox.handle_run_code, sandbox.check_available),
    (session.RUN_CODES_SCHEMA, session.handle_run_codes, session.check_available),
)


def register(ctx) -> None:
    for schema, handler, check_fn in TOOLS:
        ctx.register_tool(
            name=schema["name"],
            toolset=TOOLSET,
            schema=schema,
            handler=handler,
            check_fn=check_fn,
            is_async=True,
            description=schema["description"],
        )


__all__ = ["register"]
