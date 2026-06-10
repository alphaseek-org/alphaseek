"""Logging configuration for Alphaseek.

This module sets up comprehensive logging with:
- Console output for user-facing messages
- File output with rotation for debugging
- Configurable log levels
- Structured log formatting
"""

import logging
import logging.handlers
import sys
from pathlib import Path
from typing import Literal

# Log levels
LogLevel = Literal["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"]

# Default log format
DEFAULT_FORMAT = "%(asctime)s - %(name)s - %(levelname)s - %(message)s"
DETAILED_FORMAT = "%(asctime)s - %(name)s - %(levelname)s - [%(filename)s:%(lineno)d] - %(message)s"

# Console format for better readability
CONSOLE_FORMAT = "%(levelname)s: %(message)s"

# Default log file settings
DEFAULT_LOG_FILE = "alphaseek.log"
DEFAULT_MAX_BYTES = 10 * 1024 * 1024  # 10 MB
DEFAULT_BACKUP_COUNT = 5  # Keep 5 backup files


class AlphaseekLogger:
    """Centralized logging configuration for Alphaseek."""

    _instance = None
    _initialized = False

    def __new__(cls):
        """Singleton pattern to ensure single logger instance."""
        if cls._instance is None:
            cls._instance = super().__new__(cls)
        return cls._instance

    def __init__(self):
        """Initialize the logger (only once)."""
        if not self._initialized:
            self._log_dir: Path | None = None
            self._log_level: str = "WARNING"
            self._file_log_level: str = "DEBUG"
            self._console_handler: logging.Handler | None = None
            self._file_handler: logging.Handler | None = None
            self._initialized = True

    def setup(
        self,
        log_dir: Path | None = None,
        log_level: LogLevel = "WARNING",
        file_log_level: LogLevel = "DEBUG",
        verbose: bool = False,
        enable_file_logging: bool = True,
        max_bytes: int = DEFAULT_MAX_BYTES,
        backup_count: int = DEFAULT_BACKUP_COUNT,
    ) -> None:
        """Set up logging configuration.

        Args:
            log_dir: Directory for log files. If None, uses ~/.alphaseek/logs
            log_level: Console log level
            file_log_level: File log level (typically more verbose than console)
            verbose: If True, sets console to DEBUG level
            enable_file_logging: Enable file output
            max_bytes: Maximum size of log file before rotation
            backup_count: Number of backup files to keep
        """
        # Override log level if verbose
        if verbose:
            log_level = "DEBUG"

        self._log_level = log_level
        self._file_log_level = file_log_level

        # Determine log directory
        if log_dir is None:
            log_dir = Path.home() / ".alphaseek" / "logs"

        self._log_dir = log_dir

        # Create log directory if it doesn't exist
        if enable_file_logging:
            try:
                self._log_dir.mkdir(parents=True, exist_ok=True)
            except Exception as e:
                print(
                    f"Warning: Could not create log directory {self._log_dir}: {e}", file=sys.stderr
                )
                enable_file_logging = False

        # Get root logger
        root_logger = logging.getLogger()
        root_logger.setLevel(logging.DEBUG)  # Capture everything, handlers will filter

        # Remove existing handlers to avoid duplicates
        root_logger.handlers.clear()

        # Set up console handler
        self._setup_console_handler(log_level)

        # Set up file handler if enabled
        if enable_file_logging:
            self._setup_file_handler(file_log_level, max_bytes, backup_count)

        # Configure logger levels for different components
        # Third-party libraries: INFO and above (reduces noise)
        root_logger.setLevel(logging.INFO)

        # Alphaseek modules: DEBUG and above (detailed logging for our code)
        alphaseek_logger = logging.getLogger("alphaseek")
        alphaseek_logger.setLevel(logging.DEBUG)

        # Log startup message
        logger = logging.getLogger(__name__)
        logger.info(
            f"Alphaseek logging initialized - Console: {log_level}, File: {file_log_level if enable_file_logging else 'Disabled'}"
        )
        logger.info("Alphaseek modules: DEBUG, Third-party modules: INFO")
        if enable_file_logging and self._log_dir:
            logger.info(f"Logs directory: {self._log_dir}")

    def _setup_console_handler(self, log_level: str) -> None:
        """Set up console output handler.

        Args:
            log_level: Minimum log level for console output
        """
        console_handler = logging.StreamHandler(sys.stderr)
        console_handler.setLevel(getattr(logging, log_level))

        # Use simpler format for console
        console_formatter = logging.Formatter(CONSOLE_FORMAT)
        console_handler.setFormatter(console_formatter)

        # Add to root logger
        logging.getLogger().addHandler(console_handler)
        self._console_handler = console_handler

    def _setup_file_handler(
        self,
        log_level: str,
        max_bytes: int,
        backup_count: int,
    ) -> None:
        """Set up rotating file handler.

        Args:
            log_level: Minimum log level for file output
            max_bytes: Maximum size of log file before rotation
            backup_count: Number of backup files to keep
        """
        if not self._log_dir:
            return

        try:
            log_file = self._log_dir / DEFAULT_LOG_FILE

            # Use RotatingFileHandler for automatic log rotation
            file_handler = logging.handlers.RotatingFileHandler(
                log_file,
                maxBytes=max_bytes,
                backupCount=backup_count,
                encoding="utf-8",
            )
            file_handler.setLevel(getattr(logging, log_level))

            # Use detailed format for file logs
            file_formatter = logging.Formatter(DETAILED_FORMAT)
            file_handler.setFormatter(file_formatter)

            # Add to root logger
            logging.getLogger().addHandler(file_handler)
            self._file_handler = file_handler

        except Exception as e:
            print(f"Warning: Could not set up file logging: {e}", file=sys.stderr)

    def get_log_file_path(self) -> Path | None:
        """Get the current log file path.

        Returns:
            Path to log file, or None if file logging is disabled
        """
        if self._log_dir:
            return self._log_dir / DEFAULT_LOG_FILE
        return None

    def get_log_dir(self) -> Path | None:
        """Get the logs directory path.

        Returns:
            Path to logs directory, or None if not set
        """
        return self._log_dir

    def set_console_level(self, log_level: LogLevel) -> None:
        """Change console log level dynamically.

        Args:
            log_level: New log level
        """
        if self._console_handler:
            self._console_handler.setLevel(getattr(logging, log_level))
            self._log_level = log_level
            logger = logging.getLogger(__name__)
            logger.info(f"Console log level changed to {log_level}")

    def set_file_level(self, log_level: LogLevel) -> None:
        """Change file log level dynamically.

        Args:
            log_level: New log level
        """
        if self._file_handler:
            self._file_handler.setLevel(getattr(logging, log_level))
            self._file_log_level = log_level
            logger = logging.getLogger(__name__)
            logger.info(f"File log level changed to {log_level}")

    def cleanup_old_logs(self, days: int = 30) -> int:
        """Remove log files older than specified days.

        Args:
            days: Remove logs older than this many days

        Returns:
            Number of files removed
        """
        if not self._log_dir or not self._log_dir.exists():
            return 0

        from datetime import datetime, timedelta

        cutoff = datetime.now() - timedelta(days=days)
        cutoff_timestamp = cutoff.timestamp()

        removed = 0
        try:
            for log_file in self._log_dir.glob("*.log*"):
                if log_file.is_file():
                    file_mtime = log_file.stat().st_mtime
                    if file_mtime < cutoff_timestamp:
                        log_file.unlink()
                        removed += 1
        except Exception as e:
            logger = logging.getLogger(__name__)
            logger.warning(f"Error cleaning up old logs: {e}")

        return removed


