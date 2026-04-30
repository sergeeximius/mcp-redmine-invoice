"""Shared pytest fixtures."""

from __future__ import annotations

import pytest


@pytest.fixture(autouse=True)
def _redmine_env(monkeypatch: pytest.MonkeyPatch) -> None:
    """Provide minimal valid env so :func:`load_settings` does not fail."""
    monkeypatch.setenv("REDMINE_URL", "https://redmine.example.com")
    monkeypatch.setenv("REDMINE_API_KEY", "test-key")
    # Reset cached singletons between tests.
    from mcp_redmine_invoice import client as client_module

    client_module.reset_for_tests()
    yield
    client_module.reset_for_tests()


@pytest.fixture
def clear_redmine_env(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("REDMINE_URL", raising=False)
    monkeypatch.delenv("REDMINE_API_KEY", raising=False)
    from mcp_redmine_invoice import client as client_module

    client_module.reset_for_tests()
