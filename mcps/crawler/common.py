"""Definitions shared by the crawler MCP server's modules."""

from __future__ import annotations

import os
import re
import sys
from pathlib import Path

# The server's working directory and package root: flamepy.app packages and uploads it to Flame, and
# the executors install src/ from its pyproject.toml. Executor-side modules live in src/.
ROOT = Path(__file__).resolve().parent
SRC = ROOT / "src"

SECRET = re.compile(r"(?i)(bearer\s+|token=|apikey=|api_key=)[A-Za-z0-9._~+/=-]{8,}")


class ToolError(Exception):
    """Expected, model-readable failure."""


def use_src() -> None:
    """Make the executor-side modules (crawler, fetch) importable in this process."""
    if str(SRC) not in sys.path:
        sys.path.insert(0, str(SRC))


def redact(text: str) -> str:
    return SECRET.sub(r"\1***", text)


def env_int(name: str, default: int) -> int:
    return int(os.environ.get(name) or default)
