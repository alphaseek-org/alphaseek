from __future__ import annotations

import logging
from pathlib import Path
from typing import TYPE_CHECKING, Any

from alphaseek.functions.decorators import filesystem_error_handler, requires_write_access

if TYPE_CHECKING:
    from alphaseek.models import AgentSessionContext
logger = logging.getLogger(__name__)


def _validate_path(context: AgentSessionContext, path: Path) -> Path:
    """Validate and resolve path within allowed paths.

    Behavior:
    1. If path is relative, resolve against context.config.filesystem_base_path
    2. Resolve to absolute path (handles .., symlinks)
    3. Check against allowed_paths list
    4. Raise ValueError if outside allowed paths

    Args:
        context: AgentSessionContext with config
        path: Path to validate (absolute or relative)

    Returns:
        Resolved absolute path

    Raises:
        ValueError: If path is outside allowed paths or cannot be resolved
    """
    # Use context.get_config() to support loading from ObjectRef on remote
    config = context.get_config()
    base_path = config.filesystem_base_path
    allowed_paths = config.filesystem_allowed_paths or [base_path]

    # Convert to Path object if string
    if isinstance(path, str):
        path = Path(path)

    # Resolve relative to base path
    if not path.is_absolute():
        path = base_path / path

    # Resolve to absolute path (handles .., symlinks, etc.)
    try:
        resolved = path.resolve()
    except (OSError, RuntimeError) as e:
        raise ValueError(f"Cannot resolve path {path}: {e}") from None

    # Check if within allowed paths
    allowed = False
    for allowed_path in allowed_paths:
        try:
            # Convert to Path and resolve
            allowed_resolved = Path(allowed_path).resolve()
            # Check if resolved path is within allowed path
            resolved.relative_to(allowed_resolved)
            allowed = True
            break
        except ValueError:
            # Not within this allowed path, try next
            continue

    if not allowed:
        raise ValueError(f"Path '{path}' is outside allowed paths: {allowed_paths}")

    return resolved


async def read_file(
    context: AgentSessionContext,
    path: str,
    encoding: str = "utf-8",
) -> dict[str, Any]:
    """Read a file from the filesystem.

    Args:
        config: Configuration object
        path: Path to file to read (absolute or relative)
              Relative paths are resolved against context.config.filesystem_base_path
        encoding: File encoding (default: utf-8)

    Returns:
        Result dictionary:
        - success: bool
        - path: str (original path)
        - content: str (file contents, if success)
        - size: int (content length in bytes, if success)
        - encoding: str (encoding used, if success)
        - error: str (error message, if not success)

    Example:
        >>> # Relative path (resolved against base_path)
        >>> result = read_file(config, "README.md")
        >>> if result["success"]:
        ...     print(result["content"])
        >>>
        >>> # Absolute path
        >>> result = read_file(config, "/home/user/project/README.md")
    """
    try:
        logger.debug(f"[read_file] Reading file: {path}")

        # Validate path
        file_path = _validate_path(context, Path(path))

        # Check if file exists
        if not file_path.exists():
            error = f"File not found: {path}"
            logger.warning(f"[read_file] {error}")
            return {
                "success": False,
                "error": error,
            }

        # Check if it's a file
        if not file_path.is_file():
            error = f"Path is not a file: {path}"
            logger.warning(f"[read_file] {error}")
            return {
                "success": False,
                "error": error,
            }

        # Read file
        content = file_path.read_text(encoding=encoding)

        logger.info(f"[read_file] Successfully read {len(content)} bytes from {path}")

        return {
            "success": True,
            "path": path,
            "content": content,
            "size": len(content),
            "encoding": encoding,
        }

    except ValueError as e:
        # Path validation error
        error = str(e)
        logger.error(f"[read_file] Path validation error: {error}")
        return {
            "success": False,
            "error": error,
        }
    except UnicodeDecodeError as e:
        error = f"Failed to decode file with encoding '{encoding}': {e}"
        logger.error(f"[read_file] {error}")
        return {
            "success": False,
            "error": error,
        }
    except Exception as e:
        error = f"Failed to read file: {e}"
        logger.error(f"[read_file] {error}", exc_info=True)
        return {
            "success": False,
            "error": error,
        }


