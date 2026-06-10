"""Built-in functions for Alphaseek AI agents.

This package provides low-level function primitives that can be used by:
1. AI directly (via OpenAI function calling)
2. Skills (as building blocks for workflows)

The FunctionManager provides a simple interface for registering and executing
functions.
"""

from alphaseek.functions.manager import FunctionManager

__all__ = ["FunctionManager"]
