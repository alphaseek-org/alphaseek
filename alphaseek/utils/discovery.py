"""Base discovery class with common path management."""

from __future__ import annotations

import logging
from pathlib import Path

logger = logging.getLogger(__name__)


class BaseDiscovery:
    """Base class providing common discovery path management."""

    def __init__(self, discovery_paths: list[Path] | None = None):
        self._discovery_paths: list[Path] = list(discovery_paths) if discovery_paths else []

    @property
    def discovery_paths(self) -> list[Path]:
        return self._discovery_paths.copy()

    def add_discovery_path(self, path: Path, prepend: bool = False) -> bool:
        """Add a path to discovery paths.

        Args:
            path: Path to add
            prepend: If True, add at beginning (higher priority)

        Returns:
            True if added, False if already present or invalid
        """
        if not path.exists():
            logger.warning(f"Discovery path does not exist: {path}")
            return False

        if path in self._discovery_paths:
            logger.debug(f"Discovery path already registered: {path}")
            return False

        if prepend:
            self._discovery_paths.insert(0, path)
        else:
            self._discovery_paths.append(path)

        logger.debug(f"Added discovery path: {path}")
        return True

    def remove_discovery_path(self, path: Path) -> bool:
        """Remove a path from discovery paths.

        Returns:
            True if removed, False if not found
        """
        if path in self._discovery_paths:
            self._discovery_paths.remove(path)
            logger.debug(f"Removed discovery path: {path}")
            return True
        return False
