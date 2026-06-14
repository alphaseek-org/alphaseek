"""Compatibility alias for Webhub crawler APIs."""

from __future__ import annotations

import sys

from webhub import crawler as _crawler

sys.modules[__name__] = _crawler
