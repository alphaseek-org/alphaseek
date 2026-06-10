# Alphaseek Tests

Test suite for Alphaseek using pytest.

## Running Tests

### Run all tests
```bash
uv run pytest
```

### Run with verbose output
```bash
uv run pytest -v
```

### Run with coverage
```bash
uv run pytest --cov=alphaseek --cov-report=html
```

### Run specific test file
```bash
uv run pytest tests/test_config_save.py
```

### Run specific test function
```bash
uv run pytest tests/test_config_save.py::test_config_save_with_api_key
```

### Run tests matching a pattern
```bash
uv run pytest -k "config"
```

### Run only unit tests (no external dependencies)
```bash
uv run pytest -m unit
```

## Test Structure

```
tests/
├── README.md                  # This file
├── __init__.py               # Test package initialization
├── test_models.py            # Data model tests
├── test_config_save.py       # Configuration save/load tests
└── conftest.py               # Shared fixtures (future)
```

## Test Categories

### Unit Tests
- `test_models.py` - Data models (Message, Session, SessionMetadata)
- `test_config_save.py` - Configuration persistence

### Future Tests
- `test_session_manager.py` - Session management
- `test_agent_manager.py` - Agent/provider interaction
- `test_providers.py` - Provider implementations
- `test_cli.py` - CLI commands
- `test_integration.py` - End-to-end workflows (requires API keys)

## Writing Tests

### Basic Test
```python
def test_something():
    """Test description."""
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

### Test with Temporary Files
```python
import tempfile
from pathlib import Path

def test_file_operation():
    """Test file operations."""
    with tempfile.TemporaryDirectory() as tmpdir:
        test_file = Path(tmpdir) / "test.txt"
        test_file.write_text("content")
        assert test_file.read_text() == "content"
```

### Parametrized Tests
```python
import pytest

@pytest.mark.parametrize("provider,expected", [
    ("openai", "OpenAI"),
    ("kimi", "Kimi"),
])
def test_providers(provider, expected):
    """Test multiple providers."""
    result = format_provider_name(provider)
    assert result == expected
```

## Test Markers

Mark tests for selective running:

```python
import pytest

@pytest.mark.unit
def test_unit_test():
    """This is a unit test."""
    pass

@pytest.mark.integration
def test_integration_test():
    """This requires external resources."""
    pass
```

Run marked tests:
```bash
uv run pytest -m unit        # Only unit tests
uv run pytest -m integration # Only integration tests
```

## Coverage

Generate coverage report:
```bash
# Terminal report
uv run pytest --cov=alphaseek --cov-report=term

# HTML report
uv run pytest --cov=alphaseek --cov-report=html
# Open htmlcov/index.html in browser

# Both
uv run pytest --cov=alphaseek --cov-report=term --cov-report=html
```

## Best Practices

1. **Test Names**: Use descriptive names starting with `test_`
2. **Docstrings**: Add docstrings explaining what the test validates
3. **Arrange-Act-Assert**: Structure tests clearly
   ```python
   def test_example():
       # Arrange: Set up test data
       config = Config()
       
       # Act: Execute the operation
       result = config.save()
       
       # Assert: Verify the result
       assert result == True
   ```
4. **One assertion per test**: Keep tests focused
5. **Clean up**: Use context managers or fixtures for cleanup
6. **Mock external calls**: Don't call real APIs in unit tests

## Continuous Integration

Tests run automatically on:
- Pull requests
- Commits to main branch
- Release tags

Example GitHub Actions workflow:
```yaml
- name: Run tests
  run: |
    uv sync --dev
    uv run pytest --cov=alphaseek --cov-report=xml
```

## Troubleshooting

### Tests fail to import alphaseek
```bash
# Install in development mode
uv sync
```

### Coverage not working
```bash
# Ensure pytest-cov is installed
uv add --dev pytest-cov
```

### Tests hang or timeout
- Check for infinite loops
- Use pytest timeout plugin: `pytest-timeout`

### Windows-specific issues
- Use `Path` objects instead of string paths
- Be aware of line ending differences (CRLF vs LF)

## Resources

- [pytest documentation](https://docs.pytest.org/)
- [pytest-cov documentation](https://pytest-cov.readthedocs.io/)
- [Testing best practices](https://docs.pytest.org/en/stable/goodpractices.html)

---

**Current Status**: ✅ 12 tests, all passing  
**Coverage**: Run `uv run pytest --cov` to see current coverage
