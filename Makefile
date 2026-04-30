SHELL := /bin/bash
.SHELLFLAGS := -ec

PROJECT := mcp-redmine-invoice
PACKAGE := mcp_redmine_invoice

# ─── Development ─────────────────────────────────────────────────────────────

.PHONY: install run run-module test lint build publish-test publish-prod \
        run-uvx-local run-uvx-prod clean

install:
	uv sync --all-extras

# Run the server locally over stdio (for testing with an MCP host).
run:
	uv run $(PROJECT)

run-module:
	uv run -m $(PACKAGE)

test:
	uv run pytest

lint:
	uv run ruff check .

# ─── Build & publish ─────────────────────────────────────────────────────────

build:
	rm -rf dist
	uv build

publish-test: build
	uv publish --token "$$PYPI_TOKEN_TEST" --publish-url https://test.pypi.org/legacy/

publish-prod: build
	uv publish --token "$$PYPI_TOKEN_PROD"

# ─── uvx ─────────────────────────────────────────────────────────────────────

run-uvx-local:
	uvx --from . $(PROJECT)

run-uvx-prod:
	uvx --from $(PROJECT) $(PROJECT)

clean:
	rm -rf dist build *.egg-info .pytest_cache .ruff_cache