async def read_dir(
    context: AgentSessionContext,
    path: str = ".",
) -> dict[str, Any]:
    """List contents of a directory.

    Args:
        config: Configuration object
        path: Path to directory to list (absolute or relative)
              Relative paths are resolved against context.config.filesystem_base_path
              Defaults to "." (base path)

    Returns:
        Result dictionary:
        - success: bool
        - path: str (original path)
        - entries: list[dict] (directory entries, if success)
          Each entry has:
          - name: str (entry name)
          - type: str ("file" or "directory")
          - size: int (file size in bytes, only for files)
        - count: int (number of entries, if success)
        - error: str (error message, if not success)

    Example:
        >>> # List base directory
        >>> result = read_dir(config, ".")
        >>> if result["success"]:
        ...     for entry in result["entries"]:
        ...         print(f"{entry['type']}: {entry['name']}")
        >>>
        >>> # List subdirectory
        >>> result = read_dir(config, "src/utils")
    """
    try:
        logger.debug(f"[read_dir] Listing directory: {path}")

        # Validate path
        dir_path = _validate_path(context, Path(path))

        # Check if directory exists
        if not dir_path.exists():
            error = f"Directory not found: {path}"
            logger.warning(f"[read_dir] {error}")
            return {
                "success": False,
                "error": error,
            }

        # Check if it's a directory
        if not dir_path.is_dir():
            error = f"Path is not a directory: {path}"
            logger.warning(f"[read_dir] {error}")
            return {
                "success": False,
                "error": error,
            }

        # List directory contents
        entries = []
        for entry in sorted(dir_path.iterdir(), key=lambda e: (not e.is_dir(), e.name.lower())):
            entry_info: dict[str, str | int] = {
                "name": entry.name,
                "type": "directory" if entry.is_dir() else "file",
            }
            if entry.is_file():
                try:
                    entry_info["size"] = entry.stat().st_size
                except OSError:
                    entry_info["size"] = 0
            entries.append(entry_info)

        logger.info(f"[read_dir] Successfully listed {len(entries)} entries from {path}")

        return {
            "success": True,
            "path": path,
            "entries": entries,
            "count": len(entries),
        }

    except ValueError as e:
        # Path validation error
        error = str(e)
        logger.error(f"[read_dir] Path validation error: {error}")
        return {
            "success": False,
            "error": error,
        }
    except PermissionError as e:
        error = f"Permission denied: {e}"
        logger.error(f"[read_dir] {error}")
        return {
            "success": False,
            "error": error,
        }
    except Exception as e:
        error = f"Failed to list directory: {e}"
        logger.error(f"[read_dir] {error}", exc_info=True)
        return {
            "success": False,
            "error": error,
        }


@requires_write_access
@filesystem_error_handler("write file")
async def write_file(
    context: AgentSessionContext,
    path: str,
    content: str,
    encoding: str = "utf-8",
    create_dirs: bool = True,
) -> dict[str, Any]:
    """Write to a file on the filesystem (creates or overwrites).

    For appending to existing files, use append_file() instead.

    Args:
        config: Configuration object
        path: Path to file to write (absolute or relative)
              Relative paths are resolved against context.config.filesystem_base_path
        content: Content to write
        encoding: File encoding (default: utf-8)
        create_dirs: Create parent directories if they don't exist

    Returns:
        Result dictionary:
        - success: bool
        - path: str (original path)
        - size: int (bytes written, if success)
        - encoding: str (encoding used, if success)
        - error: str (error message, if not success)

    Example:
        >>> # Relative path (resolved against base_path)
        >>> result = write_file(config, "output/data.txt", "Hello, World!\\n")
        >>> if result["success"]:
        ...     print(f"Wrote {result['size']} bytes")
    """
    logger.debug(f"[write_file] Writing to file: {path}")

    file_path = _validate_path(context, Path(path))

    if create_dirs and not file_path.parent.exists():
        logger.debug(f"[write_file] Creating parent directories: {file_path.parent}")
        file_path.parent.mkdir(parents=True, exist_ok=True)

    file_path.write_text(content, encoding=encoding)

    size = len(content.encode(encoding))
    logger.info(f"[write_file] Successfully wrote {size} bytes to {path}")

    return {
        "success": True,
        "path": path,
        "size": size,
        "encoding": encoding,
    }


