"""Session management for Alphaseek."""

from __future__ import annotations

import logging
from collections.abc import Callable
from datetime import datetime, timedelta
from pathlib import Path
from typing import TYPE_CHECKING, Any

from alphaseek.config import Config
from alphaseek.models import Session, SessionMetadata
from alphaseek.storage import StorageBackend

if TYPE_CHECKING:
    from alphaseek.models import ProviderConfig
    from alphaseek.team.models import IssueTeamAssignment

logger = logging.getLogger(__name__)


class SessionManager:
    """Manages conversation sessions with distributed persistence."""

    def __init__(
        self,
        config: Config | None = None,
        storage_backend: StorageBackend | None = None,
    ):
        """Initialize session manager.

        Args:
            config: Configuration object. If None, loads default config.
            storage_backend: Storage backend to use. If None, creates AgentStorageBackend
                            with sessions_dir from config.data_dir.
        """
        from alphaseek.agent.storage import AgentStorageBackend

        logger.debug("Initializing SessionManager")
        self.config = config or Config.load()

        # Create storage backend with sessions_dir from config
        if storage_backend is None:
            storage_backend = AgentStorageBackend(sessions_dir=self.config.data_dir)

        self.storage = storage_backend
        self._current_session: Session | None = None
        self._save_callback: Callable[[Session], None] | None = None
        logger.debug("SessionManager initialized with agent storage")

    def create_session(
        self,
        title: str = "New Conversation",
        provider_config: ProviderConfig | None = None,
        team_assignment: IssueTeamAssignment | None = None,
    ) -> Session:
        """Create a new session.

        Args:
            title: Session title
            provider_config: Provider configuration
            team_assignment: Optional team assignment for stable team members across session rounds.
                           If provided, this team will be persisted with the session.

        Returns:
            New Session object
        """
        logger.debug(f"Creating new session with title: '{title}'")

        if provider_config is None:
            provider_config = self.config.get_provider_config()
            logger.debug(
                f"Using provider config: {provider_config.provider}/{provider_config.model}"
            )

        # Get enabled skills from skill manager (always enabled)
        active_skills = []
        try:
            from alphaseek.skills.manager import SkillManager

            skill_manager = SkillManager(
                discovery_paths=self.config.skills_discovery_paths,
                max_skill_size_mb=self.config.skills_max_size_mb,
            )
            # Get list of enabled skill IDs
            enabled_skills = skill_manager.list_skills(enabled_only=True)
            active_skills = [skill.id for skill in enabled_skills]
            logger.debug(f"Adding enabled skills to new session: {active_skills}")
        except Exception as e:
            logger.warning(f"Failed to load global skills: {e}")

        session = Session.create_new(
            title=title,
            provider_config=provider_config,
            active_skills=active_skills,
            team_assignment=team_assignment,
        )
        self._current_session = session
        logger.debug(f"Session object created with ID: {session.id}")

        # Note: We don't save immediately here. The caller is responsible for
        # calling save_session() after any initial setup (e.g., adding system messages).
        # This avoids the debounce issue where rapid saves get skipped.

        logger.info(
            f"Created new session: {session.id} (title: '{title}', active_skills: {len(active_skills)}, "
            f"team_assignment: {'yes' if team_assignment else 'no'})"
        )
        return session

    def load_session(self, session_id: str) -> Session | None:
        """Load session from local storage. Returns None if not found."""
        logger.debug(f"Loading session: {session_id}")
        session = self.storage.load_session(session_id)
        if session:
            self._current_session = session
            logger.info(
                f"Loaded session: {session_id} (title: '{session.title}', messages: {len(session.messages)})"
            )
        else:
            logger.debug(f"Session not found locally: {session_id}")
        return session

    def get_or_create_session(
        self,
        session_id: str | None = None,
        title: str = "New Conversation",
        provider_config: ProviderConfig | None = None,
        team_assignment: IssueTeamAssignment | None = None,
    ) -> Session:
        """Load existing session or create new one if not found locally."""
        if session_id:
            session = self.load_session(session_id)
            if session:
                return session
            logger.debug(f"Session {session_id} not found, creating new")

        return self.create_session(
            title=title,
            provider_config=provider_config,
            team_assignment=team_assignment,
        )

    def save_session(self, session: Session | None = None) -> None:
        """Save a session.

        Args:
            session: Session to save. If None, saves current session.
        """
        session = session or self._current_session
        if not session:
            logger.debug("No session to save")
            return

        logger.debug(f"Saving session: {session.id} (messages={len(session.messages)})")

        try:
            self.storage.save_session(session)
            logger.debug(f"Saved session: {session.id} successfully")

            # Call save callback if registered
            if self._save_callback:
                logger.debug("Calling save callback")
                self._save_callback(session)

        except Exception as e:
            logger.error(f"Failed to save session {session.id}: {e}", exc_info=True)

    def delete_session(self, session_id: str) -> bool:
        """Delete a session.

        Args:
            session_id: Session ID to delete

        Returns:
            True if deleted, False otherwise
        """
        logger.debug(f"Deleting session: {session_id}")
        success = self.storage.delete_session(session_id)
        if success:
            logger.info(f"Successfully deleted session: {session_id}")
            if self._current_session and self._current_session.id == session_id:
                logger.debug("Cleared current session reference")
                self._current_session = None
        else:
            logger.warning(f"Failed to delete session: {session_id}")
        return success

    def list_sessions(self) -> list[SessionMetadata]:
        """List all available sessions.

        Returns:
            List of SessionMetadata objects, sorted by updated_at (newest first)
        """
        logger.debug("Listing all sessions")
        sessions = self.storage.list_sessions()
        logger.debug(f"Found {len(sessions)} session(s)")
        return sessions

    def get_last_session(self) -> Session | None:
        """Get the most recently updated session.

        Returns:
            Session object or None if no sessions exist
        """
        logger.debug("Getting last session")
        sessions = self.list_sessions()
        if not sessions:
            logger.debug("No sessions found")
            return None

        # Sessions are already sorted by updated_at (newest first)
        last_session_id = sessions[0].id
        logger.debug(f"Loading most recent session: {last_session_id}")
        return self.load_session(last_session_id)

    def get_current_session(self) -> Session | None:
        """Get the current active session.

        Returns:
            Current Session object or None
        """
        return self._current_session

    def set_current_session(self, session: Session) -> None:
        """Set the current active session.

        Args:
            session: Session to set as current
        """
        self._current_session = session

    def export_session(self, session_id: str, output_path: Path) -> bool:
        """Export a session to a JSON file.

        Args:
            session_id: Session ID to export
            output_path: Output file path

        Returns:
            True if exported successfully, False otherwise
        """
        if hasattr(self.storage, "export_session"):
            return self.storage.export_session(session_id, output_path)
        return False

    def cleanup_old_sessions(
        self,
        older_than_days: int | None = None,
        keep_latest: int | None = None,
    ) -> tuple[int, int]:
        """Clean up old sessions based on retention policy.

        Args:
            older_than_days: Delete sessions older than this many days.
                           If None, uses config retention_days.
            keep_latest: Keep this many of the most recent sessions.
                        If None, uses config max_sessions.

        Returns:
            Tuple of (number of sessions deleted, bytes freed)
        """
        if older_than_days is None:
            older_than_days = self.config.retention_days

        if keep_latest is None:
            keep_latest = self.config.max_sessions

        logger.debug(
            f"Cleaning up sessions (older_than={older_than_days} days, keep_latest={keep_latest})"
        )

        sessions = self.list_sessions()
        logger.debug(f"Total sessions before cleanup: {len(sessions)}")

        cutoff_date = datetime.now() - timedelta(days=older_than_days)
        logger.debug(f"Cutoff date: {cutoff_date}")

        # Find sessions to delete
        to_delete: list[SessionMetadata] = []

        # Delete sessions older than cutoff date
        for session in sessions:
            if session.updated_at < cutoff_date:
                logger.debug(
                    f"Session {session.id} marked for deletion (updated: {session.updated_at})"
                )
                to_delete.append(session)

        logger.debug(f"Found {len(to_delete)} session(s) older than {older_than_days} days")

        # If we still have more than max_sessions, delete oldest ones
        remaining_count = len(sessions) - len(to_delete)
        if remaining_count > keep_latest:
            # Sort by updated_at (oldest first)
            remaining = [s for s in sessions if s not in to_delete]
            remaining.sort(key=lambda s: s.updated_at)

            excess_count = remaining_count - keep_latest
            logger.debug(
                f"Need to delete {excess_count} more session(s) to stay within max_sessions={keep_latest}"
            )

            for session in remaining[:excess_count]:
                logger.debug(f"Session {session.id} marked for deletion (excess)")
                to_delete.append(session)

        # Delete sessions
        deleted_count = 0
        bytes_freed = 0

        logger.debug(f"Deleting {len(to_delete)} session(s)")
        for session in to_delete:
            if self.delete_session(session.id):
                deleted_count += 1
                bytes_freed += session.size_bytes

        if deleted_count > 0:
            logger.info(f"Cleaned up {deleted_count} sessions, freed {bytes_freed / 1024:.1f} KB")
        else:
            logger.debug("No sessions deleted during cleanup")

        return deleted_count, bytes_freed

    def register_save_callback(self, callback: Callable[[Session], None]) -> None:
        """Register a callback to be called after each save.

        Args:
            callback: Function to call with the saved session
        """
        self._save_callback = callback

    def session_exists(self, session_id: str) -> bool:
        """Check if a session exists.

        Args:
            session_id: Session ID to check

        Returns:
            True if session exists, False otherwise
        """
        return self.storage.session_exists(session_id)

    def get_session_refs(self, session_id: str) -> Any:
        """Get session references (metadata_ref, messages_ref) for a session.

        Args:
            session_id: Session ID to get refs for

        Returns:
            SessionRefs object if storage supports it, None otherwise
        """
        return self.storage.get_session_refs(session_id)
