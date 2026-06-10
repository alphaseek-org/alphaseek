"""Bridge manager for orchestrating multiple bridge instances."""

import logging
from pathlib import Path

from alphaseek.bridges.base import BaseBridge
from alphaseek.bridges.models import BridgeStats, BridgeStatus

logger = logging.getLogger(__name__)


class BridgeManager:
    """Manages multiple bridge instances and coordinates their operation."""

    def __init__(self, data_dir: Path):
        """Initialize bridge manager.

        Args:
            data_dir: Directory for bridge data storage
        """
        self.data_dir = Path(data_dir)
        self.data_dir.mkdir(parents=True, exist_ok=True)

        self._bridges: dict[str, BaseBridge] = {}
        logger.info(f"BridgeManager initialized with data_dir: {data_dir}")

    def register_bridge(self, name: str, bridge: BaseBridge) -> None:
        """Register a bridge instance.

        Args:
            name: Unique name for the bridge
            bridge: Bridge instance to register

        Raises:
            ValueError: If bridge name already registered
        """
        if name in self._bridges:
            raise ValueError(f"Bridge '{name}' is already registered")

        self._bridges[name] = bridge
        logger.info(f"Registered bridge: {name} (type: {bridge.bridge_type})")

    def unregister_bridge(self, name: str) -> None:
        """Unregister a bridge instance.

        Args:
            name: Name of bridge to unregister

        Raises:
            KeyError: If bridge not found
        """
        if name not in self._bridges:
            raise KeyError(f"Bridge '{name}' not found")

        # Stop bridge if running
        bridge = self._bridges[name]
        if bridge.status == BridgeStatus.RUNNING:
            bridge.stop()

        del self._bridges[name]
        logger.info(f"Unregistered bridge: {name}")

    def get_bridge(self, name: str) -> BaseBridge | None:
        """Get bridge by name.

        Args:
            name: Bridge name

        Returns:
            Bridge instance or None if not found
        """
        return self._bridges.get(name)

    def list_bridges(self) -> list[str]:
        """List all registered bridge names.

        Returns:
            List of bridge names
        """
        return list(self._bridges.keys())

    def start_bridge(self, name: str) -> None:
        """Start a specific bridge.

        Args:
            name: Bridge name

        Raises:
            KeyError: If bridge not found
        """
        if name not in self._bridges:
            raise KeyError(f"Bridge '{name}' not found")

        bridge = self._bridges[name]
        bridge.start()
        logger.info(f"Started bridge: {name}")

    def stop_bridge(self, name: str) -> None:
        """Stop a specific bridge.

        Args:
            name: Bridge name

        Raises:
            KeyError: If bridge not found
        """
        if name not in self._bridges:
            raise KeyError(f"Bridge '{name}' not found")

        bridge = self._bridges[name]
        bridge.stop()
        logger.info(f"Stopped bridge: {name}")

    def pause_bridge(self, name: str) -> None:
        """Pause a specific bridge.

        Args:
            name: Bridge name

        Raises:
            KeyError: If bridge not found
        """
        if name not in self._bridges:
            raise KeyError(f"Bridge '{name}' not found")

        bridge = self._bridges[name]
        bridge.pause()
        logger.info(f"Paused bridge: {name}")

    def resume_bridge(self, name: str) -> None:
        """Resume a specific bridge.

        Args:
            name: Bridge name

        Raises:
            KeyError: If bridge not found
        """
        if name not in self._bridges:
            raise KeyError(f"Bridge '{name}' not found")

        bridge = self._bridges[name]
        bridge.resume()
        logger.info(f"Resumed bridge: {name}")

    def start_all(self) -> None:
        """Start all registered bridges."""
        logger.info(f"Starting all bridges ({len(self._bridges)} registered)")
        for name, bridge in self._bridges.items():
            try:
                bridge.start()
            except Exception as e:
                logger.error(f"Failed to start bridge '{name}': {e}")

    def stop_all(self) -> None:
        """Stop all running bridges."""
        logger.info(f"Stopping all bridges ({len(self._bridges)} registered)")
        for name, bridge in self._bridges.items():
            try:
                if bridge.status in (BridgeStatus.RUNNING, BridgeStatus.PAUSED):
                    bridge.stop()
            except Exception as e:
                logger.error(f"Failed to stop bridge '{name}': {e}")

    def get_status(self, name: str) -> BridgeStatus:
        """Get status of a specific bridge.

        Args:
            name: Bridge name

        Returns:
            Bridge status

        Raises:
            KeyError: If bridge not found
        """
        if name not in self._bridges:
            raise KeyError(f"Bridge '{name}' not found")

        return self._bridges[name].get_status()

    def get_statistics(self, name: str | None = None) -> dict[str, BridgeStats]:
        """Get statistics for bridge(s).

        Args:
            name: Bridge name (if None, returns stats for all bridges)

        Returns:
            Dictionary of bridge name to statistics

        Raises:
            KeyError: If specific bridge not found
        """
        if name:
            if name not in self._bridges:
                raise KeyError(f"Bridge '{name}' not found")
            return {name: self._bridges[name].get_statistics()}

        # Return stats for all bridges
        return {name: bridge.get_statistics() for name, bridge in self._bridges.items()}

    def wait(self, timeout: float | None = None) -> None:
        """Wait for all bridge threads to finish.

        Args:
            timeout: Maximum time to wait in seconds (None = wait forever)
        """
        for bridge in self._bridges.values():
            bridge.wait(timeout=timeout)
