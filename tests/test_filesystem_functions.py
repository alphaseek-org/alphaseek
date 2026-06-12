"""Tests for filesystem functions."""

import tempfile
from pathlib import Path

import pytest

from alphaseek.config import Config
from alphaseek.functions.filesystem import (
    _validate_path,
    create_dirs,
    delete_dirs,
    delete_file,
    read_dir,
    read_file,
    rename_fs,
    write_file,
)
from alphaseek.models import AgentSessionContext


@pytest.fixture
def test_dir():
    """Create a temporary directory for testing."""
    with tempfile.TemporaryDirectory() as tmp:
        yield Path(tmp)


@pytest.fixture
def context(test_dir):
    """Create a test context with configuration."""
    config = Config()
    config.filesystem_base_path = test_dir
    config.filesystem_allowed_paths = [test_dir]
    config.filesystem_read_only = False
    return AgentSessionContext(config=config)


async def test_read_file_success(context, test_dir):
    """Test reading a file successfully."""
    # Create test file
    test_file = test_dir / "test.txt"
    test_file.write_text("test content")

    result = await read_file(context, "test.txt")

    assert result["success"] is True
    assert result["content"] == "test content"
    assert result["path"] == "test.txt"
    assert result["size"] == len("test content")
    assert result["encoding"] == "utf-8"


async def test_read_file_file_not_found(context):
    """Test reading nonexistent file."""
    result = await read_file(context, "nonexistent.txt")

    assert result["success"] is False
    assert "not found" in result["error"].lower()


async def test_read_file_not_a_file(context, test_dir):
    """Test reading a directory instead of file."""
    # Create directory
    subdir = test_dir / "subdir"
    subdir.mkdir()

    result = await read_file(context, "subdir")

    assert result["success"] is False
    assert "not a file" in result["error"].lower()


async def test_read_file_with_encoding(context, test_dir):
    """Test reading file with specific encoding."""
    # Create file with specific encoding
    test_file = test_dir / "encoded.txt"
    test_file.write_text("Hëllö Wörld", encoding="latin-1")

    result = await read_file(context, "encoded.txt", encoding="latin-1")

    assert result["success"] is True
    assert result["content"] == "Hëllö Wörld"
    assert result["encoding"] == "latin-1"


async def test_read_file_encoding_error(context, test_dir):
    """Test reading file with wrong encoding."""
    # Create file with specific encoding
    test_file = test_dir / "encoded.txt"
    test_file.write_bytes(b"\xff\xfe")  # Invalid UTF-8

    result = await read_file(context, "encoded.txt", encoding="utf-8")

    assert result["success"] is False
    assert "decode" in result["error"].lower()


async def test_write_file_success(context, test_dir):
    """Test writing a file successfully."""
    result = await write_file(context, "new.txt", "new content")

    assert result["success"] is True
    assert result["path"] == "new.txt"
    assert result["size"] > 0
    assert result["encoding"] == "utf-8"

    # Verify file was created
    test_file = test_dir / "new.txt"
    assert test_file.exists()
    assert test_file.read_text() == "new content"


async def test_write_file_create_dirs(context, test_dir):
    """Test writing file with directory creation."""
    result = await write_file(context, "subdir/nested/file.txt", "content", create_dirs=True)

    assert result["success"] is True

    # Verify file and directories were created
    test_file = test_dir / "subdir" / "nested" / "file.txt"
    assert test_file.exists()
    assert test_file.read_text() == "content"


async def test_write_file_overwrite(context, test_dir):
    """Test overwriting existing file."""
    # Create existing file
    test_file = test_dir / "existing.txt"
    test_file.write_text("old content")

    result = await write_file(context, "existing.txt", "new content")

    assert result["success"] is True
    assert test_file.read_text() == "new content"


async def test_write_file_read_only(context):
    """Test writing fails when filesystem is read-only."""
    context.config.filesystem_read_only = True

    result = await write_file(context, "test.txt", "content")

    assert result["success"] is False
    assert "read-only" in result["error"].lower()


async def test_write_file_with_encoding(context, test_dir):
    """Test writing file with specific encoding."""
    result = await write_file(context, "encoded.txt", "Hëllö Wörld", encoding="latin-1")

    assert result["success"] is True

    # Verify encoding
    test_file = test_dir / "encoded.txt"
    content = test_file.read_text(encoding="latin-1")
    assert content == "Hëllö Wörld"


