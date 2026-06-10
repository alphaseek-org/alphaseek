"""Shared utilities for locating package resources."""

import logging
from importlib.resources import as_file, files
from pathlib import Path

logger = logging.getLogger(__name__)


def get_default_data_path(subdir: str) -> Path | None:
    """Get path to a subdirectory in alphaseek/data/.

    Uses three fallback methods to locate package resources:
    1. Direct _path attribute (regular installs)
    2. as_file context manager (editable installs)
    3. __file__ based lookup (fallback)

    Args:
        subdir: Subdirectory name (e.g., "skills", "team")

    Returns:
        Path to the data subdirectory, or None if not found
    """
    try:
        package_files = files("alphaseek")
        resource = package_files.joinpath("data").joinpath(subdir)

        # Method 1: Direct filesystem path (regular installed packages)
        if hasattr(resource, "_path"):
            path = Path(str(resource._path))
            if path.exists() and path.is_dir():
                return path

        # Method 2: as_file context manager (editable installs)
        result_path: Path | None = None
        try:
            with as_file(resource) as path:
                if path.exists() and path.is_dir():
                    result_path = Path(str(path))

            if result_path and result_path.exists() and result_path.is_dir():
                return result_path
            elif result_path:
                logger.warning(
                    f"[RESOURCES] Path invalid after as_file context exit: {result_path}. "
                    "Package may be installed in a non-extractable format."
                )
        except (TypeError, FileNotFoundError, IsADirectoryError):
            pass

        # Method 3: __file__ fallback
        import alphaseek

        if hasattr(alphaseek, "__file__") and alphaseek.__file__:
            path = Path(alphaseek.__file__).parent / "data" / subdir
            if path.exists() and path.is_dir():
                return path

        logger.warning(f"[RESOURCES] Default {subdir} not found in alphaseek package")
        return None

    except (ModuleNotFoundError, TypeError) as e:
        logger.warning(f"[RESOURCES] Could not locate alphaseek package: {e}")
        return None
