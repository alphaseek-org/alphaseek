"""Decorators for filesystem function implementations."""

from __future__ import annotations

import functools
import inspect
import logging
from collections.abc import Callable
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from alphaseek.models import AgentSessionContext

logger = logging.getLogger(__name__)


def requires_write_access(func: Callable) -> Callable:
    """Decorator that checks filesystem write access before execution."""

    @functools.wraps(func)
    async def wrapper(context: AgentSessionContext, *args: Any, **kwargs: Any) -> dict[str, Any]:
        config = context.get_config()
        if config and config.filesystem_read_only:
            func_name = func.__name__
            logger.warning(f"[{func_name}] Filesystem is in read-only mode")
            return {"success": False, "error": "Filesystem is in read-only mode"}
        result = func(context, *args, **kwargs)
        if inspect.isawaitable(result):
            result = await result
        return result

    return wrapper


def filesystem_error_handler(action: str) -> Callable:
    """Decorator for consistent filesystem error handling.

    Args:
        action: Description of the action for error messages (e.g., "write file")
    """

    def decorator(func: Callable) -> Callable:
        @functools.wraps(func)
        async def wrapper(
            context: AgentSessionContext, *args: Any, **kwargs: Any
        ) -> dict[str, Any]:
            func_name = func.__name__
            try:
                result = func(context, *args, **kwargs)
                if inspect.isawaitable(result):
                    result = await result
                return result
            except ValueError as e:
                error = str(e)
                logger.error(f"[{func_name}] Path validation error: {error}")
                return {"success": False, "error": error}
            except PermissionError as e:
                error = f"Permission denied: {e}"
                logger.error(f"[{func_name}] {error}")
                return {"success": False, "error": error}
            except FileNotFoundError as e:
                error = f"File not found: {e}"
                logger.error(f"[{func_name}] {error}")
                return {"success": False, "error": error}
            except Exception as e:
                error = f"Failed to {action}: {e}"
                logger.error(f"[{func_name}] {error}", exc_info=True)
                return {"success": False, "error": error}

        return wrapper

    return decorator
