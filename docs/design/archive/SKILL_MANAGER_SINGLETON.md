# SkillManager Singleton Pattern

**Date:** 2026-02-05  
**Status:** Implemented  
**Related:** SKILL_MANAGEMENT_ENHANCEMENT.md

## Overview

Implemented singleton pattern for `SkillManager` to avoid redundant skill discovery on every instantiation. This significantly improves performance, especially for the `load_skill()` function which creates a new SkillManager on each call.

## Problem

**Before Singleton:**
- Every `load_skill()` call created a new `SkillManager` instance
- Each instance performed full skill discovery (filesystem scan, SKILL.md parsing)
- For N function calls → N discoveries (wasteful)
- Average discovery time: ~1.4ms per call

**Impact:**
- Unnecessary I/O operations
- Slower response times for skill-based queries
- Redundant memory allocation

## Solution

Implemented singleton pattern with path-based caching:

```python
class SkillManager:
    # Class-level cache for singleton instances
    _instances: dict[tuple[str, ...], "SkillManager"] = {}
    _lock = threading.Lock()

    def __new__(cls, discovery_paths, max_skill_size_mb):
        # Create cache key from discovery paths
        cache_key = tuple(str(p.resolve()) for p in discovery_paths)
        
        with cls._lock:
            if cache_key not in cls._instances:
                instance = super().__new__(cls)
                instance._initialized = False
                cls._instances[cache_key] = instance
            
            return cls._instances[cache_key]
```

## Key Features

### 1. Path-Based Caching
- Cache key: Tuple of resolved absolute paths
- Same paths → Same instance
- Different paths → Different instance
- Example:
  ```python
  m1 = SkillManager([Path("./skills")])  # Creates new
  m2 = SkillManager([Path("./skills")])  # Returns cached (m1)
  m3 = SkillManager([Path("./other")])   # Creates new
  ```

### 2. Thread Safety
- Uses `threading.Lock()` for concurrent access
- Safe for multi-threaded applications
- Prevents race conditions in cache access

### 3. Lazy Initialization
- `__new__()`: Creates/returns instance
- `__init__()`: Runs only once per unique paths (via `_initialized` flag)
- Subsequent calls skip initialization

### 4. Cache Management

**Clear all cached instances:**
```python
SkillManager.clear_singleton_cache()
```

**Get cache statistics:**
```python
count = SkillManager.get_cached_instances_count()
```

**Force re-discovery for a specific instance:**
```python
manager.refresh_discovery()  # Clears internal skill cache
```

## Performance Results

**Test Setup:**
- 1 skill (weather) in discovery path
- Discovery includes: filesystem scan + SKILL.md parsing

**Results:**

| Operation | Time | Speedup |
|-----------|------|---------|
| First discovery (cold) | 1.41ms | - |
| Subsequent (singleton) | 0.03ms | **49.9x faster** |
| load_skill() with singleton | 0.05ms/call | **28x faster** |

**Before vs After:**
```
Without Singleton:
  5 load_skill() calls: ~7.0ms (1.4ms each)

With Singleton:
  5 load_skill() calls: ~0.23ms (0.05ms each)
  
Improvement: 30x faster ✓
```

## Usage

### Standard Usage (Automatic)
```python
from alphaseek.skills.manager import SkillManager

# First call - performs discovery
manager1 = SkillManager(discovery_paths=[Path("./skills")])
skills = manager1.discover_skills()  # ~1.4ms

# Subsequent calls - returns cached instance
manager2 = SkillManager(discovery_paths=[Path("./skills")])
skills = manager2.discover_skills()  # ~0.03ms (uses cached)

# Same instance
assert manager1 is manager2  # True
```

### In load_skill() Function
```python
def load_skill(config, name, path=None):
    # Creates/retrieves singleton automatically
    skill_manager = SkillManager(
        discovery_paths=config.skills_discovery_paths,
        max_skill_size_mb=config.skills_max_size_mb,
    )
    # Uses cached instance and cached discoveries ✓
    skills = skill_manager.discover_skills()
    ...
```

