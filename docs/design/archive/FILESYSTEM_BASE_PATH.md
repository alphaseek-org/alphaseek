# Filesystem Functions Base Path Configuration

## Overview

The `read_fs` and `write_fs` functions support both absolute and relative paths. When relative paths are provided, they are automatically resolved against a configurable base directory specified in `config.toml`.

## Configuration

### In config.toml

```toml
[functions.filesystem]
# Base directory for filesystem operations (default: current working directory)
# All relative paths in read_fs/write_fs will be resolved relative to this path
base_path = "/path/to/your/workspace"

# Optional: Restrict access to specific directories
# allowed_paths = ["/path/to/workspace", "/path/to/docs"]

# Optional: Enable read-only mode (disables write_fs)
# read_only = false
```

### Default Behavior

If no `base_path` is configured, it defaults to the current working directory (`Path.cwd()`).

## Usage Examples

### Example 1: Relative Path (Recommended)

**Config:**
```toml
[functions.filesystem]
base_path = "/home/user/projects/myapp"
```

**Function Call:**
```python
# Read file at /home/user/projects/myapp/src/main.py
result = read_fs(config, "src/main.py")

# Write file to /home/user/projects/myapp/output/data.txt
result = write_fs(config, "output/data.txt", "Hello, World!")
```

### Example 2: Absolute Path

Absolute paths bypass the base_path and are used as-is (but still validated against `allowed_paths`):

```python
# Read file at /etc/hosts (if allowed)
result = read_fs(config, "/etc/hosts")

# Write to /tmp/test.txt (if allowed)
result = write_fs(config, "/tmp/test.txt", "Test data")
```

### Example 3: Nested Relative Paths

```python
# All resolved against base_path
result = write_fs(config, "data/2024/january/report.txt", "...", create_dirs=True)
```

## Security Features

### Path Validation

The `_validate_path` function ensures security through multiple checks:

1. **Relative Path Resolution**: Non-absolute paths are resolved against `base_path`
2. **Symlink Resolution**: Symlinks are resolved to their actual targets
3. **Path Traversal Prevention**: Attempts to escape via `..` are blocked
4. **Allowed Paths Check**: All paths must be within configured `allowed_paths`

### Configuration Options

```toml
[functions.filesystem]
base_path = "/home/user/workspace"

# Restrict to specific directories (optional)
allowed_paths = [
    "/home/user/workspace",
    "/home/user/docs"
]

# Prevent any write operations (optional)
read_only = false
```

### Default Allowed Paths

If `allowed_paths` is not specified or empty, it defaults to `[base_path]`, meaning only files within the base directory are accessible.

## Implementation Details

### Path Resolution Algorithm

```python
def _validate_path(config: Config, path: Path) -> Path:
    base_path = config.filesystem_base_path
    allowed_paths = config.filesystem_allowed_paths or [base_path]
    
    # 1. Resolve relative paths against base_path
    if not path.is_absolute():
        path = base_path / path
    
    # 2. Resolve to absolute path (handles .., symlinks)
    resolved = path.resolve()
    
    # 3. Check if within allowed paths
    for allowed_path in allowed_paths:
        try:
            resolved.relative_to(allowed_path.resolve())
            return resolved  # Path is allowed
        except ValueError:
            continue
    
    # 4. Reject if outside all allowed paths
    raise ValueError(f"Path '{path}' is outside allowed paths")
```

## Testing

Comprehensive tests in `tests/test_filesystem_functions.py` verify:

- ✅ Relative path resolution
- ✅ Absolute path handling
- ✅ Path traversal prevention (`..` attacks)
- ✅ Symlink resolution
- ✅ Allowed paths enforcement
- ✅ Read-only mode
- ✅ Directory creation
- ✅ Encoding support

Run tests:
```bash
uv run pytest tests/test_filesystem_functions.py -v
```

## Use Cases

### 1. Project Workspace

Configure the base path to your project root:

```toml
[functions.filesystem]
base_path = "~/projects/myapp"
```

Now AI agents can read/write files relative to the project:
- `"src/main.py"` → `~/projects/myapp/src/main.py`
- `"data/input.json"` → `~/projects/myapp/data/input.json`

### 2. Multi-Directory Access

Allow access to multiple directories:

```toml
[functions.filesystem]
base_path = "~/projects/current"
allowed_paths = [
    "~/projects/current",
    "~/shared-docs",
    "~/data"
]
```

### 3. Read-Only Mode

Prevent AI from modifying files:

```toml
[functions.filesystem]
base_path = "~/projects/readonly-project"
read_only = true
```

## Environment Variables

Override via environment variables:

```bash
# Set base path
export ALPHASEEK_FILESYSTEM_BASE_PATH="/path/to/workspace"

# Enable read-only mode
export ALPHASEEK_FILESYSTEM_READ_ONLY=true
```

## Best Practices

1. **Always set base_path**: Don't rely on current working directory
2. **Use relative paths**: More portable and safer than absolute paths
3. **Restrict allowed_paths**: Only grant access to necessary directories
4. **Use read-only mode**: When AI only needs to read files
5. **Test path configuration**: Verify paths resolve correctly before deployment

## Changelog

- **2026-02-02**: Documented existing filesystem base path functionality
- Initial implementation included path validation and security checks