# Singleton instance
_alphaseek_logger = AlphaseekLogger()


def setup_logging(
    log_dir: Path | None = None,
    log_level: LogLevel = "WARNING",
    file_log_level: LogLevel = "DEBUG",
    verbose: bool = False,
    enable_file_logging: bool = True,
    max_bytes: int = DEFAULT_MAX_BYTES,
    backup_count: int = DEFAULT_BACKUP_COUNT,
) -> None:
    """Set up logging for Alphaseek.

    This is the main entry point for configuring logging.

    Args:
        log_dir: Directory for log files. If None, uses ~/.alphaseek/logs
        log_level: Console log level (default: WARNING)
        file_log_level: File log level (default: DEBUG)
        verbose: If True, sets console to DEBUG level
        enable_file_logging: Enable file output (default: True)
        max_bytes: Maximum size of log file before rotation (default: 10MB)
        backup_count: Number of backup files to keep (default: 5)

    Example:
        >>> from alphaseek.logging_config import setup_logging
        >>> setup_logging(verbose=True, enable_file_logging=True)
    """
    _alphaseek_logger.setup(
        log_dir=log_dir,
        log_level=log_level,
        file_log_level=file_log_level,
        verbose=verbose,
        enable_file_logging=enable_file_logging,
        max_bytes=max_bytes,
        backup_count=backup_count,
    )


def get_log_file_path() -> Path | None:
    """Get the current log file path.

    Returns:
        Path to log file, or None if file logging is disabled
    """
    return _alphaseek_logger.get_log_file_path()


def get_log_dir() -> Path | None:
    """Get the logs directory path.

    Returns:
        Path to logs directory, or None if not set
    """
    return _alphaseek_logger.get_log_dir()


def set_console_level(log_level: LogLevel) -> None:
    """Change console log level dynamically.

    Args:
        log_level: New log level
    """
    _alphaseek_logger.set_console_level(log_level)


def set_file_level(log_level: LogLevel) -> None:
    """Change file log level dynamically.

    Args:
        log_level: New log level
    """
    _alphaseek_logger.set_file_level(log_level)


def cleanup_old_logs(days: int = 30) -> int:
    """Remove log files older than specified days.

    Args:
        days: Remove logs older than this many days

    Returns:
        Number of files removed
    """
    return _alphaseek_logger.cleanup_old_logs(days)
