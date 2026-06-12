"""Storage backend for session persistence.

This module implements the StorageBackend class that uses Flame's
distributed object cache for storing sessions. Key design decisions:

1. 1:1 Session Mapping: Alphaseek session ID = Flame session ID
2. Object Organization:
   - Each session stores metadata and messages as separate objects
   - Session discovery via local index + Flame cache
3. Local Index:
   - Session refs (ObjectRef pointers) are persisted locally
   - Enables CLI to discover sessions without Flame cache access
   - Actual data remains in Flame's distributed cache

Data Model:
    | Alphaseek Concept | Flame Session ID         | Object Key | Content                     |
    |------------------|--------------------------|------------|------------------------------|
    | Session metadata | {alphaseek_session_id}    | metadata   | Session.to_dict()           |
    | Session messages | {alphaseek_session_id}    | messages   | [Message.to_dict(), ...]    |
    | Local index      | ~/.alphaseek/sessions/    | {id}.json  | SessionRefs serialization   |
"""

from __future__ import annotations

import json
import logging
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import TYPE_CHECKING, Any

from flamepy import FlameError, FlameErrorCode
from flamepy.core import (
    ObjectRef,
    get_object,
    put_object,
    update_object,
)
from flamepy.core import (
    list_sessions as list_flame_sessions,
)

from alphaseek.models import Message, Session, SessionMetadata
from alphaseek.storage import StorageBackend

logger = logging.getLogger(__name__)

CACHE_APP_NAME = "alphaseek-agent"

if TYPE_CHECKING:
    from flamepy.core import ObjectRef as ObjectRefType
else:
    ObjectRefType = Any


class ConnectionError(Exception):
    """Raised when connection to Flame cluster fails.

    Attributes:
        code: FlameErrorCode indicating the type of error (if from Flame)
        message: Human-readable error message
    """

    def __init__(self, message: str, code: FlameErrorCode | None = None):
        super().__init__(message)
        self.code = code
        self.message = message

    @classmethod
    def from_flame_error(cls, error: FlameError) -> ConnectionError:
        """Create a ConnectionError from a FlameError."""
        return cls(f"Flame connection error: {error}", error.code)


class StorageError(Exception):
    """Raised when a storage operation fails.

    Attributes:
        code: FlameErrorCode indicating the type of error (if from Flame)
        message: Human-readable error message
    """

    def __init__(self, message: str, code: FlameErrorCode | None = None):
        super().__init__(message)
        self.code = code
        self.message = message

    @classmethod
    def from_flame_error(cls, error: FlameError) -> StorageError:
        """Create a StorageError from a FlameError."""
        return cls(f"Flame storage error: {error}", error.code)