async def test_validate_path_within_allowed(context, test_dir):
    """Test path validation accepts paths within allowed paths."""
    path = Path("subdir/file.txt")
    resolved = _validate_path(context, path)

    # Should resolve to absolute path within test_dir
    # Resolve test_dir to handle symlinks (e.g., /var -> /private/var on macOS)
    test_dir_resolved = test_dir.resolve()
    assert resolved.is_absolute()
    assert test_dir_resolved in resolved.parents or resolved.parent == test_dir_resolved


async def test_validate_path_absolute_within_allowed(context, test_dir):
    """Test path validation accepts absolute paths within allowed paths."""
    path = test_dir / "file.txt"
    resolved = _validate_path(context, path)

    assert resolved == path.resolve()


async def test_validate_path_outside_allowed(context, test_dir):
    """Test path validation rejects paths outside allowed paths."""
    # Try to access parent directory
    path = Path("../outside.txt")

    with pytest.raises(ValueError, match="outside allowed paths"):
        _validate_path(context, path)


async def test_validate_path_absolute_outside_allowed(context):
    """Test path validation rejects absolute paths outside allowed paths."""
    path = Path("/etc/passwd")

    with pytest.raises(ValueError, match="outside allowed paths"):
        _validate_path(context, path)


async def test_validate_path_with_dot_dot(context, test_dir):
    """Test path validation handles .. correctly."""
    # Create subdirectory
    subdir = test_dir / "subdir"
    subdir.mkdir()

    # Path with .. that resolves within allowed paths
    path = Path("subdir/../file.txt")
    resolved = _validate_path(context, path)

    # Should resolve to test_dir/file.txt
    assert resolved == (test_dir / "file.txt").resolve()


async def test_validate_path_symlink(context, test_dir):
    """Test path validation resolves symlinks."""
    import sys

    if sys.platform == "win32":
        pytest.skip("Symlink test skipped on Windows")

    # Create target file
    target = test_dir / "target.txt"
    target.write_text("content")

    # Create symlink
    link = test_dir / "link.txt"
    link.symlink_to(target)

    # Validate symlink path
    resolved = _validate_path(context, Path("link.txt"))

    # Should resolve to target
    assert resolved == target.resolve()


async def test_read_file_relative_path(context, test_dir):
    """Test reading file with relative path."""
    # Create nested file
    subdir = test_dir / "subdir"
    subdir.mkdir()
    test_file = subdir / "test.txt"
    test_file.write_text("nested content")

    result = await read_file(context, "subdir/test.txt")

    assert result["success"] is True
    assert result["content"] == "nested content"


async def test_write_file_relative_path(context, test_dir):
    """Test writing file with relative path."""
    result = await write_file(context, "subdir/test.txt", "content", create_dirs=True)

    assert result["success"] is True

    # Verify file
    test_file = test_dir / "subdir" / "test.txt"
    assert test_file.exists()
    assert test_file.read_text() == "content"


# =============================================================================
# read_dir tests
# =============================================================================


async def test_read_dir_success(context, test_dir):
    """Test listing a directory successfully."""
    # Create test files and subdirectory
    (test_dir / "file1.txt").write_text("content1")
    (test_dir / "file2.txt").write_text("content2")
    subdir = test_dir / "subdir"
    subdir.mkdir()

    result = await read_dir(context, ".")

    assert result["success"] is True
    assert result["path"] == "."
    assert result["count"] == 3

    # Check entries are present
    names = [e["name"] for e in result["entries"]]
    assert "file1.txt" in names
    assert "file2.txt" in names
    assert "subdir" in names

    # Check types
    for entry in result["entries"]:
        if entry["name"] == "subdir":
            assert entry["type"] == "directory"
        else:
            assert entry["type"] == "file"
            assert "size" in entry


async def test_read_dir_not_found(context):
    """Test listing nonexistent directory."""
    result = await read_dir(context, "nonexistent")

    assert result["success"] is False
    assert "not found" in result["error"].lower()


async def test_read_dir_not_a_directory(context, test_dir):
    """Test listing a file instead of directory."""
    # Create a file
    test_file = test_dir / "file.txt"
    test_file.write_text("content")

    result = await read_dir(context, "file.txt")

    assert result["success"] is False
    assert "not a directory" in result["error"].lower()