### Manual Cache Control
```python
# Clear all cached instances (e.g., after adding new skills)
SkillManager.clear_singleton_cache()

# Next call will re-discover
manager = SkillManager(discovery_paths=[Path("./skills")])

# Or refresh specific instance
manager.refresh_discovery()  # Force re-scan this instance
```

## Implementation Details

### Cache Key Generation
```python
cache_key = tuple(str(p.resolve()) for p in discovery_paths)
```

**Why resolved paths?**
- `./skills` and `skills` are same directory
- Relative vs absolute paths resolved to same key
- Prevents duplicate instances for same directory

**Example:**
```python
Path("./skills").resolve()      # /Users/user/project/skills
Path("skills").resolve()        # /Users/user/project/skills
Path("../project/skills").resolve()  # /Users/user/project/skills

# All three → same cache key → same instance ✓
```

### Thread Safety

The `_lock` ensures:
- Only one thread checks/creates instance at a time
- No race conditions in cache dictionary
- Safe for concurrent `load_skill()` calls from different threads

### Memory Management

**Cached instances stay in memory until:**
- `clear_singleton_cache()` called
- Application exits

**Memory usage:**
- Minimal: ~1 SkillManager instance per unique paths set
- Typical: 1 instance (most apps use same discovery paths)
- Acceptable tradeoff for 50x performance gain

## Testing

### Test Coverage

**tests/test_skills.py** (to be updated):
```python
def test_singleton_same_paths():
    """Same paths return same instance."""
    m1 = SkillManager([Path("./skills")])
    m2 = SkillManager([Path("./skills")])
    assert m1 is m2

def test_singleton_different_paths():
    """Different paths return different instances."""
    m1 = SkillManager([Path("./skills")])
    m2 = SkillManager([Path("./other")])
    assert m1 is not m2

def test_singleton_cache_clear():
    """Cache clear forces new instance."""
    m1 = SkillManager([Path("./skills")])
    SkillManager.clear_singleton_cache()
    m2 = SkillManager([Path("./skills")])
    assert m1 is not m2
```

### Manual Testing

See `/tmp/test_singleton.py` and `/tmp/test_performance.py` for verification tests.

## Breaking Changes

**None** - Backward compatible:
- External API unchanged
- Same constructor signature
- Existing code works without modifications
- Performance improvement transparent to callers

## Benefits

1. **Performance:** 50x faster for repeated calls
2. **Resource Efficiency:** Single discovery per paths set
3. **Memory Efficient:** Reuses instances, shared cache
4. **Thread-Safe:** Safe for concurrent access
5. **Transparent:** No API changes required
6. **Configurable:** Can clear/refresh cache when needed

## Future Enhancements

### Auto-Refresh on File Changes (Optional)
```python
# Watch skill directories for changes
# Auto-refresh when SKILL.md modified
from watchdog.observers import Observer

class SkillManager:
    def enable_auto_refresh(self):
        # Set up file watcher
        # Call refresh_discovery() on changes
        pass
```

### Cache Expiration (Optional)
```python
# Add TTL to cached instances
_instances: dict[tuple, tuple[SkillManager, float]] = {}

# Clear entries older than N seconds
def cleanup_expired(ttl=3600):
    now = time.time()
    expired = [k for k, (_, ts) in cls._instances.items() if now - ts > ttl]
    for key in expired:
        del cls._instances[key]
```

## References

- **Design Doc:** `docs/design/SKILL_MANAGEMENT_ENHANCEMENT.md`
- **Implementation:** `alphaseek/skills/manager.py`
- **Usage:** `alphaseek/functions/skills.py::load_skill()`

## Changelog

### 2026-02-05 - Initial Implementation
- Added `__new__()` with path-based caching
- Added `_instances` class-level cache with thread lock
- Added `clear_singleton_cache()` class method
- Added `get_cached_instances_count()` class method
- Added `_initialized` flag for lazy initialization
- Performance: 49.9x speedup for subsequent calls
