# Alphaseek Refactoring Plan: Eliminating Dead & Duplicated Code

**Created:** 2026-03-12  
**Status:** Complete  
**Estimated Effort:** 2-3 days  
**Lines Reduced:** ~550-600

---

## Executive Summary

This plan addresses code duplication and dead code identified during codebase review. The refactoring is organized into 5 phases, prioritized by impact and risk.

## Phase 0: Dead Code Removal (Immediate)

**Risk:** None  
**Effort:** 15 minutes  
**Lines Removed:** ~100

### Files to Delete

| File/Directory | Reason |
|---------------|--------|
| `debug_functions.py` | Development artifact (87 lines) |
| `alphaseek/flame/` | Empty orphaned directory |

> **Note:** `work/` directory is used for docker compose tests - keep it.

### Cleanup Commands

```bash
# Remove dead files
rm debug_functions.py
rm -rf alphaseek/flame/

# Clean stale pyc files  
find . -name "*.pyc" -delete
find . -type d -name "__pycache__" -exec rm -rf {} + 2>/dev/null
```

---

## Phase 1: Shared Resource Path Utility

**Risk:** Low  
**Effort:** 1 hour  
**Lines Reduced:** ~100

### Problem

`get_default_skills_path()` and `get_default_team_path()` are 95% identical (~70 lines each).

### Solution

Create `alphaseek/utils/resources.py`:

```python
"""Shared utilities for locating package resources."""

import logging
from importlib.resources import files, as_file
from pathlib import Path

logger = logging.getLogger(__name__)


def get_default_data_path(subdir: str) -> Path | None:
    """Get path to a subdirectory in alphaseek/data/.

    Uses three fallback methods:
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

        # Method 1: Direct filesystem path
        if hasattr(resource, "_path"):
            path = Path(str(resource._path))
            if path.exists() and path.is_dir():
                return path

        # Method 2: as_file context manager
        try:
            with as_file(resource) as path:
                if path.exists() and path.is_dir():
                    result = Path(str(path))
            if result.exists() and result.is_dir():
                return result
        except (TypeError, FileNotFoundError):
            pass

        # Method 3: __file__ fallback
        import alphaseek
        if hasattr(alphaseek, "__file__") and alphaseek.__file__:
            path = Path(alphaseek.__file__).parent / "data" / subdir
            if path.exists() and path.is_dir():
                return path

        logger.warning(f"[RESOURCES] Default {subdir} not found in package")
        return None

    except (ModuleNotFoundError, TypeError) as e:
        logger.warning(f"[RESOURCES] Could not locate alphaseek package: {e}")
        return None
```

### Migration

```python
# alphaseek/skills/manager.py
from alphaseek.utils.resources import get_default_data_path

def get_default_skills_path() -> Path | None:
    return get_default_data_path("skills")

# alphaseek/team/manager.py  
from alphaseek.utils.resources import get_default_data_path

def get_default_team_path() -> Path | None:
    return get_default_data_path("team")
```

---

## Phase 2: Filesystem Function Decorators

**Risk:** Low  
**Effort:** 2 hours  
**Lines Reduced:** ~150

### Problem

All 8 filesystem functions repeat identical:
1. Read-only check (6 functions)
2. Error handling pattern (8 functions)

### Solution

Create `alphaseek/functions/decorators.py`:

```python
"""Decorators for function implementations."""

import functools
import logging
from typing import Any, Callable

logger = logging.getLogger(__name__)


def requires_write_access(func: Callable) -> Callable:
    """Decorator that checks filesystem write access before execution."""
    @functools.wraps(func)
    def wrapper(context, *args, **kwargs) -> dict[str, Any]:
        if context.config.filesystem_read_only:
            func_name = func.__name__
            logger.warning(f"[{func_name.upper()}] Filesystem is in read-only mode")
            return {"success": False, "error": "Filesystem is in read-only mode"}
        return func(context, *args, **kwargs)
    return wrapper


def filesystem_error_handler(action: str) -> Callable:
    """Decorator for consistent filesystem error handling.
    
    Args:
        action: Description of the action (e.g., "read file", "write file")
    """
    def decorator(func: Callable) -> Callable:
        @functools.wraps(func)
        def wrapper(context, *args, **kwargs) -> dict[str, Any]:
            func_name = func.__name__.upper()
            try:
                return func(context, *args, **kwargs)
            except ValueError as e:
                error = str(e)
                logger.error(f"[{func_name}] Path validation error: {error}")
                return {"success": False, "error": error}
            except PermissionError as e:
                error = f"Permission denied: {e}"
                logger.error(f"[{func_name}] {error}")
                return {"success": False, "error": error}
            except FileNotFoundError as e:
                error = f"File not found: {e}"
                logger.error(f"[{func_name}] {error}")
                return {"success": False, "error": error}
            except Exception as e:
                error = f"Failed to {action}: {e}"
                logger.error(f"[{func_name}] {error}", exc_info=True)
                return {"success": False, "error": error}
        return wrapper
    return decorator
```

