"""Abstract base class for all bridge implementations."""

import logging
import threading
import time
from abc import ABC, abstractmethod
from datetime import UTC, datetime
from pathlib import Path

from alphaseek.bridges.models import BridgeStats, BridgeStatus
from alphaseek.bridges.state import BridgeState, StateStore

# Use Alphaseek's logging system
logger = logging.getLogger("alphaseek.bridges.base")


class BaseBridge(ABC):
    """Abstract base class for all bridge implementations.

    Provides common lifecycle management, state persistence, and monitoring loop
    infrastructure that concrete bridge implementations can extend.
    """

    def __init__(self, name: str, bridge_type: str, data_dir: Path, check_interval: int = 300):
        self.name = name
        self.bridge_type = bridge_type
        self.check_interval = check_interval

        self.logger = logging.getLogger(f"alphaseek.bridges.{bridge_type}.{name}")

        # State management
        self.state_store = StateStore(data_dir)
        self._state: BridgeState | None = None

        # Runtime state
        self._status = BridgeStatus.STOPPED
        self._thread: threading.Thread | None = None
        self._stop_event = threading.Event()
        self._pause_event = threading.Event()
        self._start_time: datetime | None = None

        # Statistics
        self.stats = BridgeStats()

    @property
    def status(self) -> BridgeStatus:
        """Get current bridge status."""
        return self._status

    def start(self) -> None:
        """Start bridge monitoring in background thread."""
        if self._status in (BridgeStatus.RUNNING, BridgeStatus.STARTING):
            self.logger.warning("Bridge is already running")
            return

        self.logger.info("Starting bridge")
        self._status = BridgeStatus.STARTING

        # Reset stop/pause events
        self._stop_event.clear()
        self._pause_event.clear()

        # Start monitoring thread
        self._thread = threading.Thread(target=self._monitoring_loop, daemon=True)
        self._start_time = datetime.now(UTC)
        self._thread.start()

        self._status = BridgeStatus.RUNNING
        self.logger.info("Bridge started")

    def stop(self) -> None:
        """Stop bridge monitoring."""
        if self._status == BridgeStatus.STOPPED:
            self.logger.warning("Bridge is already stopped")
            return

        self.logger.info("Stopping bridge")
        self._status = BridgeStatus.STOPPING

        # Signal thread to stop
        self._stop_event.set()

        # Wait for thread to finish (with timeout)
        if self._thread and self._thread.is_alive():
            self._thread.join(timeout=30)

        self._status = BridgeStatus.STOPPED
        self.logger.info("Bridge stopped")

    def pause(self) -> None:
        """Pause bridge monitoring."""
        if self._status != BridgeStatus.RUNNING:
            self.logger.warning("Bridge is not running, cannot pause")
            return

        self.logger.info("Pausing bridge")
        self._pause_event.set()
        self._status = BridgeStatus.PAUSED

    def resume(self) -> None:
        """Resume bridge monitoring."""
        if self._status != BridgeStatus.PAUSED:
            self.logger.warning("Bridge is not paused, cannot resume")
            return

        self.logger.info("Resuming bridge")
        self._pause_event.clear()
        self._status = BridgeStatus.RUNNING

    def _monitoring_loop(self) -> None:
        """Main monitoring loop (runs in background thread)."""
        self.logger.info("Monitoring loop started")

        while not self._stop_event.is_set():
            # Check if paused
            if self._pause_event.is_set():
                self.logger.debug("Bridge is paused")
                time.sleep(5)  # Check every 5 seconds if still paused
                continue

            try:
                # Run single monitoring cycle
                self.logger.debug("Running monitoring cycle")
                self.check()

                # Update statistics
                self.stats.last_check = datetime.now(UTC)
                if self._start_time:
                    self.stats.uptime_seconds = (
                        datetime.now(UTC) - self._start_time
                    ).total_seconds()

            except Exception as e:
                self.logger.error(f"Error in monitoring cycle: {e}", exc_info=True)
                self.stats.errors += 1
                self._status = BridgeStatus.ERROR

            # Wait for next cycle (or until stop event)
            self._stop_event.wait(timeout=self.check_interval)

        self.logger.info("Monitoring loop stopped")

    @abstractmethod
    def check(self) -> None:
        """Run single monitoring cycle.

        Concrete implementations must override this method to implement
        their specific monitoring logic (e.g., fetch GitHub issues, etc.).

        Raises:
            Exception: If monitoring cycle fails
        """

    def get_response_format_prompt(self) -> str | None:
        """Get response format instructions for this bridge.

        Override this method to provide platform-specific formatting instructions
        that will be appended to the system prompt. The LLM will use these
        instructions to format its responses appropriately for the target platform.

        Returns:
            Format instructions string, or None if no special formatting needed
        """
        return None

    def get_status(self) -> BridgeStatus:
        """Get current operational status.

        Returns:
            Current bridge status
        """
        return self._status

    def get_statistics(self) -> BridgeStats:
        """Get operational statistics.

        Returns:
            Current statistics
        """
        return self.stats

    def save_state(self, state: BridgeState) -> None:
        """Save bridge state to disk.

        Args:
            state: Bridge state to save
        """
        try:
            self.state_store.save_state(state)
            self._state = state
        except Exception as e:
            self.logger.error(f"Failed to save state: {e}", exc_info=True)
            raise

    def load_state(self) -> BridgeState:
        """Load bridge state from disk.

        Returns:
            Loaded or new bridge state
        """
        if self._state is None:
            self._state = self.state_store.load_state(self.name, self.bridge_type)
        return self._state

    def wait(self, timeout: float | None = None) -> None:
        """Wait for bridge thread to finish.

        Args:
            timeout: Maximum time to wait in seconds (None = wait forever)
        """
        if self._thread and self._thread.is_alive():
            self._thread.join(timeout=timeout)
