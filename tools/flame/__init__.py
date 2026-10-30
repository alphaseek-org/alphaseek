"""Hermes directory plugin: Flame-backed tools, split like flamepy.agent.

sandbox.py: run, run_code (stateful)    session.py: run_codes (stateless, concurrent)
"""

from . import sandbox, session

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
