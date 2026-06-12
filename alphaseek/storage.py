"""Storage backend interface for session persistence.

This module defines the abstract StorageBackend interface.
Concrete implementations:
- AgentStorageBackend (alphaseek.agent.storage): Distributed storage using Flame
"""

import logging
from abc import ABC, abstractmethod
from pathlib import Path
from typing import Any

from alphaseek.models import Session, SessionMetadata

logger = logging.getLogger(__name__)


class StorageBackend(ABC):
    """Abstract interface for storage operations.

    All session persistence in Alphaseek goes through distributed storage.
    This abstract class defines the contract that AgentStorageBackend implements.
    """

    @abstractmethod
    def save_session(self, session: Session) -> None:
        """Save a session to storage."""
        pass

    @abstractmethod
    def load_session(self, session_id: str) -> Session | None:
        """Load a session from storage."""
        pass

    @abstractmethod
    def delete_session(self, session_id: str) -> bool:
        """Delete a session from storage."""
        pass

    @abstractmethod
    def list_sessions(self) -> list[SessionMetadata]:
        """List all available sessions."""
        pass

    @abstractmethod
    def session_exists(self, session_id: str) -> bool:
        """Check if a session exists."""
        pass

    @abstractmethod
    def export_session(self, session_id: str, output_path: Path) -> bool:
        """Export a session to a standalone JSON file.

        Args:
            session_id: Session ID to export
            output_path: Output file path

        Returns:
            True if exported successfully, False otherwise
        """
        pass

    def get_session_refs(self, session_id: str) -> Any:
        """Get session references (metadata_ref, messages_ref) for a session.

        This method is optional - only AgentStorageBackend implements it.
        Other storage backends return None by default.

        Args:
            session_id: Session ID to get refs for

        Returns:
            SessionRefs object if available, None otherwise
        """
        return None
