"""Script execution functions backed by Flame."""

from __future__ import annotations

import asyncio
import logging
from typing import TYPE_CHECKING, Any

from alphaseek.functions.sandbox import Sandbox

if TYPE_CHECKING:
    from alphaseek.models import AgentSessionContext

logger = logging.getLogger(__name__)


def run_script(
    context: AgentSessionContext,
    code: str,
    input: str | None = None,
) -> dict[str, Any]:
    """Run a script through the Flame flmexec application.

    flmexec currently returns stdout bytes only. It does not expose the child
    process exit code or stderr through its ScriptOutput schema.
    """
    sandbox = Sandbox(ssn_id=getattr(context, "session_id", None))
    result = asyncio.run(sandbox.run(code, input=input, timeout=600))

    if result["status"] == 0:
        return {
            "success": True,
            "output": result["output"],
        }
    else:
        logger.error(f"[run_script] {result['message']}")
        return {
            "success": False,
            "error": result["message"],
        }