async def test_read_dir_empty(context, test_dir):
    """Test listing empty directory."""
    # Create empty subdirectory
    subdir = test_dir / "empty"
    subdir.mkdir()

    result = await read_dir(context, "empty")

    assert result["success"] is True
    assert result["count"] == 0
    assert result["entries"] == []


async def test_read_dir_default_path(context, test_dir):
    """Test listing with default path (base directory)."""
    # Create test file
    (test_dir / "test.txt").write_text("content")

    result = await read_dir(context)

    assert result["success"] is True
    assert result["path"] == "."
    assert result["count"] >= 1


async def test_read_dir_nested(context, test_dir):
    """Test listing nested directory."""
    # Create nested structure
    nested = test_dir / "a" / "b"
    nested.mkdir(parents=True)
    (nested / "file.txt").write_text("nested content")

    result = await read_dir(context, "a/b")

    assert result["success"] is True
    assert result["count"] == 1
    assert result["entries"][0]["name"] == "file.txt"
    assert result["entries"][0]["type"] == "file"


async def test_read_dir_outside_allowed_paths(context):
    """Test listing directory outside allowed paths."""
    result = await read_dir(context, "/etc")

    assert result["success"] is False
    assert "outside allowed paths" in result["error"].lower()


async def test_read_dir_sorted_dirs_first(context, test_dir):
    """Test that directories are listed before files."""
    # Create files and directories
    (test_dir / "z_file.txt").write_text("content")
    (test_dir / "a_file.txt").write_text("content")
    (test_dir / "m_dir").mkdir()
    (test_dir / "b_dir").mkdir()

    result = await read_dir(context, ".")

    assert result["success"] is True
    entries = result["entries"]

    # Find where files start
    first_file_idx = next((i for i, e in enumerate(entries) if e["type"] == "file"), len(entries))

    # All directories should come before files
    for i, entry in enumerate(entries):
        if entry["type"] == "directory":
            assert i < first_file_idx


# =============================================================================
# create_dirs tests
# =============================================================================


async def test_create_dirs_success(context, test_dir):
    """Test creating directories successfully."""
    result = await create_dirs(context, "new/nested/dir")

    assert result["success"] is True
    assert result["path"] == "new/nested/dir"
    assert result["created"] is True

    # Verify directories were created
    created_dir = test_dir / "new" / "nested" / "dir"
    assert created_dir.exists()
    assert created_dir.is_dir()


async def test_create_dirs_already_exists(context, test_dir):
    """Test creating directories that already exist."""
    # Create directory first
    existing_dir = test_dir / "existing"
    existing_dir.mkdir()

    result = await create_dirs(context, "existing")

    assert result["success"] is True
    assert result["path"] == "existing"
    assert result["created"] is False  # Already existed


async def test_create_dirs_nested_already_exists(context, test_dir):
    """Test creating nested directories where parent already exists."""
    # Create parent directory first
    parent_dir = test_dir / "parent"
    parent_dir.mkdir()

    result = await create_dirs(context, "parent/child/grandchild")

    assert result["success"] is True
    assert result["created"] is True

    # Verify full path was created
    full_path = test_dir / "parent" / "child" / "grandchild"
    assert full_path.exists()
    assert full_path.is_dir()


async def test_create_dirs_path_is_file(context, test_dir):
    """Test creating directory where a file with same name exists."""
    # Create a file first
    existing_file = test_dir / "existing_file"
    existing_file.write_text("content")

    result = await create_dirs(context, "existing_file")

    assert result["success"] is False
    assert "not a directory" in result["error"].lower()


async def test_create_dirs_read_only(context):
    """Test creating directories fails when filesystem is read-only."""
    context.config.filesystem_read_only = True

    result = await create_dirs(context, "new/dir")

    assert result["success"] is False
    assert "read-only" in result["error"].lower()


async def test_create_dirs_outside_allowed_paths(context):
    """Test creating directories outside allowed paths."""
    result = await create_dirs(context, "/etc/forbidden/dir")

    assert result["success"] is False
    assert "outside allowed paths" in result["error"].lower()


async def test_create_dirs_single_level(context, test_dir):
    """Test creating single-level directory."""
    result = await create_dirs(context, "single")

    assert result["success"] is True
    assert result["created"] is True

    single_dir = test_dir / "single"
    assert single_dir.exists()
    assert single_dir.is_dir()


# =============================================================================
# delete_dirs tests
# =============================================================================


