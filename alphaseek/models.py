"""Data models for Alphaseek sessions."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from typing import TYPE_CHECKING, Any, Literal
from uuid import uuid4

if TYPE_CHECKING:
    from alphaseek.team.models import IssueTeamAssignment

# =============================================================================
# Constants
# =============================================================================

# Default tag for models - used for fallback selection when no tags match
DEFAULT_MODEL_TAG = "default"

# Default system prompt for providers without explicit instructions
DEFAULT_SYSTEM_PROMPT = """You are a helpful AI assistant.

IMPORTANT - DISTRIBUTED EXECUTION:
You are running on Alphaseek, which depends on Flame (https://github.com/xflops/flame) for remote agent execution. Key implications:
- Your code runs on remote Flame executors, not locally
- Session data is persisted via Flame's distributed object cache
- Files cloned or created by one agent are NOT accessible to other remote agents (they run on different machines)
- When spawning remote agents via `assign_tasks`, pass content as strings, not file paths
- If a remote agent needs repo access, have IT call `github_clone` directly"""


@dataclass
class Message:
    """Represents a single message in a conversation."""

    role: Literal["user", "assistant", "system"]
    content: str
    timestamp: datetime
    metadata: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        """Serialize message to dictionary."""
        return {
            "role": self.role,
            "content": self.content,
            "timestamp": self.timestamp.isoformat(),
            "metadata": self.metadata,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> Message:
        """Deserialize message from dictionary."""
        return cls(
            role=data["role"],
            content=data["content"],
            timestamp=datetime.fromisoformat(data["timestamp"]),
            metadata=data.get("metadata", {}),
        )


@dataclass
class ModelConfig:
    """Configuration for a single LLM model.

    Attributes:
        name: Display name (e.g., "GPT-4 Turbo")
        model: Model ID for API calls (e.g., "gpt-4-turbo")
        endpoint: API endpoint path (e.g., "/v1/chat/completions" or "/v1/responses")
        tags: Capability tags for filtering (e.g., ["coding", "reasoning"])
    """

    name: str
    model: str
    endpoint: str
    tags: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        """Serialize model config to dictionary."""
        return {
            "name": self.name,
            "model": self.model,
            "endpoint": self.endpoint,
            "tags": self.tags,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> ModelConfig:
        """Deserialize model config from dictionary."""
        return cls(
            name=data["name"],
            model=data["model"],
            endpoint=data.get(
                "endpoint", data.get("url", "/v1/chat/completions")
            ),  # Support legacy 'url' field
            tags=data.get("tags", []),
        )


@dataclass
class ProviderConfig:
    """Configuration for an LLM provider.

    Attributes:
        provider: Provider type (openai, kimi, anthropic, custom)
        model: Model ID for API calls
        api_key: API key for authentication
        base_url: Base URL for the API (e.g., https://api.openai.com/v1)
        endpoint_url: Endpoint path for API calls (e.g., /chat/completions or /responses)
        temperature: Sampling temperature
        max_tokens: Maximum tokens in response
        stream: Whether to stream responses
        extra_params: Additional parameters to pass to the API
    """

    provider: Literal["openai", "kimi", "anthropic", "custom"]
    model: str
    api_key: str | None = None
    base_url: str | None = None
    endpoint_url: str = "/v1/chat/completions"  # Default OpenAI chat endpoint
    temperature: float = 0.7
    max_tokens: int = 2000
    stream: bool = False
    extra_params: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        """Serialize provider config to dictionary."""
        return {
            "provider": self.provider,
            "model": self.model,
            "base_url": self.base_url,
            "endpoint_url": self.endpoint_url,
            "temperature": self.temperature,
            "max_tokens": self.max_tokens,
            "extra_params": self.extra_params,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> ProviderConfig:
        """Deserialize provider config from dictionary."""
        return cls(
            provider=data.get("provider", "openai"),
            model=data.get("model", "gpt-4"),
            api_key=None,  # Never deserialize API key from storage
            base_url=data.get("base_url"),
            endpoint_url=data.get("endpoint_url", "/v1/chat/completions"),
            temperature=data.get("temperature", 0.7),
            max_tokens=data.get("max_tokens", 2000),
            extra_params=data.get("extra_params", {}),
        )

    @classmethod
    def default(cls) -> ProviderConfig:
        """Create default provider config."""
        return cls(
            provider="openai",
            model="gpt-4",
        )


@dataclass
class AgentSessionContext:
    """Context for agent session execution.

    Bundles session-related context needed for remote agent execution
    and function calls (e.g., assign_tasks).

    For autoscaled services, large objects (config) are stored once in Flame cache
    and only the ObjectRef is passed per invocation to avoid duplicate put_object calls.

    Attributes:
        session_id: Alphaseek session ID for tracking conversation
        messages_ref: Optional ObjectRef for loading messages from Flame cache
        config_ref: Optional ObjectRef for loading config from Flame cache (preferred for remote)
        config: Optional Config instance for local access (not serialized for remote)
        skill_manager: Optional SkillManager instance (recreated on remote from config)
        team_manager: Optional TeamManager instance (recreated on remote from config)
        model_config: Optional ModelConfig for specifying which model to use
    """

    session_id: str | None = None
    messages_ref: Any = None  # ObjectRef from Flame (optional import)
    config_ref: Any = None  # ObjectRef for config (preferred for remote execution)
    config: Any = None  # Config instance for local use (not passed to remote)
    skill_manager: Any = None  # SkillManager instance (recreated on remote)
    team_manager: Any = None  # TeamManager instance (recreated on remote)
    model_config: Any = None  # ModelConfig for specifying the model (optional)

    _cached_config: Any = field(default=None, repr=False, compare=False)

    def has_session(self) -> bool:
        """Check if session context is available."""
        return self.session_id is not None

    def has_messages_ref(self) -> bool:
        """Check if messages can be loaded from Flame cache."""
        return self.messages_ref is not None

    def has_config_ref(self) -> bool:
        """Check if config can be loaded from Flame cache."""
        return self.config_ref is not None

    def get_config(self) -> Any:
        """Get config, loading from ObjectRef if needed.

        Returns config from (in order of preference):
        1. Local config instance (if set)
        2. Cached config (if previously loaded from ref)
        3. Config loaded from config_ref ObjectRef

        Returns:
            Config instance or None if not available
        """
        if self.config is not None:
            return self.config

        if self._cached_config is not None:
            return self._cached_config

        if self.config_ref is not None:
            try:
                from flamepy.core import get_object

                from alphaseek.config import Config

                config_data = get_object(self.config_ref)
                self._cached_config = Config.from_dict(config_data)
                return self._cached_config
            except Exception:
                pass

        return None


@dataclass
class Session:
    """Represents a conversation session."""

    id: str
    title: str
    created_at: datetime
    updated_at: datetime
    messages: list[Message]
    provider_config: ProviderConfig
    metadata: dict[str, Any] = field(default_factory=dict)
    active_skills: list[str] = field(default_factory=list)
    disabled_skills: list[str] = field(default_factory=list)
    team_assignment: IssueTeamAssignment | None = None  # Persisted team assignment for stability

    def to_dict(self) -> dict[str, Any]:
        """Serialize session to dictionary."""
        return {
            "id": self.id,
            "title": self.title,
            "created_at": self.created_at.isoformat(),
            "updated_at": self.updated_at.isoformat(),
            "provider_config": self.provider_config.to_dict(),
            "metadata": self.metadata,
            "active_skills": self.active_skills,
            "disabled_skills": self.disabled_skills,
            "team_assignment": self.team_assignment.to_dict() if self.team_assignment else None,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any], messages: list[Message] | None = None) -> Session:
        """Deserialize session from dictionary."""
        # Support legacy agent_config for backward compatibility
        provider_config_data = data.get("provider_config") or data.get("agent_config", {})
        provider_config = ProviderConfig.from_dict(provider_config_data)

        # Parse team_assignment if present
        team_assignment = None
        if team_data := data.get("team_assignment"):
            from alphaseek.team.models import IssueTeamAssignment

            team_assignment = IssueTeamAssignment.from_dict(team_data)

        return cls(
            id=data["id"],
            title=data["title"],
            created_at=datetime.fromisoformat(data["created_at"]),
            updated_at=datetime.fromisoformat(data["updated_at"]),
            messages=messages or [],
            provider_config=provider_config,
            metadata=data.get("metadata", {}),
            active_skills=data.get("active_skills", []),
            disabled_skills=data.get("disabled_skills", []),
            team_assignment=team_assignment,
        )

    @staticmethod
    def create_new(
        title: str = "New Conversation",
        provider_config: ProviderConfig | None = None,
        active_skills: list[str] | None = None,
        team_assignment: IssueTeamAssignment | None = None,
    ) -> Session:
        """Create a new session with generated UUID.

        Args:
            title: Session title
            provider_config: Provider configuration
            active_skills: Initial active skills (defaults to empty list)
            team_assignment: Team assignment for stable team members across session rounds

        Returns:
            New Session instance
        """
        now = datetime.now()
        return Session(
            id=str(uuid4()),
            title=title,
            created_at=now,
            updated_at=now,
            messages=[],
            provider_config=provider_config or ProviderConfig.default(),
            metadata={"version": "1.0"},
            active_skills=active_skills or [],
            disabled_skills=[],
            team_assignment=team_assignment,
        )

    def add_message(
        self,
        role: Literal["user", "assistant", "system"],
        content: str,
        metadata: dict[str, Any] | None = None,
        member: str | None = None,
    ) -> Message:
        """Add a message to the session.

        Args:
            role: Message role (user, assistant, system)
            content: Message content
            metadata: Optional metadata dictionary
            member: Optional team member ID who authored this message

        Returns:
            The created Message object
        """
        msg_metadata = metadata.copy() if metadata else {}
        if member:
            msg_metadata["member"] = member

        message = Message(
            role=role,
            content=content,
            timestamp=datetime.now(),
            metadata=msg_metadata,
        )
        self.messages.append(message)
        self.updated_at = datetime.now()
        return message

    def get_message_count(self) -> int:
        """Get the total number of messages in the session."""
        return len(self.messages)

    def auto_generate_title(self) -> None:
        """Auto-generate session title from first user message."""
        for message in self.messages:
            if message.role == "user":
                # Use first 50 characters of first user message
                self.title = message.content[:50]
                if len(message.content) > 50:
                    self.title += "..."
                break


@dataclass
class SessionMetadata:
    """Lightweight metadata for session listing."""

    id: str
    title: str
    provider: str
    model: str
    created_at: datetime
    updated_at: datetime
    message_count: int
    size_bytes: int = 0

    def to_dict(self) -> dict[str, Any]:
        """Serialize metadata to dictionary."""
        return {
            "id": self.id,
            "title": self.title,
            "provider": self.provider,
            "model": self.model,
            "created_at": self.created_at.isoformat(),
            "updated_at": self.updated_at.isoformat(),
            "message_count": self.message_count,
            "size_bytes": self.size_bytes,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> SessionMetadata:
        """Deserialize metadata from dictionary."""
        return cls(
            id=data["id"],
            title=data["title"],
            provider=data.get("provider", "unknown"),
            model=data.get("model", "unknown"),
            created_at=datetime.fromisoformat(data["created_at"]),
            updated_at=datetime.fromisoformat(data["updated_at"]),
            message_count=data["message_count"],
            size_bytes=data.get("size_bytes", 0),
        )

    @classmethod
    def from_session(cls, session: Session, size_bytes: int = 0) -> SessionMetadata:
        """Create metadata from a session."""
        return cls(
            id=session.id,
            title=session.title,
            provider=session.provider_config.provider,
            model=session.provider_config.model,
            created_at=session.created_at,
            updated_at=session.updated_at,
            message_count=session.get_message_count(),
            size_bytes=size_bytes,
        )
