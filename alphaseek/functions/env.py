"""Environment variable functions."""

from __future__ import annotations

import logging
import os
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from alphaseek.models import AgentSessionContext

logger = logging.getLogger(__name__)


async def get_env(
    context: AgentSessionContext,
    name: str,
    default: str | None = None,
) -> dict[str, Any]:
    """Get an environment variable value."""
    try:
        logger.debug(f"[get_env] Getting environment variable: {name}")

        value = os.getenv(name)

        if value is not None:
            logger.info(f"[get_env] Found environment variable: {name}")
            return {
                "success": True,
                "name": name,
                "value": value,
                "found": True,
            }
        if default is not None:
            logger.info(f"[get_env] Environment variable not found, using default: {name}")
            return {
                "success": True,
                "name": name,
                "value": default,
                "found": False,
            }

        logger.info(f"[get_env] Environment variable not found: {name}")
        return {
            "success": True,
            "name": name,
            "value": None,
            "found": False,
        }

    except Exception as e:
        error = f"Failed to get environment variable: {e}"
        logger.error(f"[get_env] {error}", exc_info=True)
        return {
            "success": False,
            "error": error,
        }
