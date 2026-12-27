UV ?= uv
PYTEST_COV ?= --cov=chrona --cov-report=term-missing --cov-fail-under=90

.PHONY: help setup lint format test bench bench-full gate bench-report docs docs-serve clean

help:
	@echo "setup       install the environment (uv sync --all-extras)"
	@echo "lint        ruff check, ruff format --check, mypy --strict"
	@echo "format      apply ruff formatting and fixes"
	@echo "test        pytest with coverage (>=90% required)"
	@echo "bench       fast benchmark subset"
	@echo "bench-full  full benchmark grid"
	@echo "gate        lint + test + bench (Stage 0 gate)"
	@echo "bench-report regenerate docs/benchmark.md from a full run"
	@echo "docs        build the documentation site (strict)"
	@echo "docs-serve  preview the documentation locally"

setup:
	$(UV) sync --all-extras

lint:
	$(UV) run ruff check .
	$(UV) run ruff format --check .
	$(UV) run mypy src

format:
	$(UV) run ruff check --fix .
	$(UV) run ruff format .

test:
	$(UV) run pytest $(PYTEST_COV)

bench:
	$(UV) run python -m benchmarks.run --mode fast

bench-full:
	$(UV) run python -m benchmarks.run --mode full

gate: lint test bench
	@echo "GATE PASSED: lint, types, tests, benchmark"

bench-report:
	$(UV) run python -m benchmarks.run --mode full --report docs/benchmark.md

docs:
	$(UV) run --extra docs mkdocs build --strict

docs-serve:
	$(UV) run --extra docs mkdocs serve --strict

clean:
	rm -rf .pytest_cache .mypy_cache .ruff_cache htmlcov .coverage dist build
	find . -type d -name __pycache__ -prune -exec rm -rf {} +
