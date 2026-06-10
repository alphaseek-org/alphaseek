# Pytest Setup for Alphaseek

## Overview

Alphaseek now uses pytest as the test framework, providing powerful testing capabilities with minimal boilerplate.

## What Changed

### Before (Manual Testing)
```python
if __name__ == "__main__":
    test_config_save_with_api_key()
    print("[PASS] test_config_save_with_api_key")
    # ... more manual test calls
```

### After (Pytest)
```python
import pytest

def test_config_save_with_api_key():
    """Test that API key is saved to config file when set."""
    # Test code here
    assert result == expected

# Pytest discovers and runs automatically
```

## Installation

Pytest is installed as a development dependency:

```bash
uv add --dev pytest pytest-cov
```

Or sync existing dependencies:

```bash
uv sync
```

## Configuration

### pyproject.toml

```toml
[dependency-groups]
dev = [
    "pytest>=9.0.0",
    "pytest-cov>=7.0.0",
]

[tool.pytest.ini_options]
testpaths = ["tests"]
python_files = ["test_*.py"]
python_classes = ["Test*"]
python_functions = ["test_*"]
addopts = [
    "-v",
    "--strict-markers",
    "--tb=short",
]
markers = [
    "integration: marks tests as integration tests (may require API keys)",
    "unit: marks tests as unit tests (no external dependencies)",
]

[tool.coverage.run]
source = ["alphaseek"]
omit = ["tests/*", "examples/*"]
```

## Running Tests

### Basic Commands

```bash
# Run all tests
uv run pytest

# Verbose output
uv run pytest -v

# Show print statements
uv run pytest -s

# Stop on first failure
uv run pytest -x

# Run last failed tests
uv run pytest --lf
```

### Coverage

```bash
# Terminal coverage report
uv run pytest --cov=alphaseek

# HTML coverage report
uv run pytest --cov=alphaseek --cov-report=html
# Open htmlcov/index.html in browser

# Coverage with missing lines
uv run pytest --cov=alphaseek --cov-report=term-missing
```

### Selective Testing

```bash
# Run specific file
uv run pytest tests/test_config_save.py

# Run specific test
uv run pytest tests/test_config_save.py::test_config_save_with_api_key

# Run tests matching pattern
uv run pytest -k "config"
uv run pytest -k "save or load"

# Run marked tests
uv run pytest -m unit        # Only unit tests
uv run pytest -m integration # Only integration tests
```

## Test Structure

### Current Tests

```
tests/
├── README.md                  # Testing documentation
├── __init__.py               # Package initialization
├── test_models.py            # Data model tests (8 tests)
└── test_config_save.py       # Config persistence tests (4 tests)
```

### Test Statistics

| Metric | Value |
|--------|-------|
| Total Tests | 12 |
| Passing | 12 ✅ |
| Coverage | 31% |
| Modules Tested | 2/14 |

### Coverage by Module

| Module | Statements | Coverage |
|--------|------------|----------|
| `__init__.py` | 7 | 100% ✅ |
| `models.py` | 85 | 98% ✅ |
| `config.py` | 173 | 64% 🟡 |
| `providers/__init__.py` | 7 | 100% ✅ |
| `agent.py` | 50 | 28% 🔴 |
| `cli.py` | 321 | 0% 🔴 |
| `session.py` | 99 | 23% 🔴 |
| `storage.py` | 140 | 23% 🔴 |
| Providers | 279 | 25% 🔴 |

## Writing Tests

### Basic Test

```python
def test_something():
    """Test description - shown in verbose output."""
    result = function_to_test()
    assert result == expected_value
```

### Test with Fixtures

```python
import pytest

@pytest.fixture
def sample_config():
    """Create a test configuration."""
    config = Config()
    config.provider = "openai"
    return config

def test_with_fixture(sample_config):
    """Test using fixture."""
    assert sample_config.provider == "openai"
```

### Parametrized Tests

```python
@pytest.mark.parametrize("provider,expected_model", [
    ("openai", "gpt-4"),
    ("kimi", "moonshot-v1-8k"),
    ("deepseek", "deepseek-chat"),
])
def test_default_models(provider, expected_model):
    """Test default models for each provider."""
    models = get_default_models(provider)
    assert expected_model in models
```

### Temporary Files

```python
import tempfile
from pathlib import Path

def test_file_operation():
    """Test file operations with temporary directory."""
    with tempfile.TemporaryDirectory() as tmpdir:
        test_file = Path(tmpdir) / "test.txt"
        test_file.write_text("content")
        assert test_file.read_text() == "content"
```

## Benefits of Pytest

### 1. Auto-Discovery
Pytest automatically finds and runs tests - no manual registration needed.

### 2. Rich Assertions
```python
# Before: Manual assertion
if result != expected:
    print(f"FAILED: expected {expected}, got {result}")

# After: Pytest shows detailed diff
assert result == expected
```

### 3. Fixtures
Reusable setup code:
```python
@pytest.fixture
def config_file(tmp_path):
    """Create a temporary config file."""
    config = tmp_path / "config.toml"
    config.write_text("[agent]\nprovider = 'openai'")
    return config
```

### 4. Parametrization
Test multiple cases without duplication:
```python
@pytest.mark.parametrize("input,expected", [
    (1, 2),
    (2, 4),
    (3, 6),
])
def test_double(input, expected):
    assert double(input) == expected
```

### 5. Markers
Categorize and selectively run tests:
```python
@pytest.mark.unit
def test_fast(): pass

@pytest.mark.integration
@pytest.mark.slow
def test_with_api(): pass
```

### 6. Coverage Integration
See which code is tested:
```bash
uv run pytest --cov=alphaseek --cov-report=html
```

## Future Test Plans

### High Priority
- [ ] `test_session_manager.py` - Session CRUD operations
- [ ] `test_storage.py` - Storage backend
- [ ] `test_providers.py` - Provider implementations

### Medium Priority
- [ ] `test_agent_manager.py` - Agent/provider interaction
- [ ] `test_cli_commands.py` - CLI command parsing
- [ ] `test_config_priority.py` - Config priority (file/env/keyring)

### Low Priority (Integration)
- [ ] `test_integration_setup.py` - Full setup flow
- [ ] `test_integration_chat.py` - End-to-end chat (requires API)
- [ ] `test_integration_providers.py` - Real provider calls (requires API)

## Best Practices

1. **One test per function**: Keep tests focused
2. **Descriptive names**: `test_config_saves_api_key` not `test1`
3. **Docstrings**: Explain what's being tested
4. **Arrange-Act-Assert**: Structure tests clearly
5. **Don't test implementation**: Test behavior, not internals
6. **Mock external calls**: Use mocks for API calls in unit tests
7. **Clean up**: Use context managers or fixtures

## Resources

- **Pytest Docs**: https://docs.pytest.org/
- **Pytest-cov Docs**: https://pytest-cov.readthedocs.io/
- **Test Guide**: See `tests/README.md`

## Migration Checklist

- [x] Add pytest to dependencies
- [x] Configure pytest in pyproject.toml
- [x] Update test files to use pytest
- [x] Remove manual test runners
- [x] Add pytest documentation
- [x] Run all tests with pytest
- [ ] Add more test coverage (target: 80%)
- [ ] Add integration tests
- [ ] Set up CI/CD with pytest

---

**Status**: ✅ Pytest Setup Complete  
**Tests**: 12/12 passing  
**Coverage**: 31% (target: 80%)  
**Date**: February 1, 2026
