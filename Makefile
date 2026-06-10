.PHONY: help format format-check lint test test-cov coverage-check type-check clean install dev check all

help:
	@echo "Alphaseek - Development Makefile"
	@echo ""
	@echo "Available targets:"
	@echo "  make format       - Format code with ruff"
	@echo "  make format-check - Check code formatting without modifying"
	@echo "  make lint         - Lint code with ruff"
	@echo "  make test         - Run tests with pytest"
	@echo "  make test-cov     - Run tests with coverage report"
	@echo "  make coverage-check - Check coverage meets threshold"
	@echo "  make type-check   - Type check with mypy"
	@echo "  make clean        - Clean build artifacts and cache"
	@echo "  make install      - Install dependencies with uv"
	@echo "  make dev          - Install in development mode"
	@echo "  make check        - Run all checks (lint, type-check, test)"
	@echo "  make all          - Format, lint, type-check, and test"

format:
	@echo "Formatting code with ruff..."
	uv run ruff format alphaseek/ tests/ examples/
	uv run ruff check --fix alphaseek/ tests/ examples/

format-check:
	@echo "Checking code formatting..."
	uv run ruff format --check alphaseek/ tests/ examples/

lint:
	@echo "Linting code with ruff..."
	uv run ruff check alphaseek/ tests/ examples/

test:
	@echo "Running tests..."
	uv run pytest

test-cov:
	@echo "Running tests with coverage..."
	uv run pytest --cov=alphaseek --cov-report=html --cov-report=term-missing --cov-report=xml

coverage-check:
	@echo "Checking coverage threshold..."
	uv run coverage report --fail-under=50

type-check:
	@echo "Type checking with mypy..."
	uv run mypy alphaseek/

clean:
	@echo "Cleaning build artifacts and cache..."
	rm -rf build/ dist/ *.egg-info
	find . -type d -name __pycache__ -exec rm -rf {} + 2>/dev/null || true
	find . -type f -name "*.pyc" -delete
	rm -rf .pytest_cache .mypy_cache .ruff_cache
	rm -rf htmlcov/ .coverage

install:
	@echo "Installing dependencies with uv..."
	uv sync

dev:
	@echo "Installing in development mode..."
	pip install -e ".[all]"

check: lint type-check test
	@echo "All checks passed!"

all: format lint type-check test
	@echo "All tasks completed!"