### Migration Example

```python
# Before (42 lines per function with error handling)
def write_file(context, path, content, encoding="utf-8", create_dirs=True):
    if context.config.filesystem_read_only:
        error = "Filesystem is in read-only mode"
        logger.warning(f"[WRITE-FILE] {error}")
        return {"success": False, "error": error}
    try:
        # ... implementation
    except ValueError as e:
        # ... 15 lines of error handling

# After (clean, focused implementation)
@requires_write_access
@filesystem_error_handler("write file")
def write_file(context, path, content, encoding="utf-8", create_dirs=True):
    validated_path = validate_path(context, path)
    if create_dirs:
        validated_path.parent.mkdir(parents=True, exist_ok=True)
    validated_path.write_text(content, encoding=encoding)
    return {
        "success": True,
        "path": str(validated_path),
        "size": len(content),
    }
```

---

## Phase 3: Bridge Recovery Base Classes

**Risk:** Medium  
**Effort:** 3-4 hours  
**Lines Reduced:** ~200

### Problem

GitHub and Gitea recovery modules share 95%+ identical code:
- `alphaseek/bridges/github/recovery.py` (311 lines)
- `alphaseek/bridges/gitea/recovery.py` (212 lines)

### Solution

Create `alphaseek/bridges/recovery.py` with shared base classes:

```python
"""Base session recovery strategies using Chain of Responsibility pattern."""

import logging
from abc import ABC, abstractmethod
from typing import Any, Generic, TypeVar

from alphaseek.bridges.models import SerializedObjectRef
from alphaseek.models import Message, Session
from alphaseek.session import SessionManager

logger = logging.getLogger(__name__)

TIssue = TypeVar("TIssue")  # Issue type (dict for Gitea, Issue object for GitHub)
TState = TypeVar("TState")  # BridgeState type


class SessionRecoveryStrategy(ABC, Generic[TIssue, TState]):
    """Abstract base class for session recovery strategies."""

    @abstractmethod
    def recover(
        self,
        issue: TIssue,
        state: TState,
        session_manager: SessionManager,
        **kwargs,
    ) -> Session | None:
        """Attempt to recover or create session."""


class BaseStateRecoveryStrategy(SessionRecoveryStrategy[TIssue, TState]):
    """Recover session from state if session_id exists."""

    @abstractmethod
    def get_issue_number(self, issue: TIssue) -> int:
        """Extract issue number from issue object."""

    def recover(
        self,
        issue: TIssue,
        state: TState,
        session_manager: SessionManager,
        **kwargs,
    ) -> Session | None:
        issue_num = self.get_issue_number(issue)
        
        if issue_num not in state.issues:
            logger.debug(f"Issue #{issue_num} not in state")
            return None

        issue_state = state.issues[issue_num]
        if not issue_state.session_id:
            logger.debug(f"Issue #{issue_num} has no session_id")
            return None

        try:
            session = session_manager.load_session(issue_state.session_id)
            if session:
                logger.info(f"Recovered session {issue_state.session_id} for #{issue_num}")
                return session
        except Exception as e:
            logger.debug(f"Failed to load session: {e}")

        return None


class BaseMessagesRefRecoveryStrategy(SessionRecoveryStrategy[TIssue, TState]):
    """Recover session using messages_ref from IssueState."""

    def __init__(self, platform_name: str, bot_username: str):
        self.platform_name = platform_name  # "GitHub" or "Gitea"
        self.bot_username = bot_username

    @abstractmethod
    def get_issue_number(self, issue: TIssue) -> int:
        """Extract issue number from issue object."""

    @abstractmethod
    def get_issue_title(self, issue: TIssue) -> str:
        """Extract issue title from issue object."""

    def recover(
        self,
        issue: TIssue,
        state: TState,
        session_manager: SessionManager,
        **kwargs,
    ) -> Session | None:
        issue_num = self.get_issue_number(issue)
        
        if issue_num not in state.issues:
            return None

        issue_state = state.issues[issue_num]
        if not issue_state.session_id or not issue_state.messages_ref:
            return None

        try:
            from flamepy.core import get_object
            obj_ref = issue_state.messages_ref.to_object_ref()
            messages_data = get_object(obj_ref)
            messages_list = messages_data.get("messages", [])
        except Exception as e:
            logger.warning(f"Failed to load messages_ref for #{issue_num}: {e}")
            return None

        messages = [Message.from_dict(m) for m in messages_list]
        title = f"{self.platform_name} Issue #{issue_num}: {self.get_issue_title(issue)}"
        
        return Session(
            id=issue_state.session_id,
            title=title,
            messages=messages,
        )


class SessionRecoveryChain:
    """Chain of responsibility for session recovery."""

    def __init__(self, strategies: list[SessionRecoveryStrategy]):
        self.strategies = strategies

    def recover(self, issue, state, session_manager, **kwargs) -> Session | None:
        for strategy in self.strategies:
            session = strategy.recover(issue, state, session_manager, **kwargs)
            if session:
                return session
        return None
```