@requires_write_access
@filesystem_error_handler("rename")
async def rename_fs(
    context: AgentSessionContext,
    src: str,
    dst: str,
) -> dict[str, Any]:
    """Rename or move a file or directory.

    Similar to 'mv' command or Rust's fs::rename().

    Args:
        config: Configuration object
        src: Source path (absolute or relative)
        dst: Destination path (absolute or relative)
              Relative paths are resolved against context.config.filesystem_base_path

    Returns:
        Result dictionary:
        - success: bool
        - src: str (original source path)
        - dst: str (original destination path)
        - error: str (error message, if not success)

    Example:
        >>> # Rename a file
        >>> result = rename_fs(config, "old_name.txt", "new_name.txt")
        >>> # Move a directory
        >>> result = rename_fs(config, "src/old_dir", "dst/new_dir")
    """
    logger.debug(f"[rename_fs] Renaming: {src} -> {dst}")

    # Validate both paths
    src_path = _validate_path(context, Path(src))
    dst_path = _validate_path(context, Path(dst))

    # Check if source exists
    if not src_path.exists():
        error = f"Source not found: {src}"
        logger.warning(f"[rename_fs] {error}")
        return {
            "success": False,
            "error": error,
        }

    # Check if destination already exists
    if dst_path.exists():
        error = f"Destination already exists: {dst}"
        logger.warning(f"[rename_fs] {error}")
        return {
            "success": False,
            "error": error,
        }

    # Create parent directories for destination if needed
    dst_path.parent.mkdir(parents=True, exist_ok=True)

    # Rename/move
    src_path.rename(dst_path)

    logger.info(f"[rename_fs] Successfully renamed: {src} -> {dst}")

    return {
        "success": True,
        "src": src,
        "dst": dst,
    }


@requires_write_access
@filesystem_error_handler("delete file")
async def delete_file(
    context: AgentSessionContext,
    path: str,
) -> dict[str, Any]:
    """Delete a file from the filesystem.

    Ignores if the file doesn't exist.

    Args:
        config: Configuration object
        path: Path to the file to delete (absolute or relative)
              Relative paths are resolved against context.config.filesystem_base_path

    Returns:
        Result dictionary:
        - success: bool
        - path: str (original path)
        - deleted: bool (True if file was deleted, False if it didn't exist)
        - error: str (error message, if not success)

    Example:
        >>> result = delete_file(config, "output/temp.txt")
        >>> if result["success"]:
        ...     print(f"Deleted: {result['path']}")
    """
    logger.debug(f"[delete_file] Deleting file: {path}")

    # Validate path
    file_path = _validate_path(context, Path(path))

    # Check if exists
    if not file_path.exists():
        logger.debug(f"[delete_file] File doesn't exist: {path}")
        return {
            "success": True,
            "path": path,
            "deleted": False,
        }

    # Check if it's a file
    if not file_path.is_file():
        error = f"Path is not a file: {path}"
        logger.warning(f"[delete_file] {error}")
        return {
            "success": False,
            "error": error,
        }

    # Delete file
    file_path.unlink()

    logger.info(f"[delete_file] Successfully deleted file: {path}")

    return {
        "success": True,
        "path": path,
        "deleted": True,
    }


@requires_write_access
@filesystem_error_handler("delete directory")
async def delete_dirs(
    context: AgentSessionContext,
    path: str,
) -> dict[str, Any]:
    """Delete a directory and all its contents recursively.

    Similar to Rust's fs::remove_dir_all() or 'rm -rf'.
    Ignores if the directory doesn't exist.

    Args:
        config: Configuration object
        path: Path to the directory to delete (absolute or relative)
              Relative paths are resolved against context.config.filesystem_base_path

    Returns:
        Result dictionary:
        - success: bool
        - path: str (original path)
        - deleted: bool (True if directory was deleted, False if it didn't exist)
        - error: str (error message, if not success)

    Example:
        >>> # Delete a directory tree
        >>> result = delete_dirs(config, "output/temp")
        >>> if result["success"]:
        ...     print(f"Deleted: {result['path']}")
    """
    logger.debug(f"[delete_dirs] Deleting directory: {path}")

    # Validate path
    dir_path = _validate_path(context, Path(path))

    # Check if exists
    if not dir_path.exists():
        logger.debug(f"[delete_dirs] Directory doesn't exist: {path}")
        return {
            "success": True,
            "path": path,
            "deleted": False,
        }

    # Check if it's a directory
    if not dir_path.is_dir():
        error = f"Path is not a directory: {path}"
        logger.warning(f"[delete_dirs] {error}")
        return {
            "success": False,
            "error": error,
        }

    # Delete directory recursively
    import shutil

    shutil.rmtree(dir_path)

    logger.info(f"[delete_dirs] Successfully deleted directory: {path}")

    return {
        "success": True,
        "path": path,
        "deleted": True,
    }


