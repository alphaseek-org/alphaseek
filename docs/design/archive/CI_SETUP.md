# GitHub Actions CI Setup

This document describes the GitHub Actions CI setup for Alphaseek.

## Workflow File

Location: `.github/workflows/test.yml`

## CI Pipeline

The CI pipeline runs on every push and pull request to `main` and `develop` branches.

### Test Matrix

- **Operating Systems**: Ubuntu Latest, macOS Latest
- **Python Version**: 3.13

### Pipeline Steps

1. **Checkout Code**
   - Uses: `actions/checkout@v4`

2. **Set up Python**
   - Uses: `actions/setup-python@v5`
   - Python version: 3.13

3. **Install uv**
   - Uses: `astral-sh/setup-uv@v5`
   - Fast Python package installer

4. **Install Dependencies**
   - Command: `make install`
   - Installs all project dependencies

5. **Check Code Formatting**
   - Command: `make format-check`
   - Verifies code follows formatting standards
   - Fails if any files need formatting

6. **Lint Code**
   - Command: `make lint`
   - Checks for code quality issues
   - Fails on any linting errors

7. **Run Tests with Coverage**
   - Command: `make test-cov`
   - Runs all 171 tests
   - Generates coverage reports in multiple formats

8. **Check Coverage Threshold**
   - Command: `make coverage-check`
   - Ensures minimum 50% code coverage
   - Fails if coverage drops below threshold

9. **Upload Coverage to Codecov** (Ubuntu only)
   - Uses: `codecov/codecov-action@v4`
   - Uploads coverage data to Codecov
   - Only runs on Ubuntu with Python 3.13

10. **Upload Coverage Artifacts** (Ubuntu only)
    - Uses: `actions/upload-artifact@v4`
    - Uploads HTML coverage report
    - Accessible from GitHub Actions UI

## Coverage Configuration

Configured in `pyproject.toml`:

```toml
[tool.coverage.run]
source = ["alphaseek"]
omit = [
    "tests/*",
    "examples/*",
    "alphaseek/cli.py",
    "alphaseek/setup_cli.py",
]
```

### Excluded from Coverage

- `alphaseek/cli.py` - Command-line interface (UI code)
- `alphaseek/setup_cli.py` - Setup wizard (interactive prompts)
- These are excluded because UI code is difficult to unit test

### Coverage Targets

- **Minimum**: 50% (enforced by CI)
- **Current**: 51% (excluding UI code)
- **Core Modules**: 70-98% coverage

## Local Development

### Run CI Checks Locally

CI uses make commands, so you can run the exact same checks locally:

```bash
# Install dependencies (same as CI)
make install

# Check code formatting (same as CI)
make format-check

# Lint code (same as CI)
make lint

# Run tests with coverage (same as CI)
make test-cov

# Check coverage threshold (same as CI)
make coverage-check

# Run all checks together
make check
```

### Development Commands

For local development, you can also use:

```bash
# Format code (auto-fix)
make format

# Run tests without coverage
make test

# Run all checks and format
make all
```

## Badges

The README includes CI status badges:

- **Tests Badge**: Shows passing/failing status
- **Codecov Badge**: Shows coverage percentage

```markdown
[![Tests](https://github.com/xflops-io/alphaseek/actions/workflows/test.yml/badge.svg)](https://github.com/xflops-io/alphaseek/actions/workflows/test.yml)
[![codecov](https://codecov.io/gh/xflops-io/alphaseek/branch/main/graph/badge.svg)](https://codecov.io/gh/xflops-io/alphaseek)
```

## Troubleshooting

### CI Failing on Formatting

If CI fails on formatting check:

```bash
# Fix formatting locally
make format

# Or manually
uv run ruff format alphaseek/ tests/ examples/
```

### CI Failing on Linting

If CI fails on linting:

```bash
# Check issues
make lint

# Auto-fix where possible
uv run ruff check --fix alphaseek/ tests/ examples/
```

### CI Failing on Tests

If CI fails on tests:

```bash
# Run tests locally
make test

# Run with verbose output
uv run pytest -v

# Run specific test
uv run pytest tests/test_storage.py -v
```

### CI Failing on Coverage

If CI fails on coverage threshold:

```bash
# Check current coverage
make test-cov

# View detailed coverage report
open htmlcov/index.html
```

## Adding New Tests

When adding new tests:

1. Add test file to `tests/` directory
2. Follow naming convention: `test_*.py`
3. Run locally: `make test`
4. Check coverage: `make test-cov`
5. Ensure coverage stays above 50%

## Makefile Targets

All CI checks can be run locally using make:

- `make format` - Format and auto-fix code
- `make lint` - Lint code
- `make test` - Run tests
- `make test-cov` - Run tests with coverage
- `make type-check` - Type check with mypy
- `make check` - Run lint, type-check, and test
- `make all` - Run format, lint, type-check, and test

## Coverage Reports

### Terminal Report

Shows coverage summary in terminal during CI run.

### XML Report

- File: `coverage.xml`
- Used by Codecov for tracking

### HTML Report

- Directory: `htmlcov/`
- Interactive coverage browser
- Available as GitHub Actions artifact
- Download from Actions UI after CI run

## Future Improvements

Potential enhancements to CI:

1. **Type Checking**: Add mypy to CI pipeline
2. **Security Scanning**: Add dependency vulnerability scanning
3. **Performance Tests**: Add benchmark tests
4. **Documentation**: Auto-generate API docs
5. **Release Automation**: Automatic PyPI publishing on tags