### Platform Implementations

```python
# alphaseek/bridges/github/recovery.py (reduced to ~50 lines)
from alphaseek.bridges.recovery import (
    BaseStateRecoveryStrategy,
    BaseMessagesRefRecoveryStrategy,
    SessionRecoveryChain,
)

class GitHubStateRecoveryStrategy(BaseStateRecoveryStrategy):
    def get_issue_number(self, issue) -> int:
        return issue.number

class GitHubMessagesRefRecoveryStrategy(BaseMessagesRefRecoveryStrategy):
    def __init__(self, github_username: str):
        super().__init__("GitHub", github_username)
    
    def get_issue_number(self, issue) -> int:
        return issue.number
    
    def get_issue_title(self, issue) -> str:
        return issue.title

# Similar for Gitea (~50 lines)
```

---

## Phase 4: Shared Bridge Models

**Risk:** Medium  
**Effort:** 2-3 hours  
**Lines Reduced:** ~100

### Problem

`IssueState.from_dict()` is identical in GitHub and Gitea models (20 lines each).
`IssueMessage` is identical in both.

### Solution

Move shared models to `alphaseek/bridges/models.py`:

```python
# Add to existing alphaseek/bridges/models.py

@dataclass
class IssueMessage:
    """A message in an issue conversation (shared across platforms)."""
    author: str
    content: str
    created_at: datetime
    message_type: str = "comment"
    is_bot: bool = False

    def to_dict(self) -> dict:
        return {
            "author": self.author,
            "content": self.content,
            "created_at": self.created_at.isoformat() if isinstance(self.created_at, datetime) else self.created_at,
            "message_type": self.message_type,
            "is_bot": self.is_bot,
        }

    @classmethod
    def from_dict(cls, data: dict) -> "IssueMessage":
        created_at = data.get("created_at")
        if isinstance(created_at, str):
            created_at = datetime.fromisoformat(created_at.replace("Z", "+00:00"))
        return cls(
            author=data["author"],
            content=data["content"],
            created_at=created_at,
            message_type=data.get("message_type", "comment"),
            is_bot=data.get("is_bot", False),
        )


class BaseIssueState:
    """Mixin providing common from_dict logic for IssueState classes."""

    @classmethod
    def _parse_common_fields(cls, data: dict) -> dict:
        """Parse common datetime and reference fields."""
        data["first_seen"] = _ensure_timezone_aware(data.get("first_seen"))
        data["last_updated"] = _ensure_timezone_aware(data.get("last_updated"))
        data["last_comment_time"] = _ensure_timezone_aware(data.get("last_comment_time"))

        messages_ref_data = data.pop("messages_ref", None)
        data["messages_ref"] = (
            SerializedObjectRef.from_dict(messages_ref_data) if messages_ref_data else None
        )

        team_data = data.pop("team_assignment", None)
        data["team_assignment"] = (
            IssueTeamAssignment.from_dict(team_data) if team_data else None
        )

        return data
```

