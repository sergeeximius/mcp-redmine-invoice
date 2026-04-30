"""Tests for :mod:`mcp_redmine_invoice.projects`."""

from __future__ import annotations

from types import SimpleNamespace

import pytest
from redminelib.exceptions import ResourceNotFoundError

from mcp_redmine_invoice import client as client_module
from mcp_redmine_invoice.projects import (
    ProjectNotFoundError,
    _custom_field_value,
    _to_int,
    get_project,
)


class _FakeProjectAPI:
    def __init__(self, project):
        self._project = project

    def get(self, project_id, include=None):
        if self._project is None:
            raise ResourceNotFoundError()
        return self._project


class _FakeRedmine:
    def __init__(self, project=None):
        self.project = _FakeProjectAPI(project)


def _make_project(custom_fields):
    return SimpleNamespace(
        id=9, name="Acme", identifier="acme", custom_fields=custom_fields
    )


def _cf(name, value):
    return SimpleNamespace(name=name, value=value)


def test_to_int_variants() -> None:
    assert _to_int(None) is None
    assert _to_int("") is None
    assert _to_int("  ") is None
    assert _to_int(5) == 5
    assert _to_int(5.7) == 5
    assert _to_int("12") == 12
    assert _to_int("12.9") == 12
    assert _to_int("abc") is None
    assert _to_int(True) is None


def test_custom_field_value_case_insensitive() -> None:
    entity = SimpleNamespace(
        custom_fields=[_cf("Price", "2400"), _cf("min_hours", "10")]
    )
    assert _custom_field_value(entity, "price") == "2400"
    assert _custom_field_value(entity, "MIN_HOURS") == "10"
    assert _custom_field_value(entity, "missing") is None


def test_custom_field_value_no_fields() -> None:
    assert _custom_field_value(SimpleNamespace(), "price") is None
    assert _custom_field_value(SimpleNamespace(custom_fields=None), "price") is None


def test_get_project_success(monkeypatch: pytest.MonkeyPatch) -> None:
    project = _make_project([_cf("price", "2400"), _cf("min_hours", "10")])
    monkeypatch.setattr(client_module, "_client", _FakeRedmine(project))
    result = get_project(9)
    assert result.id == 9
    assert result.price == 2400
    assert result.min_hours == 10
    assert result.identifier == "acme"


def test_get_project_no_min_hours(monkeypatch: pytest.MonkeyPatch) -> None:
    project = _make_project([_cf("price", "2400")])
    monkeypatch.setattr(client_module, "_client", _FakeRedmine(project))
    result = get_project(9)
    assert result.min_hours is None


def test_get_project_missing_price(monkeypatch: pytest.MonkeyPatch) -> None:
    project = _make_project([_cf("min_hours", "10")])
    monkeypatch.setattr(client_module, "_client", _FakeRedmine(project))
    with pytest.raises(ProjectNotFoundError, match="custom field"):
        get_project(9)


def test_get_project_not_found(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(client_module, "_client", _FakeRedmine(None))
    with pytest.raises(ProjectNotFoundError, match="not found"):
        get_project(999)