async def test_delete_dirs_success(context, test_dir):
    """Test deleting a directory successfully."""
    # Create directory with contents
    target_dir = test_dir / "to_delete"
    target_dir.mkdir()
    (target_dir / "file1.txt").write_text("content1")
    (target_dir / "subdir").mkdir()
    (target_dir / "subdir" / "file2.txt").write_text("content2")

    result = await delete_dirs(context, "to_delete")

    assert result["success"] is True
    assert result["path"] == "to_delete"
    assert result["deleted"] is True
    assert not target_dir.exists()


async def test_delete_dirs_not_exists(context, test_dir):
    """Test deleting a directory that doesn't exist."""
    result = await delete_dirs(context, "nonexistent")

    assert result["success"] is True
    assert result["path"] == "nonexistent"
    assert result["deleted"] is False


async def test_delete_dirs_empty(context, test_dir):
    """Test deleting an empty directory."""
    empty_dir = test_dir / "empty"
    empty_dir.mkdir()

    result = await delete_dirs(context, "empty")

    assert result["success"] is True
    assert result["deleted"] is True
    assert not empty_dir.exists()


async def test_delete_dirs_path_is_file(context, test_dir):
    """Test deleting fails when path is a file."""
    test_file = test_dir / "file.txt"
    test_file.write_text("content")

    result = await delete_dirs(context, "file.txt")

    assert result["success"] is False
    assert "not a directory" in result["error"].lower()
    assert test_file.exists()  # File should still exist


async def test_delete_dirs_read_only(context, test_dir):
    """Test deleting fails when filesystem is read-only."""
    target_dir = test_dir / "protected"
    target_dir.mkdir()

    context.config.filesystem_read_only = True

    result = await delete_dirs(context, "protected")

    assert result["success"] is False
    assert "read-only" in result["error"].lower()
    assert target_dir.exists()  # Directory should still exist


async def test_delete_dirs_outside_allowed_paths(context):
    """Test deleting directory outside allowed paths."""
    result = await delete_dirs(context, "/etc/forbidden")

    assert result["success"] is False
    assert "outside allowed paths" in result["error"].lower()


async def test_delete_dirs_nested(context, test_dir):
    """Test deleting deeply nested directory structure."""
    # Create deeply nested structure
    nested = test_dir / "a" / "b" / "c" / "d"
    nested.mkdir(parents=True)
    (nested / "file.txt").write_text("deep content")

    result = await delete_dirs(context, "a")

    assert result["success"] is True
    assert result["deleted"] is True
    assert not (test_dir / "a").exists()


# =============================================================================
# delete_file tests
# =============================================================================


async def test_delete_file_success(context, test_dir):
    """Test deleting a file successfully."""
    test_file = test_dir / "to_delete.txt"
    test_file.write_text("content")

    result = await delete_file(context, "to_delete.txt")

    assert result["success"] is True
    assert result["path"] == "to_delete.txt"
    assert result["deleted"] is True
    assert not test_file.exists()


async def test_delete_file_not_exists(context, test_dir):
    """Test deleting a file that doesn't exist."""
    result = await delete_file(context, "nonexistent.txt")

    assert result["success"] is True
    assert result["path"] == "nonexistent.txt"
    assert result["deleted"] is False


async def test_delete_file_path_is_directory(context, test_dir):
    """Test deleting fails when path is a directory."""
    test_dir_path = test_dir / "a_directory"
    test_dir_path.mkdir()

    result = await delete_file(context, "a_directory")

    assert result["success"] is False
    assert "not a file" in result["error"].lower()
    assert test_dir_path.exists()  # Directory should still exist


async def test_delete_file_read_only(context, test_dir):
    """Test deleting fails when filesystem is read-only."""
    test_file = test_dir / "protected.txt"
    test_file.write_text("content")

    context.config.filesystem_read_only = True

    result = await delete_file(context, "protected.txt")

    assert result["success"] is False
    assert "read-only" in result["error"].lower()
    assert test_file.exists()  # File should still exist


async def test_delete_file_outside_allowed_paths(context):
    """Test deleting file outside allowed paths."""
    result = await delete_file(context, "/etc/passwd")

    assert result["success"] is False
    assert "outside allowed paths" in result["error"].lower()