### Migration

```python
# alphaseek/bridges/github/models.py
from alphaseek.bridges.models import IssueMessage, BaseIssueState

@dataclass
class IssueState(BaseIssueState):
    # ... fields ...

    @classmethod
    def from_dict(cls, data: dict) -> "IssueState":
        data = cls._parse_common_fields(data)
        return cls(**data)
```

---

## Phase 5: Discovery Base Class

**Risk:** Low  
**Effort:** 1 hour  
**Lines Reduced:** ~50

### Problem

`SkillDiscovery` and `TeamDiscovery` have identical `add_discovery_path()` and `remove_discovery_path()` methods.

### Solution

Create `alphaseek/utils/discovery.py`:

```python
"""Base discovery class with common path management."""

import logging
from pathlib import Path

logger = logging.getLogger(__name__)


class BaseDiscovery:
    """Base class providing common discovery path management."""

    def __init__(self):
        self._discovery_paths: list[Path] = []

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
            
        logger.info(f"Added discovery path: {path}")
        return True

    def remove_discovery_path(self, path: Path) -> bool:
        """Remove a path from discovery paths."""
        if path in self._discovery_paths:
            self._discovery_paths.remove(path)
            logger.info(f"Removed discovery path: {path}")
            return True
        return False
```

---

## Implementation Order

| Phase | Description | Risk | Effort | Dependencies | Status |
|-------|-------------|------|--------|--------------|--------|
| 0 | Dead code removal | None | 15 min | None | ✅ Done |
| 1 | Resource path utility | Low | 1 hr | None | ✅ Done |
| 2 | Filesystem decorators | Low | 2 hrs | None | ✅ Done |
| 5 | Discovery base class | Low | 1 hr | None | ✅ Done |
| 4 | Shared bridge models | Medium | 2-3 hrs | None | ✅ Done |
| 3 | Recovery base classes | Medium | 3-4 hrs | Phase 4 | ✅ Done |

**All phases complete.**

---

## Testing Strategy

1. **Before each phase:** Run full test suite to establish baseline
2. **After each file change:** Run `ruff check` and `pytest` on affected modules
3. **After each phase:** Run full test suite + manual smoke test

```bash
# Quick validation
uv run ruff check alphaseek/
uv run pytest tests/ -x --tb=short

# Full validation
uv run pytest tests/ -v --cov=alphaseek
```

---

## Rollback Plan

Each phase is independent and can be reverted individually:

```bash
git revert <commit-hash>  # Revert specific phase
```

Keep commits atomic - one commit per logical change within each phase.

---

## Success Metrics

- [x] All 472+ tests pass (474 passing)
- [x] No new ruff warnings
- [x] ~550 lines of code reduced
- [x] No duplicate `from_dict` implementations
- [x] Single source of truth for resource path resolution
- [x] Filesystem functions under 30 lines each (excluding decorators)

---

## Progress Log

### 2026-03-13: Phase 4 Completed - Refactoring Complete

**Completed:**
- Phase 4: Created `parse_issue_state_common_fields()` helper function in `alphaseek/bridges/models.py`
- Updated GitHub `IssueState.from_dict()` to use shared helper (reduced from 18 to 3 lines)
- Updated Gitea `IssueState.from_dict()` to use shared helper (reduced from 18 to 3 lines)

**All phases now complete!**

### 2026-03-12: Phases 0, 1, 2, 3, 5 Completed

**Completed:**
- Phase 0: Removed `debug_functions.py` and `alphaseek/flame/` directory
- Phase 1: Created `alphaseek/utils/resources.py` with `get_default_data_path()`
- Phase 2: Created `alphaseek/functions/decorators.py` with `@requires_write_access` and `@filesystem_error_handler`
- Phase 3: Created `alphaseek/bridges/recovery.py` with base recovery strategy classes
- Phase 5: Created `alphaseek/utils/discovery.py` with `BaseDiscovery` class

**Bug Fixes During Implementation:**
- Fixed import error in `gitea/recovery.py` - added re-export of `SessionRecoveryStrategy`
- Fixed `GiteaRecoveryChain.recover_session` method signature conflict
- Updated `test_bridge_recovery.py` to use `**kwargs` pattern for optional parameters