@dataclass
class SessionRefs:
    """Tracks Flame object references for a session.

    Each session has two objects stored in Flame:
    - metadata_ref: Points to session metadata (id, title, timestamps, config)
    - messages_ref: Points to message history

    Attributes:
        session_id: The Alphaseek session ID (also used as Flame session ID)
        metadata_ref: ObjectRef for session metadata
        messages_ref: ObjectRef for session messages
    """

    session_id: str
    metadata_ref: ObjectRef | None = None
    messages_ref: ObjectRef | None = None

    def to_dict(self) -> dict[str, Any]:
        """Serialize to dictionary for local persistence."""
        return {
            "session_id": self.session_id,
            "metadata_ref": asdict(self.metadata_ref) if self.metadata_ref else None,
            "messages_ref": asdict(self.messages_ref) if self.messages_ref else None,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> SessionRefs:
        """Deserialize from dictionary."""
        metadata_ref = None
        messages_ref = None

        if data.get("metadata_ref"):
            metadata_ref = ObjectRef(**data["metadata_ref"])
        if data.get("messages_ref"):
            messages_ref = ObjectRef(**data["messages_ref"])

        return cls(
            session_id=data["session_id"],
            metadata_ref=metadata_ref,
            messages_ref=messages_ref,
        )


class AgentStorageBackend(StorageBackend):
    """Storage backend using Flame's distributed object cache.

    This backend stores sessions in Flame's distributed cache, enabling:
    - Distributed session access across machines
    - Persistence beyond local storage
    - Scalable session management

    Architecture:
        - Each Alphaseek session maps 1:1 to a Flame session
        - Session ID is used as the Flame session ID
        - Metadata and messages stored as separate objects in Flame
        - Local index (SessionRefs) persisted to enable CLI discovery

    Usage:
        backend = AgentStorageBackend()
        backend.save_session(session)
        loaded = backend.load_session(session_id)
    """

    # Default sessions directory
    DEFAULT_SESSIONS_DIR = Path.home() / ".alphaseek" / "sessions"

    @staticmethod
    def _get_cache_key_prefix(session_id: str) -> str:
        """Return Flame's required '<app>/<session>' cache key prefix."""
        return f"{CACHE_APP_NAME}/{session_id}"

    def __init__(self, sessions_dir: Path | None = None):
        """Initialize agent storage backend.

        Args:
            sessions_dir: Directory for local session index files.
                          Defaults to ~/.alphaseek/sessions

        Raises:
            ConnectionError: If connection fails
        """
        self._sessions_dir = sessions_dir or self.DEFAULT_SESSIONS_DIR
        self._sessions_dir.mkdir(parents=True, exist_ok=True)
        self._refs_cache: dict[str, SessionRefs] = {}

        # Load existing session refs from local index
        self._load_local_index()

        self._check_flame_connection()
        logger.info(
            f"[AGENT-STORAGE] Initialized AgentStorageBackend "
            f"(sessions_dir={self._sessions_dir}, cached={len(self._refs_cache)})"
        )

    def _get_index_path(self, session_id: str) -> Path:
        """Get the local index file path for a session."""
        return self._sessions_dir / f"{session_id}.json"

    def _load_local_index(self) -> None:
        """Load session refs from local index files."""
        if not self._sessions_dir.exists():
            return

        for index_file in self._sessions_dir.glob("*.json"):
            try:
                with open(index_file, encoding="utf-8") as f:
                    data = json.load(f)
                refs = SessionRefs.from_dict(data)
                self._refs_cache[refs.session_id] = refs
                logger.debug(f"[AGENT-STORAGE] Loaded index for session {refs.session_id}")
            except Exception as e:
                logger.warning(f"[AGENT-STORAGE] Failed to load index file {index_file}: {e}")

        logger.debug(f"[AGENT-STORAGE] Loaded {len(self._refs_cache)} session(s) from local index")

    def _save_local_index(self, refs: SessionRefs) -> None:
        """Save session refs to local index file."""
        index_path = self._get_index_path(refs.session_id)
        try:
            index_data = refs.to_dict()
            with open(index_path, "w", encoding="utf-8") as f:
                json.dump(index_data, f, indent=2)
            logger.debug(
                f"[AGENT-STORAGE] Saved index for session {refs.session_id} "
                f"(has_messages_ref={refs.messages_ref is not None})"
            )
        except Exception as e:
            logger.warning(
                f"[AGENT-STORAGE] Failed to save index for session {refs.session_id}: {e}"
            )

    def _delete_local_index(self, session_id: str) -> None:
        """Delete local index file for a session."""
        index_path = self._get_index_path(session_id)
        try:
            if index_path.exists():
                index_path.unlink()
                logger.debug(f"[AGENT-STORAGE] Deleted index for session {session_id}")
        except Exception as e:
            logger.warning(f"[AGENT-STORAGE] Failed to delete index for session {session_id}: {e}")

    def _check_flame_connection(self) -> None:
        """Verify connection to Flame cluster.

        Raises:
            ConnectionError: If connection fails
        """
        try:
            # Try to list sessions to verify connection
            list_flame_sessions()
            logger.debug("[AGENT-STORAGE] Flame connection verified")
        except FlameError as e:
            logger.error(f"[AGENT-STORAGE] Flame error connecting: {e}")
            raise ConnectionError.from_flame_error(e) from e
        except Exception as e:
            logger.error(f"[AGENT-STORAGE] Failed to connect to Flame: {e}")
            raise ConnectionError(f"Failed to connect to Flame cluster: {e}") from e

    def save_session(self, session: Session) -> None:
        """Save a session to Flame cache.

        Creates or updates session data in Flame's distributed cache.
        Also persists session refs to local index for CLI discovery.

        Args:
            session: Session to save

        Raises:
            StorageError: If save operation fails
        """
        logger.info(f"[AGENT-STORAGE] Saving session {session.id} (storage_id={id(self)})")

        try:
            # Get or create refs for this session
            refs = self._refs_cache.get(session.id, SessionRefs(session_id=session.id))
            cache_key_prefix = self._get_cache_key_prefix(session.id)

            # Prepare session metadata (without messages)
            metadata = session.to_dict()

            # Save/update metadata
            if refs.metadata_ref:
                refs.metadata_ref = update_object(refs.metadata_ref, metadata)
                logger.debug(f"[AGENT-STORAGE] Updated metadata for session {session.id}")
            else:
                refs.metadata_ref = put_object(cache_key_prefix, metadata)
                logger.debug(f"[AGENT-STORAGE] Created metadata for session {session.id}")

            # Prepare messages
            messages_data = {"messages": [m.to_dict() for m in session.messages]}

            # Save/update messages
            if refs.messages_ref:
                refs.messages_ref = update_object(refs.messages_ref, messages_data)
                logger.debug(
                    f"[AGENT-STORAGE] Updated {len(session.messages)} messages "
                    f"for session {session.id}"
                )
            else:
                refs.messages_ref = put_object(cache_key_prefix, messages_data)
                logger.debug(
                    f"[AGENT-STORAGE] Created {len(session.messages)} messages "
                    f"for session {session.id}"
                )

            # Update local cache and persist to local index
            self._refs_cache[session.id] = refs
            self._save_local_index(refs)

            logger.info(
                f"[AGENT-STORAGE] Saved session {session.id} (messages={len(session.messages)})"
            )

        except FlameError as e:
            logger.error(f"[AGENT-STORAGE] Flame error saving session {session.id}: {e}")
            raise StorageError.from_flame_error(e) from e
        except Exception as e:
            logger.error(f"[AGENT-STORAGE] Failed to save session {session.id}: {e}")
            raise StorageError(f"Failed to save session: {e}") from e

    def load_session(self, session_id: str) -> Session | None:
        """Load a session from Flame cache.

        Args:
            session_id: Session ID to load

        Returns:
            Session object or None if not found
        """
        logger.debug(f"[AGENT-STORAGE] Loading session {session_id}")

        try:
            # Check local cache first
            refs = self._refs_cache.get(session_id)

            if not refs or not refs.metadata_ref:
                logger.warning(f"[AGENT-STORAGE] Session not found: {session_id}")
                return None

            # Load metadata
            metadata = get_object(refs.metadata_ref)

            # Load messages
            messages: list[Message] = []
            if refs.messages_ref:
                logger.debug(f"[AGENT-STORAGE] Loading messages from ref: {refs.messages_ref.key}")
                try:
                    messages_data = get_object(refs.messages_ref)
                    logger.debug(
                        f"[AGENT-STORAGE] Got messages_data: {type(messages_data)}, "
                        f"keys={list(messages_data.keys()) if isinstance(messages_data, dict) else 'N/A'}"
                    )
                    messages = [Message.from_dict(m) for m in messages_data.get("messages", [])]
                except Exception as e:
                    logger.error(f"[AGENT-STORAGE] Failed to load messages from Flame cache: {e}")
            else:
                logger.warning(
                    f"[AGENT-STORAGE] No messages_ref for session {session_id}, messages will be empty"
                )

            # Reconstruct session
            session = Session.from_dict(metadata, messages)

            logger.info(f"[AGENT-STORAGE] Loaded session {session_id} (messages={len(messages)})")
            return session

        except Exception as e:
            logger.error(f"[AGENT-STORAGE] Failed to load session {session_id}: {e}")
            return None

    def delete_session(self, session_id: str) -> bool:
        """Delete a session from Flame cache and local index.

        Note: Flame objects are garbage collected when no references exist.
        We remove from local cache and index; actual cleanup is handled by Flame.

        Args:
            session_id: Session ID to delete

        Returns:
            True if deleted, False if not found
        """
        logger.debug(f"[AGENT-STORAGE] Deleting session {session_id}")

        try:
            # Check if session exists in local cache
            if session_id not in self._refs_cache:
                logger.warning(f"[AGENT-STORAGE] Session not found for deletion: {session_id}")
                return False

            # Remove from local cache and delete local index
            del self._refs_cache[session_id]
            self._delete_local_index(session_id)

            logger.info(f"[AGENT-STORAGE] Deleted session {session_id}")
            return True

        except Exception as e:
            logger.error(f"[AGENT-STORAGE] Failed to delete session {session_id}: {e}")
            return False

    def list_sessions(self) -> list[SessionMetadata]:
        """List all available sessions with metadata.

        Sessions are discovered from the local index (persisted refs).
        Metadata is loaded from Flame cache for each session.

        Returns:
            List of SessionMetadata objects, sorted by updated_at (newest first)
        """
        logger.debug("[AGENT-STORAGE] Listing sessions")

        try:
            # Get sessions from local refs cache (loaded from disk on init)
            sessions = []
            for session_id, refs in self._refs_cache.items():
                if refs.metadata_ref:
                    try:
                        metadata = get_object(refs.metadata_ref)
                        session = Session.from_dict(metadata, [])
                        sessions.append(
                            SessionMetadata(
                                id=session.id,
                                title=session.title,
                                provider=session.provider_config.provider,
                                model=session.provider_config.model,
                                created_at=session.created_at,
                                updated_at=session.updated_at,
                                message_count=len(session.messages),
                                size_bytes=0,  # Size not tracked in Flame backend
                            )
                        )
                    except Exception as e:
                        logger.warning(
                            f"[AGENT-STORAGE] Failed to load metadata for {session_id}: {e}"
                        )

            # Sort by updated_at (newest first)
            sessions.sort(key=lambda s: s.updated_at, reverse=True)

            logger.info(f"[AGENT-STORAGE] Listed {len(sessions)} session(s)")
            return sessions

        except Exception as e:
            logger.error(f"[AGENT-STORAGE] Failed to list sessions: {e}")
            return []

    def session_exists(self, session_id: str) -> bool:
        """Check if a session exists.

        Args:
            session_id: Session ID to check

        Returns:
            True if session exists, False otherwise
        """
        # Check local cache
        return session_id in self._refs_cache

    def get_session_refs(self, session_id: str) -> SessionRefs | None:
        """Get the SessionRefs for a session.

        This provides access to the ObjectRefs for session metadata and messages,
        enabling local agents to load cached messages on-demand when refs exist.

        Args:
            session_id: Session ID to get refs for

        Returns:
            SessionRefs if session exists in cache, None otherwise
        """
        return self._refs_cache.get(session_id)

    def get_messages_ref(self, session_id: str) -> ObjectRef | None:
        """Get the ObjectRef for session messages.

        Convenience method to get just the messages ObjectRef, which can be
        passed to agent execution for on-demand message loading.

        Args:
            session_id: Session ID to get messages ref for

        Returns:
            ObjectRef for messages if session exists and has messages, None otherwise
        """
        refs = self._refs_cache.get(session_id)
        logger.info(
            f"[AGENT-STORAGE] get_messages_ref({session_id}): "
            f"cache_keys={list(self._refs_cache.keys())}, "
            f"refs={'found' if refs else 'None'}, "
            f"messages_ref={refs.messages_ref.key if refs and refs.messages_ref else 'None'}"
        )
        if refs:
            return refs.messages_ref
        return None

    def export_session(self, session_id: str, output_path: Path) -> bool:
        """Export a session to a standalone JSON file.

        Args:
            session_id: Session ID to export
            output_path: Output file path

        Returns:
            True if exported successfully, False otherwise
        """
        import json

        session = self.load_session(session_id)
        if not session:
            return False

        try:
            export_data = {
                **session.to_dict(),
                "messages": [msg.to_dict() for msg in session.messages],
            }

            with open(output_path, "w", encoding="utf-8") as f:
                json.dump(export_data, f, indent=2, ensure_ascii=False)

            logger.info(f"[AGENT-STORAGE] Exported session {session_id} to {output_path}")
            return True

        except Exception as e:
            logger.error(f"[AGENT-STORAGE] Failed to export session {session_id}: {e}")
            return False
