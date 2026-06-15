"""Generic data models for the bridge system."""

from dataclasses import dataclass, field
from datetime import UTC, datetime
from enum import Enum
from typing import Any


def _ensure_timezone_aware(dt_or_str: datetime | str | None) -> datetime | None:
    """Ensure datetime is timezone-aware (assumes UTC if naive)."""
    if dt_or_str is None:
        return None

    dt = datetime.fromisoformat(dt_or_str) if isinstance(dt_or_str, str) else dt_or_str
    return dt if dt.tzinfo else dt.replace(tzinfo=UTC)


def parse_issue_state_common_fields(data: dict[str, Any]) -> dict[str, Any]:
    """Parse common IssueState fields from dict for deserialization."""
    from alphaseek.team.models import IssueTeamAssignment

    data["first_seen"] = _ensure_timezone_aware(data.get("first_seen"))
    data["last_updated"] = _ensure_timezone_aware(data.get("last_updated"))
    data["last_comment_time"] = _ensure_timezone_aware(data.get("last_comment_time"))

    messages_ref_data = data.pop("messages_ref", None)
    messages_ref = SerializedObjectRef.from_dict(messages_ref_data) if messages_ref_data else None

    team_data = data.pop("team_assignment", None)
    team_assignment = IssueTeamAssignment.from_dict(team_data) if team_data else None

    return {"messages_ref": messages_ref, "team_assignment": team_assignment}


@dataclass
class IssueMessage:
    """Unified message structure for issue description and comments."""

    author: str
    content: str
    created_at: datetime

    def __post_init__(self):
        if isinstance(self.created_at, str):
            self.created_at = datetime.fromisoformat(self.created_at.replace("Z", "+00:00"))


@dataclass
class SerializedObjectRef:
    """Serializable representation of Flame ObjectRef.

    Stores flamepy.core.ObjectRef fields in JSON-serializable format
    for persistence in bridge state. Enables session recovery from
    Flame cache when local session files are unavailable.

    Attributes:
        endpoint: Cache server endpoint (e.g., "grpc://127.0.0.1:9090")
        key: Object key in format "session_id/object_id"
        version: Object version (default 0)
    """

    endpoint: str
    key: str
    version: int = 0

    def to_dict(self) -> dict[str, Any]:
        return {
            "endpoint": self.endpoint,
            "key": self.key,
            "version": self.version,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "SerializedObjectRef":
        return cls(
            endpoint=data["endpoint"],
            key=data["key"],
            version=data.get("version", 0),
        )

    def to_object_ref(self) -> Any:
        """Convert to flamepy.core.ObjectRef."""
        from flamepy.core import ObjectRef

        return ObjectRef(
            endpoint=self.endpoint,
            key=self.key,
            version=self.version,
        )

    @classmethod
    def from_object_ref(cls, obj_ref: Any) -> "SerializedObjectRef":
        """Create from flamepy.core.ObjectRef."""
        return cls(
            endpoint=obj_ref.endpoint,
            key=obj_ref.key,
            version=obj_ref.version,
        )


class BridgeType(Enum):
    """Supported bridge types."""

    CLI = "cli"
    FEISHU = "feishu"
    SLACK = "slack"
    WECHAT = "wechat"


class BridgeStatus(Enum):
    """Bridge operational status."""

    STOPPED = "stopped"
    STARTING = "starting"
    RUNNING = "running"
    PAUSED = "paused"
    STOPPING = "stopping"
    ERROR = "error"


@dataclass
class BridgeStats:
    """Statistics for bridge operations."""

    total_messages_processed: int = 0
    active_conversations: int = 0
    responses_posted: int = 0
    errors: int = 0
    last_check: datetime | None = None
    uptime_seconds: float = 0.0
    # Feishu-specific stats
    direct_messages: int = 0
    group_messages: int = 0
    mentions_received: int = 0
    total_chats: int = 0
    active_chats: int = 0

    def to_dict(self) -> dict:
        """Convert to dictionary for JSON serialization."""
        return {
            "total_messages_processed": self.total_messages_processed,
            "active_conversations": self.active_conversations,
            "responses_posted": self.responses_posted,
            "errors": self.errors,
            "last_check": (
                self.last_check.isoformat()
                if self.last_check and isinstance(self.last_check, datetime)
                else self.last_check
            ),
            "uptime_seconds": self.uptime_seconds,
        }


@dataclass
class BridgeConfig:
    """Configuration for a bridge instance."""

    name: str
    bridge_type: BridgeType
    enabled: bool = True
    check_interval: int = 300

    # Type-specific config stored as dict
    config: dict = field(default_factory=dict)
