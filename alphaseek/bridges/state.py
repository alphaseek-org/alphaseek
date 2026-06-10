"""State persistence for bridge operations."""

import json
import logging
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Any

from alphaseek.bridges.models import BridgeStats, _ensure_timezone_aware

logger = logging.getLogger(__name__)


@dataclass
class BridgeState:
    """Generic state for a bridge instance.

    Subclasses can extend this for bridge-specific state.
    """

    bridge_name: str
    bridge_type: str
    last_check: datetime | None = None
    data: dict[str, Any] = field(default_factory=dict)
    statistics: BridgeStats = field(default_factory=BridgeStats)

    def to_dict(self) -> dict:
        """Convert to dictionary for JSON serialization."""
        return {
            "bridge_name": self.bridge_name,
            "bridge_type": self.bridge_type,
            "last_check": (
                self.last_check.isoformat()
                if self.last_check and isinstance(self.last_check, datetime)
                else self.last_check
            ),
            "data": self.data,
            "statistics": self.statistics.to_dict(),
        }

    @classmethod
    def from_dict(cls, data: dict) -> "BridgeState":
        """Create from dictionary (JSON deserialization)."""
        data["last_check"] = _ensure_timezone_aware(data.get("last_check"))

        # Parse statistics
        stats_data = data.get("statistics", {})
        stats_data["last_check"] = _ensure_timezone_aware(stats_data.get("last_check"))
        data["statistics"] = BridgeStats(**stats_data)

        return cls(**data)


class StateStore:
    """Handles persistence of bridge state to disk."""

    def __init__(self, state_dir: Path):
        """Initialize state store.

        Args:
            state_dir: Directory to store state files
        """
        self.state_dir = Path(state_dir)
        self.state_dir.mkdir(parents=True, exist_ok=True)

    def get_state_file(self, bridge_name: str) -> Path:
        """Get path to state file for a bridge.

        Args:
            bridge_name: Name of the bridge

        Returns:
            Path to state file
        """
        return self.state_dir / f"{bridge_name}-state.json"

    def save_state(self, state: BridgeState) -> None:
        """Save bridge state to disk.

        Uses atomic write (temp + rename) to prevent corruption.

        Args:
            state: Bridge state to save
        """
        state_file = self.get_state_file(state.bridge_name)

        try:
            # Write to temp file first
            temp_file = state_file.with_suffix(".tmp")
            with open(temp_file, "w") as f:
                json.dump(state.to_dict(), f, indent=2)

            # Atomic rename
            temp_file.replace(state_file)

            logger.debug(f"Saved state for bridge '{state.bridge_name}'")
        except Exception as e:
            logger.error(f"Failed to save state for bridge '{state.bridge_name}': {e}")
            raise

    def load_state(self, bridge_name: str, bridge_type: str) -> BridgeState:
        """Load bridge state from disk.

        If state file doesn't exist, returns a new empty state.

        Args:
            bridge_name: Name of the bridge
            bridge_type: Type of the bridge (for new state)

        Returns:
            Loaded or new bridge state
        """
        state_file = self.get_state_file(bridge_name)

        if not state_file.exists():
            logger.info(f"No state file found for bridge '{bridge_name}', creating new state")
            return BridgeState(bridge_name=bridge_name, bridge_type=bridge_type)

        try:
            with open(state_file) as f:
                data = json.load(f)

            state = BridgeState.from_dict(data)
            logger.debug(f"Loaded state for bridge '{bridge_name}'")
            return state
        except Exception as e:
            logger.error(f"Failed to load state for bridge '{bridge_name}': {e}")
            logger.info("Creating new state")
            return BridgeState(bridge_name=bridge_name, bridge_type=bridge_type)

    def delete_state(self, bridge_name: str) -> None:
        """Delete bridge state file.

        Args:
            bridge_name: Name of the bridge
        """
        state_file = self.get_state_file(bridge_name)

        if state_file.exists():
            try:
                state_file.unlink()
                logger.info(f"Deleted state for bridge '{bridge_name}'")
            except Exception as e:
                logger.error(f"Failed to delete state for bridge '{bridge_name}': {e}")
                raise

    def list_bridges(self) -> list[str]:
        """List all bridges with saved state.

        Returns:
            List of bridge names
        """
        bridges = []
        for state_file in self.state_dir.glob("*-state.json"):
            bridge_name = state_file.stem.replace("-state", "")
            bridges.append(bridge_name)
        return bridges
