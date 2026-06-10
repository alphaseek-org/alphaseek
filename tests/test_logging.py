"""Tests for logging configuration."""

import logging
import shutil
import tempfile
from pathlib import Path

import pytest

from alphaseek.logging_config import (
    DEFAULT_BACKUP_COUNT,
    DEFAULT_MAX_BYTES,
    AlphaseekLogger,
    cleanup_old_logs,
    get_log_dir,
    get_log_file_path,
    setup_logging,
)


class TestSetupLogging:
    """Test setup_logging function."""

    @pytest.fixture(autouse=True)
    def reset_logging(self):
        """Reset logging configuration between tests."""
        # Clear all handlers from root logger
        root_logger = logging.getLogger()
        for handler in root_logger.handlers[:]:
            root_logger.removeHandler(handler)
            handler.close()
        yield
        # Cleanup after test
        for handler in root_logger.handlers[:]:
            root_logger.removeHandler(handler)
            handler.close()

    @pytest.fixture
    def temp_log_dir(self):
        """Create a temporary directory for log files."""
        temp_dir = Path(tempfile.mkdtemp())
        yield temp_dir
        # Cleanup - close all handlers before removing directory (Windows file locking)
        root_logger = logging.getLogger()
        for handler in root_logger.handlers[:]:
            root_logger.removeHandler(handler)
            handler.close()
        if temp_dir.exists():
            shutil.rmtree(temp_dir, ignore_errors=True)

    def test_setup_logging_with_defaults(self, temp_log_dir):
        """Test setup_logging with default parameters."""
        setup_logging(log_dir=temp_log_dir)

        root_logger = logging.getLogger()
        # Root logger should be set to capture all levels
        assert root_logger.level <= logging.INFO
        # Should have console and file handlers
        assert len(root_logger.handlers) >= 1

    def test_setup_logging_with_verbose(self, temp_log_dir):
        """Test setup_logging with verbose=True."""
        setup_logging(log_dir=temp_log_dir, verbose=True)

        # Find console handler
        root_logger = logging.getLogger()
        console_handlers = [
            h
            for h in root_logger.handlers
            if isinstance(h, logging.StreamHandler) and not isinstance(h, logging.FileHandler)
        ]
        assert len(console_handlers) >= 1
        # Console handler should be at DEBUG level when verbose
        assert any(h.level == logging.DEBUG for h in console_handlers)

    def test_setup_logging_creates_log_dir(self, temp_log_dir):
        """Test that setup_logging creates log directory."""
        log_dir = temp_log_dir / "logs"
        assert not log_dir.exists()

        setup_logging(log_dir=log_dir)

        assert log_dir.exists()
        assert log_dir.is_dir()

    def test_setup_logging_disables_file_logging(self, temp_log_dir):
        """Test setup_logging with enable_file_logging=False."""
        setup_logging(log_dir=temp_log_dir, enable_file_logging=False)

        root_logger = logging.getLogger()
        file_handlers = [h for h in root_logger.handlers if isinstance(h, logging.FileHandler)]
        # Should not have file handlers
        assert len(file_handlers) == 0

    def test_setup_logging_custom_log_levels(self, temp_log_dir):
        """Test setup_logging with custom log levels."""
        setup_logging(
            log_dir=temp_log_dir,
            log_level="ERROR",
            file_log_level="WARNING",
        )

        # Just verify it doesn't crash
        assert True

    def test_setup_logging_custom_rotation_settings(self, temp_log_dir):
        """Test setup_logging with custom rotation settings."""
        setup_logging(
            log_dir=temp_log_dir,
            max_bytes=1024 * 1024,  # 1 MB
            backup_count=3,
        )

        # Just verify it doesn't crash
        assert True


