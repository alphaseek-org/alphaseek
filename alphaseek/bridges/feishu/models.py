"""Feishu-specific data models for the Feishu bridge."""

from dataclasses import dataclass, field
from datetime import UTC, datetime

from alphaseek.bridges.models import BridgeStats, SerializedObjectRef, _ensure_timezone_aware


@dataclass
class FeishuMessage:
    """Unified message structure for Feishu chat messages.

    Represents a single message in a Feishu chat conversation.

    Attributes:
        message_id: Unique Feishu message ID
        chat_id: Chat/conversation ID this message belongs to
        sender_id: User ID of the message sender
        sender_type: Type of sender (user, bot, app)
        content: Message content (text or structured)
        msg_type: Message type (text, post, image, etc.)
        created_at: When the message was sent
        is_mention: Whether the bot was mentioned in this message
    """

    message_id: str
    chat_id: str
    sender_id: str
    sender_type: str  # "user", "bot", "app"
    content: str
    msg_type: str = "text"  # text, post, image, interactive, etc.
    created_at: datetime = field(default_factory=lambda: datetime.now(UTC))
    is_mention: bool = False

    def __post_init__(self):
        """Ensure created_at is a datetime object."""
        if isinstance(self.created_at, str):
            self.created_at = datetime.fromisoformat(self.created_at.replace("Z", "+00:00"))


@dataclass
class ChatState:
    """State tracking for a single Feishu chat conversation.

    Attributes:
        chat_id: Feishu chat/conversation ID
        chat_type: Type of chat (p2p, group)
        session_id: Alphaseek session ID associated with this chat
        messages_ref: Reference to session messages in Flame cache
        first_seen: When the chat was first observed
        last_updated: When the chat state was last updated
        last_message_id: ID of the last processed message
        last_message_time: Time of the last processed message
        status: Current status (active, idle, closed)
        message_count: Total messages processed in this chat
    """

    chat_id: str
    chat_type: str = "p2p"
    session_id: str | None = None
    messages_ref: SerializedObjectRef | None = None
    first_seen: datetime = field(default_factory=lambda: datetime.now(UTC))
    last_updated: datetime = field(default_factory=lambda: datetime.now(UTC))
    last_message_id: str | None = None
    last_message_time: datetime | None = None
    status: str = "active"
    message_count: int = 0

    def to_dict(self) -> dict:
        return {
            "chat_id": self.chat_id,
            "chat_type": self.chat_type,
            "session_id": self.session_id,
            "messages_ref": self.messages_ref.to_dict() if self.messages_ref else None,
            "first_seen": (
                self.first_seen.isoformat()
                if self.first_seen and isinstance(self.first_seen, datetime)
                else self.first_seen
            ),
            "last_updated": (
                self.last_updated.isoformat()
                if self.last_updated and isinstance(self.last_updated, datetime)
                else self.last_updated
            ),
            "last_message_id": self.last_message_id,
            "last_message_time": (
                self.last_message_time.isoformat()
                if self.last_message_time and isinstance(self.last_message_time, datetime)
                else self.last_message_time
            ),
            "status": self.status,
            "message_count": self.message_count,
        }

    @classmethod
    def from_dict(cls, data: dict) -> "ChatState":
        data = data.copy()
        data["first_seen"] = _ensure_timezone_aware(data.get("first_seen"))
        data["last_updated"] = _ensure_timezone_aware(data.get("last_updated"))
        data["last_message_time"] = _ensure_timezone_aware(data.get("last_message_time"))

        messages_ref_data = data.pop("messages_ref", None)
        messages_ref = (
            SerializedObjectRef.from_dict(messages_ref_data) if messages_ref_data else None
        )

        return cls(**data, messages_ref=messages_ref)


@dataclass
class FeishuBridgeConfig:
    """Feishu-specific bridge configuration.

    Attributes:
        name: Unique name for this bridge instance
        app_id: Feishu app ID (from Feishu Open Platform)
        app_secret: Feishu app secret
        verification_token: Token for event verification (optional)
        encrypt_key: Key for decrypting encrypted events (optional)
        bot_name: Display name of the bot
    """

    name: str
    app_id: str
    app_secret: str
    verification_token: str | None = None
    encrypt_key: str | None = None
    bot_name: str = "Alphaseek Bot"

    auto_reply: bool = True
    reply_in_thread: bool = True
    idle_timeout_hours: int = 24


@dataclass
class FeishuBridgeStats(BridgeStats):
    """Statistics for Feishu bridge operations.

    Extends BridgeStats with Feishu-specific statistics.
    """

    # Feishu-specific stats
    total_chats: int = 0
    active_chats: int = 0
    direct_messages: int = 0
    group_messages: int = 0
    mentions_received: int = 0

    def to_dict(self) -> dict:
        """Convert to dictionary for JSON serialization."""
        return {
            "total_chats": self.total_chats,
            "active_chats": self.active_chats,
            "direct_messages": self.direct_messages,
            "group_messages": self.group_messages,
            "mentions_received": self.mentions_received,
            "total_messages_processed": self.total_messages_processed,
            "responses_posted": self.responses_posted,
            "errors": self.errors,
            "last_check": (
                self.last_check.isoformat()
                if self.last_check and isinstance(self.last_check, datetime)
                else self.last_check
            ),
            "uptime_seconds": self.uptime_seconds,
        }
