"""Definitions shared by the stocks MCP server's modules."""

from __future__ import annotations

import os
import re
from datetime import datetime, timedelta, timezone
from pathlib import Path

SECRET = re.compile(r"(?i)(bearer\s+|token=|apikey=|api_key=)[A-Za-z0-9._~+/=-]{8,}")
CHINA = timezone(timedelta(hours=8))  # China has no daylight saving time, so a fixed offset is exact


class ToolError(Exception):
    """Expected, model-readable failure."""


def redact(text: str) -> str:
    return SECRET.sub(r"\1***", text)


def env_int(name: str, default: int) -> int:
    return int(os.environ.get(name) or default)


def env_float(name: str, default: float) -> float:
    return float(os.environ.get(name) or default)


def state_dir() -> Path:
    return Path(os.environ.get("ALPHASEEK_STATE_DIR") or "/data")


def now_china() -> datetime:
    return datetime.now(CHINA)


def utc_stamp() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