@requires_write_access
@filesystem_error_handler("create directory")
async def create_dirs(
    context: AgentSessionContext,
    path: str,
) -> dict[str, Any]:
    """Create all directories in the path, ignoring if they already exist.

    Similar to Rust's fs::create_dir_all() or Python's Path.mkdir(parents=True, exist_ok=True).

    Args:
        config: Configuration object
        path: Path to the directory to create (absolute or relative)
              Relative paths are resolved against context.config.filesystem_base_path

    Returns:
        Result dictionary:
        - success: bool
        - path: str (original path)
        - created: bool (True if directories were created, False if already existed)
        - error: str (error message, if not success)

    Example:
        >>> # Create nested directories
        >>> result = create_dirs(config, "output/data/cache")
        >>> if result["success"]:
        ...     print(f"Directory ready: {result['path']}")
    """
    logger.debug(f"[create_dirs] Creating directories: {path}")

    # Validate path
    dir_path = _validate_path(context, Path(path))

    # Check if already exists
    already_existed = dir_path.exists()

    if already_existed and not dir_path.is_dir():
        error = f"Path exists but is not a directory: {path}"
        logger.warning(f"[create_dirs] {error}")
        return {
            "success": False,
            "error": error,
        }

    # Create directories (parents=True, exist_ok=True)
    dir_path.mkdir(parents=True, exist_ok=True)

    created = not already_existed
    if created:
        logger.info(f"[create_dirs] Successfully created directories: {path}")
    else:
        logger.debug(f"[create_dirs] Directory already exists: {path}")

    return {
        "success": True,
        "path": path,
        "created": created,
    }


@requires_write_access
@filesystem_error_handler("append to file")
async def append_file(
    context: AgentSessionContext,
    path: str,
    content: str,
    encoding: str = "utf-8",
) -> dict[str, Any]:
    """Append content to an existing file.

    Use this for writing large files in chunks to avoid token limits.
    The file must already exist (use write_file to create it first).

    Args:
        config: Configuration object
        path: Path to file to append to (absolute or relative)
              Relative paths are resolved against context.config.filesystem_base_path
        content: Content to append
        encoding: File encoding (default: utf-8)

    Returns:
        Result dictionary:
        - success: bool
        - path: str (original path)
        - size: int (bytes appended, if success)
        - total_size: int (total file size after append, if success)
        - encoding: str (encoding used, if success)
        - error: str (error message, if not success)

    Example:
        >>> # First create the file
        >>> write_file(config, "output/large.md", "# Header\\n")
        >>> # Then append chunks
        >>> append_file(config, "output/large.md", "First section...\\n")
        >>> append_file(config, "output/large.md", "Second section...\\n")
    """
    logger.debug(f"[append_file] Appending to file: {path}")

    # Validate path
    file_path = _validate_path(context, Path(path))

    # Check if file exists
    if not file_path.exists():
        error = f"File not found: {path}. Use write_file to create it first."
        logger.warning(f"[append_file] {error}")
        return {
            "success": False,
            "error": error,
        }

    # Check if it's a file
    if not file_path.is_file():
        error = f"Path is not a file: {path}"
        logger.warning(f"[append_file] {error}")
        return {
            "success": False,
            "error": error,
        }

    # Append to file
    with open(file_path, "a", encoding=encoding) as f:
        f.write(content)

    size = len(content.encode(encoding))
    total_size = file_path.stat().st_size

    logger.info(f"[append_file] Appended {size} bytes to {path} (total: {total_size})")

    return {
        "success": True,
        "path": path,
        "size": size,
        "total_size": total_size,
        "encoding": encoding,
    }
