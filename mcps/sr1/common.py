"""Definitions shared by the sr1 MCP server's modules."""

from __future__ import annotations

import json
import os
import re
import sys
from pathlib import Path
from typing import Any

# The server's working directory and package root: flamepy.app packages and uploads it to Flame, and
# the executors install src/ from its pyproject.toml. Executor-side modules live in src/.
ROOT = Path(__file__).resolve().parent
SRC = ROOT / "src"

REPO_ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]{0,95}/[A-Za-z0-9][A-Za-z0-9._-]{0,95}")
NAME = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]{0,95}")
TOKEN = re.compile(r"hf_[A-Za-z0-9]{8,}")


class ToolError(Exception):
    """Expected, model-readable failure."""


def use_src() -> None:
    """Make the executor-side modules (rollout, trainer, data, grpo, ...) importable in this process."""
    if str(SRC) not in sys.path:
        sys.path.insert(0, str(SRC))


def dumps(payload: Any) -> str:
    return json.dumps(payload, ensure_ascii=False)


def state_dir() -> Path:
    return Path(os.environ.get("ALPHASEEK_STATE_DIR") or "/data")


def redact(text: str) -> str:
    return TOKEN.sub("hf_***", text)


def tail(text: str, lines: int = 20) -> str:
    return redact("\n".join(text.strip().splitlines()[-lines:]))


def bounded_int(args: dict, key: str, default: int, low: int, high: int) -> int:
    value = args.get(key, default)
    if isinstance(value, bool) or not isinstance(value, int) or not low <= value <= high:
        raise ToolError(f"{key} must be an integer from {low} to {high}")
    return value


def trainers() -> int:
    """Trainer replicas, fixed for the server: the Trainer service is declared as a gang of this size."""
    return int(os.environ.get("ALPHASEEK_TRAINERS") or 1)