class TestAlphaseekLogger:
    """Test AlphaseekLogger class."""

    @pytest.fixture(autouse=True)
    def reset_logger(self):
        """Reset logger between tests."""
        # Reset singleton
        AlphaseekLogger._instance = None
        AlphaseekLogger._initialized = False
        yield
        # Cleanup
        AlphaseekLogger._instance = None
        AlphaseekLogger._initialized = False

    @pytest.fixture
    def temp_log_dir(self):
        """Create a temporary directory for log files."""
        temp_dir = Path(tempfile.mkdtemp())
        yield temp_dir
        # Cleanup - close all handlers before removing directory (Windows file locking)
        root_logger = logging.getLogger()
        for handler in root_logger.handlers[:]:
            root_logger.removeHandler(handler)
            handler.close()
        if temp_dir.exists():
            shutil.rmtree(temp_dir, ignore_errors=True)

    def test_singleton_pattern(self):
        """Test that AlphaseekLogger is a singleton."""
        logger1 = AlphaseekLogger()
        logger2 = AlphaseekLogger()

        assert logger1 is logger2

    def test_init_only_once(self):
        """Test that initialization only happens once."""
        logger = AlphaseekLogger()

        logger._log_level = "DEBUG"

        # Creating another instance should return the same instance
        logger2 = AlphaseekLogger()
        assert logger2._log_level == "DEBUG"  # Should keep modified value

    def test_setup(self, temp_log_dir):
        """Test AlphaseekLogger setup method."""
        logger = AlphaseekLogger()
        logger.setup(log_dir=temp_log_dir, log_level="INFO")

        assert logger._log_level == "INFO"
        assert logger._log_dir == temp_log_dir

    def test_setup_with_verbose(self, temp_log_dir):
        """Test setup with verbose flag."""
        logger = AlphaseekLogger()
        logger.setup(log_dir=temp_log_dir, verbose=True)

        assert logger._log_level == "DEBUG"

    def test_get_log_dir(self, temp_log_dir):
        """Test get_log_dir method."""
        logger = AlphaseekLogger()
        logger.setup(log_dir=temp_log_dir)

        assert logger.get_log_dir() == temp_log_dir

    def test_get_log_file_path(self, temp_log_dir):
        """Test get_log_file_path method."""
        logger = AlphaseekLogger()
        logger.setup(log_dir=temp_log_dir)

        log_file = logger.get_log_file_path()
        assert log_file.parent == temp_log_dir
        assert log_file.name == "alphaseek.log"

    def test_set_console_level(self, temp_log_dir):
        """Test set_console_level method."""
        logger = AlphaseekLogger()
        logger.setup(log_dir=temp_log_dir)

        # Should not raise an error
        logger.set_console_level("ERROR")
        assert True

    def test_set_file_level(self, temp_log_dir):
        """Test set_file_level method."""
        logger = AlphaseekLogger()
        logger.setup(log_dir=temp_log_dir)

        # Should not raise an error
        logger.set_file_level("WARNING")
        assert True


class TestModuleFunctions:
    """Test module-level functions."""

    @pytest.fixture(autouse=True)
    def reset_logging(self):
        """Reset logging configuration between tests."""
        root_logger = logging.getLogger()
        for handler in root_logger.handlers[:]:
            root_logger.removeHandler(handler)
            handler.close()
        # Reset singleton
        AlphaseekLogger._instance = None
        AlphaseekLogger._initialized = False
        yield
        for handler in root_logger.handlers[:]:
            root_logger.removeHandler(handler)
            handler.close()
        AlphaseekLogger._instance = None
        AlphaseekLogger._initialized = False

    @pytest.fixture
    def temp_log_dir(self):
        """Create a temporary directory for log files."""
        temp_dir = Path(tempfile.mkdtemp())
        yield temp_dir
        # Cleanup - close all handlers before removing directory (Windows file locking)
        root_logger = logging.getLogger()
        for handler in root_logger.handlers[:]:
            root_logger.removeHandler(handler)
            handler.close()
        AlphaseekLogger._instance = None
        AlphaseekLogger._initialized = False
        if temp_dir.exists():
            shutil.rmtree(temp_dir, ignore_errors=True)

    def test_get_log_file_path(self, temp_log_dir):
        """Test get_log_file_path function."""
        setup_logging(log_dir=temp_log_dir)
        result = get_log_file_path()

        assert result is not None
        assert "alphaseek.log" in str(result)

    def test_get_log_dir(self, temp_log_dir):
        """Test get_log_dir function."""
        setup_logging(log_dir=temp_log_dir)
        result = get_log_dir()

        assert result == temp_log_dir

    def test_cleanup_old_logs_basic(self, temp_log_dir):
        """Test cleanup_old_logs function."""
        setup_logging(log_dir=temp_log_dir)

        # Just test that it doesn't crash
        result = cleanup_old_logs(days=30)
        assert isinstance(result, int)
        assert result >= 0


class TestConstants:
    """Test module constants."""

    def test_default_constants(self):
        """Test that default constants are defined."""
        assert DEFAULT_MAX_BYTES == 10 * 1024 * 1024
        assert DEFAULT_BACKUP_COUNT == 5
