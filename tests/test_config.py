"""Tests for :mod:`mcp_redmine_invoice.config`."""

from __future__ import annotations

import pytest

from mcp_redmine_invoice.config import ConfigError, load_settings


def test_load_settings_success() -> None:
    settings = load_settings()
    assert settings.url == "https://redmine.example.com"
    assert settings.api_key == "test-key"
    assert settings.verify_ssl is True
    assert settings.field_project_price == "price"
    assert settings.field_project_min_hours == "min_hours"
    assert settings.field_contractor_rate == "contractor_rate"
    assert settings.invoice_task_prefix == "Issue"
    assert settings.invoice_padding_label == "Support work"
    assert "{overtime}" in settings.invoice_warn_overtime
    assert "{logged}" in settings.invoice_warn_under


def test_load_settings_invoice_locale(monkeypatch: pytest.MonkeyPatch) -> None:
    # Verify that all locale-related env vars are picked up correctly.
    monkeypatch.setenv("INVOICE_TASK_PREFIX", "Issue")
    monkeypatch.setenv("INVOICE_PADDING_LABEL", "Support work")
    monkeypatch.setenv("INVOICE_WARN_OVERTIME", "Extra: +{overtime} h.")
    monkeypatch.setenv("INVOICE_WARN_UNDER", "Short: {logged} h of {minimum} h. Gap: {missing} h.")
    settings = load_settings()
    assert settings.invoice_task_prefix == "Issue"
    assert settings.invoice_padding_label == "Support work"
    assert settings.invoice_warn_overtime == "Extra: +{overtime} h."
    assert settings.invoice_warn_under == "Short: {logged} h of {minimum} h. Gap: {missing} h."


def test_load_settings_strips_trailing_slash(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("REDMINE_URL", "https://redmine.example.com/")
    settings = load_settings()
    assert settings.url == "https://redmine.example.com"


def test_load_settings_missing_url(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("REDMINE_URL", raising=False)
    with pytest.raises(ConfigError, match="REDMINE_URL"):
        load_settings()


def test_load_settings_missing_key(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("REDMINE_API_KEY", raising=False)
    with pytest.raises(ConfigError, match="REDMINE_API_KEY"):
        load_settings()


def test_load_settings_disable_ssl(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("REDMINE_DANGEROUSLY_ACCEPT_INVALID_CERTS", "1")
    settings = load_settings()
    assert settings.verify_ssl is False


def test_load_settings_custom_field_overrides(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("REDMINE_FIELD_PROJECT_PRICE", "rate_per_hour")
    monkeypatch.setenv("REDMINE_FIELD_CONTRACTOR_RATE", "freelance_rate")
    settings = load_settings()
    assert settings.field_project_price == "rate_per_hour"
    assert settings.field_contractor_rate == "freelance_rate"


def test_module_imports_without_env(monkeypatch: pytest.MonkeyPatch) -> None:
    """Importing the package must never raise even with no env."""
    monkeypatch.delenv("REDMINE_URL", raising=False)
    monkeypatch.delenv("REDMINE_API_KEY", raising=False)
    import importlib

    import mcp_redmine_invoice
    import mcp_redmine_invoice.server

    importlib.reload(mcp_redmine_invoice)
    importlib.reload(mcp_redmine_invoice.server)