async def test_delete_file_nested_path(context, test_dir):
    """Test deleting file in nested directory."""
    nested_dir = test_dir / "a" / "b"
    nested_dir.mkdir(parents=True)
    test_file = nested_dir / "file.txt"
    test_file.write_text("nested content")

    result = await delete_file(context, "a/b/file.txt")

    assert result["success"] is True
    assert result["deleted"] is True
    assert not test_file.exists()
    assert nested_dir.exists()  # Parent directories should remain


# =============================================================================
# rename_fs tests
# =============================================================================


async def test_rename_fs_file_success(context, test_dir):
    """Test renaming a file successfully."""
    src_file = test_dir / "old_name.txt"
    src_file.write_text("content")

    result = await rename_fs(context, "old_name.txt", "new_name.txt")

    assert result["success"] is True
    assert result["src"] == "old_name.txt"
    assert result["dst"] == "new_name.txt"
    assert not src_file.exists()
    assert (test_dir / "new_name.txt").exists()
    assert (test_dir / "new_name.txt").read_text() == "content"


async def test_rename_fs_dir_success(context, test_dir):
    """Test renaming a directory successfully."""
    src_dir = test_dir / "old_dir"
    src_dir.mkdir()
    (src_dir / "file.txt").write_text("content")

    result = await rename_fs(context, "old_dir", "new_dir")

    assert result["success"] is True
    assert not src_dir.exists()
    assert (test_dir / "new_dir").exists()
    assert (test_dir / "new_dir").is_dir()
    assert (test_dir / "new_dir" / "file.txt").read_text() == "content"


async def test_rename_fs_move_to_subdir(context, test_dir):
    """Test moving a file to a subdirectory."""
    src_file = test_dir / "file.txt"
    src_file.write_text("content")

    result = await rename_fs(context, "file.txt", "subdir/file.txt")

    assert result["success"] is True
    assert not src_file.exists()
    assert (test_dir / "subdir" / "file.txt").exists()
    assert (test_dir / "subdir" / "file.txt").read_text() == "content"


async def test_rename_fs_src_not_found(context, test_dir):
    """Test renaming fails when source doesn't exist."""
    result = await rename_fs(context, "nonexistent.txt", "new_name.txt")

    assert result["success"] is False
    assert "not found" in result["error"].lower()


async def test_rename_fs_dst_already_exists(context, test_dir):
    """Test renaming fails when destination already exists."""
    src_file = test_dir / "src.txt"
    src_file.write_text("src content")
    dst_file = test_dir / "dst.txt"
    dst_file.write_text("dst content")

    result = await rename_fs(context, "src.txt", "dst.txt")

    assert result["success"] is False
    assert "already exists" in result["error"].lower()
    # Both files should still exist unchanged
    assert src_file.exists()
    assert dst_file.exists()


async def test_rename_fs_read_only(context, test_dir):
    """Test renaming fails when filesystem is read-only."""
    src_file = test_dir / "file.txt"
    src_file.write_text("content")

    context.config.filesystem_read_only = True

    result = await rename_fs(context, "file.txt", "new_name.txt")

    assert result["success"] is False
    assert "read-only" in result["error"].lower()
    assert src_file.exists()  # File should still exist


async def test_rename_fs_outside_allowed_paths_src(context, test_dir):
    """Test renaming fails when source is outside allowed paths."""
    result = await rename_fs(context, "/etc/passwd", "local.txt")

    assert result["success"] is False
    assert "outside allowed paths" in result["error"].lower()


async def test_rename_fs_outside_allowed_paths_dst(context, test_dir):
    """Test renaming fails when destination is outside allowed paths."""
    src_file = test_dir / "file.txt"
    src_file.write_text("content")

    result = await rename_fs(context, "file.txt", "/etc/stolen.txt")

    assert result["success"] is False
    assert "outside allowed paths" in result["error"].lower()
    assert src_file.exists()  # File should still exist


async def test_rename_fs_nested_dir(context, test_dir):
    """Test renaming a nested directory with contents."""
    src_dir = test_dir / "a" / "b" / "c"
    src_dir.mkdir(parents=True)
    (src_dir / "file.txt").write_text("deep content")

    result = await rename_fs(context, "a/b/c", "a/b/renamed")

    assert result["success"] is True
    assert not src_dir.exists()
    assert (test_dir / "a" / "b" / "renamed").exists()
    assert (test_dir / "a" / "b" / "renamed" / "file.txt").read_text() == "deep content"
