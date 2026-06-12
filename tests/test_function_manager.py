"""Tests for FunctionManager."""

import logging

import pytest

from alphaseek.config import Config
from alphaseek.functions.manager import FunctionManager
from alphaseek.models import AgentSessionContext


def _create_context(config: Config | None = None) -> AgentSessionContext:
    """Helper to create AgentSessionContext for tests."""
    if config is None:
        config = Config()
    return AgentSessionContext(config=config)


async def test_function_manager_init():
    """Test FunctionManager initialization."""
    manager = FunctionManager(_create_context())

    # Should have initialized with built-in functions
    assert manager.has_function("read_file")
    assert manager.has_function("read_dir")
    assert manager.has_function("write_file")
    assert len(manager.list_functions()) >= 3


async def test_function_manager_init_read_only():
    """Test FunctionManager with read-only filesystem."""
    config = Config()
    config.filesystem_read_only = True
    manager = FunctionManager(_create_context(config))

    # Should have read_file and read_dir but not write_file
    assert manager.has_function("read_file")
    assert manager.has_function("read_dir")
    assert not manager.has_function("write_file")


async def test_register_function():
    """Test registering a custom function."""
    config = Config()
    manager = FunctionManager(_create_context(config))

    async def custom_func(config, arg1: str) -> dict:
        return {"success": True, "result": arg1}

    manager.register(
        name="custom",
        description="A custom function",
        parameters={
            "type": "object",
            "properties": {
                "arg1": {"type": "string"},
            },
            "required": ["arg1"],
        },
        implementation=custom_func,
    )

    assert manager.has_function("custom")
    assert "custom" in manager.list_functions()


async def test_register_duplicate_function():
    """Test that registering duplicate function raises error."""
    config = Config()
    manager = FunctionManager(_create_context(config))

    async def func1(config):
        return {"success": True}

    manager.register("test", "Test function", {}, func1)

    # Registering same name should raise error
    with pytest.raises(ValueError, match="already registered"):
        manager.register("test", "Another test", {}, func1)


async def test_get_schemas():
    """Test getting function schemas."""
    manager = FunctionManager(_create_context())

    schemas = manager.get_schemas()

    # Should return list of schemas
    assert isinstance(schemas, list)
    assert len(schemas) >= 3

    # Check schema structure
    read_schema = next(s for s in schemas if s["name"] == "read_file")
    assert "name" in read_schema
    assert "description" in read_schema
    assert "parameters" in read_schema
    assert read_schema["parameters"]["type"] == "object"
    assert "properties" in read_schema["parameters"]


async def test_execute_function():
    """Test executing a function."""
    config = Config()
    manager = FunctionManager(_create_context(config))

    async def test_func(config, value: str) -> dict:
        return {
            "success": True,
            "echo": value,
        }

    manager.register(
        "echo",
        "Echo function",
        {"type": "object", "properties": {"value": {"type": "string"}}},
        test_func,
    )

    result = await manager.execute("echo", {"value": "hello"})

    assert result["success"] is True
    assert result["echo"] == "hello"


async def test_execute_function_truncates_large_result_debug_log(caplog):
    """Test that debug logs truncate large function results without changing returns."""
    config = Config()
    manager = FunctionManager(_create_context(config))
    large_content = ("x" * 2500) + "SECRET_TAIL"

    async def test_func(config) -> dict:
        return {
            "success": True,
            "content": large_content,
        }

    manager.register("large_result", "Large result", {}, test_func)

    caplog.set_level(logging.DEBUG, logger="alphaseek.functions.manager")
    result = await manager.execute("large_result", {})

    assert result["success"] is True
    assert result["content"].endswith("SECRET_TAIL")

    result_logs = [
        record.getMessage()
        for record in caplog.records
        if "[FUNCTION-MANAGER] Result:" in record.getMessage()
    ]
    assert result_logs
    assert "SECRET_TAIL" not in result_logs[-1]
    assert "[truncated " in result_logs[-1]


async def test_execute_nonexistent_function():
    """Test executing nonexistent function returns error."""
    config = Config()
    manager = FunctionManager(_create_context(config))

    result = await manager.execute("nonexistent", {})

    assert result["success"] is False
    assert "not found" in result["error"].lower()


async def test_execute_function_with_exception():
    """Test that function exceptions are caught and returned as errors."""
    config = Config()
    manager = FunctionManager(_create_context(config))

    async def failing_func(config):
        raise RuntimeError("Test error")

    manager.register("fail", "Failing function", {}, failing_func)

    result = await manager.execute("fail", {})

    assert result["success"] is False
    assert "error" in result
    assert "Test error" in result["error"]


async def test_execute_function_missing_required_argument():
    """Test that missing required arguments produce clear error messages."""
    config = Config()
    manager = FunctionManager(_create_context(config))

    async def func_with_required(config, required_arg: str, optional_arg: str = "default") -> dict:
        return {"success": True, "value": required_arg}

    manager.register(
        "test_func",
        "Test function with required argument",
        {
            "type": "object",
            "properties": {
                "required_arg": {"type": "string", "description": "A required argument"},
                "optional_arg": {"type": "string", "description": "An optional argument"},
            },
            "required": ["required_arg"],
        },
        func_with_required,
    )

    # Call without required argument
    result = await manager.execute("test_func", {})

    assert result["success"] is False
    assert "missing" in result["error"].lower()
    assert "required_arg" in result["error"]


async def test_list_functions():
    """Test listing all functions."""
    manager = FunctionManager(_create_context())

    functions = manager.list_functions()

    assert isinstance(functions, list)
    assert "read_file" in functions
    assert "read_dir" in functions
    assert "write_file" in functions


async def test_has_function():
    """Test checking if function exists."""
    manager = FunctionManager(_create_context())

    assert manager.has_function("read_file") is True
    assert manager.has_function("read_dir") is True
    assert manager.has_function("nonexistent") is False


async def test_get_function_info():
    """Test getting function information."""
    manager = FunctionManager(_create_context())

    info = manager.get_function_info("read_file")

    assert info is not None
    assert info["name"] == "read_file"
    assert "description" in info
    assert "parameters" in info

    # Nonexistent function should return None
    assert manager.get_function_info("nonexistent") is None
