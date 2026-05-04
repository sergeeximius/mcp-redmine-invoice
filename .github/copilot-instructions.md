# GitHub Copilot Instructions

## Language

All code artifacts must be in English: comments, docstrings, commit messages, test names.

## Project layout

```
mcp_redmine_invoice/
  server.py      # MCP tool definitions (entry point)
  invoice.py     # resolve_month, process_time_entries, build_warnings
  billing_rules.py / projects.py / users.py  # Redmine data access
  client.py      # singleton Redmine client
  schemas.py     # Pydantic output models
  config.py      # settings via env vars
tests/           # pytest unit tests, no real Redmine connection
```

## Code conventions

- Type annotations are required on all public functions.
- Use `from __future__ import annotations` at the top of every module.
- Pydantic v2 for all data models.
- No bare `except`; catch specific exceptions.

## Tooling

```bash
uv run pytest          # run tests
uv run ruff check .    # lint
uv run ruff format .   # format
```

## Publishing

```bash
uv build
uv publish --publish-url https://test.pypi.org/legacy/ --token $PYPI_TOKEN_TEST   # test.pypi.org
uv publish --token $PYPI_TOKEN                                                     # pypi.org
```

Bump `version` in `pyproject.toml` before publishing. Follow semver: patch for fixes, minor for new features.
