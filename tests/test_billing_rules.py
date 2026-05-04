"""Tests for :mod:`mcp_redmine_invoice.billing_rules`."""

from __future__ import annotations

from pathlib import Path
from types import SimpleNamespace

import pytest
from redminelib.exceptions import ForbiddenError

from mcp_redmine_invoice import billing_rules as br
from mcp_redmine_invoice import client as client_module


# ---------------------------------------------------------------------------
# Helpers / fakes
# ---------------------------------------------------------------------------


class _FakeUserAPI:
    """Mimics ``redmine.user`` with configurable behaviour for ``all()``."""

    def __init__(self, *, can_list: bool, raise_exc: Exception | None = None) -> None:
        self._can_list = can_list
        self._raise_exc = raise_exc

    def all(self, limit: int = 1):  # noqa: ARG002 — limit accepted, ignored
        if self._raise_exc is not None:
            raise self._raise_exc
        if not self._can_list:
            raise ForbiddenError()
        return iter([SimpleNamespace(id=1, name="Someone")])


class _FakeRedmine:
    def __init__(
        self,
        *,
        can_list: bool = True,
        raise_exc: Exception | None = None,
        auth_id: int | None = 42,
        auth_raises: Exception | None = None,
    ) -> None:
        self.user = _FakeUserAPI(can_list=can_list, raise_exc=raise_exc)
        self._auth_id = auth_id
        self._auth_raises = auth_raises

    def auth(self):
        if self._auth_raises is not None:
            raise self._auth_raises
        return SimpleNamespace(id=self._auth_id)


@pytest.fixture
def patch_client(monkeypatch: pytest.MonkeyPatch):
    """Install a fake Redmine instance into the client cache."""

    def _install(fake: _FakeRedmine) -> None:
        client_module.reset_for_tests()
        # Pre-fill the singleton so ``get_client`` returns our fake.
        client_module._client = fake  # type: ignore[attr-defined]

    return _install


# ---------------------------------------------------------------------------
# _load_yaml
# ---------------------------------------------------------------------------


def test_load_yaml_empty_path(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("BILLING_RULES_PATH", raising=False)
    client_module.reset_for_tests()

    result = br._load_yaml()

    assert result.fixed_payments == []
    assert result.contractor_overrides == []
    assert result.payment_methods.cash == []
    assert result.payment_methods.bank == []


def test_load_yaml_missing_file(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.setenv("BILLING_RULES_PATH", str(tmp_path / "nope.yaml"))
    client_module.reset_for_tests()

    result = br._load_yaml()

    assert result.fixed_payments == []
    assert result.contractor_overrides == []


def test_load_yaml_full(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    rules_file = tmp_path / "rules.yaml"
    rules_file.write_text(
        """
fixed_payments:
  - amount: 50000
    project_ids: [101, 102]
contractor_overrides:
  - contractor_id: 999
    min_hours_across_projects: 80
    project_ids: [201, 202]
payment_methods:
  cash: [101, 103]
  bank: [201, 202, 203]
""",
        encoding="utf-8",
    )
    monkeypatch.setenv("BILLING_RULES_PATH", str(rules_file))
    client_module.reset_for_tests()

    result = br._load_yaml()

    assert len(result.fixed_payments) == 1
    assert result.fixed_payments[0].amount == 50000
    assert result.fixed_payments[0].project_ids == [101, 102]
    assert len(result.contractor_overrides) == 1
    assert result.contractor_overrides[0].contractor_id == 999
    assert result.contractor_overrides[0].min_hours_across_projects == 80
    assert result.payment_methods.cash == [101, 103]
    assert result.payment_methods.bank == [201, 202, 203]


def test_load_yaml_partial_sections(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    rules_file = tmp_path / "rules.yaml"
    rules_file.write_text(
        "contractor_overrides:\n"
        "  - contractor_id: 1\n"
        "    min_hours_across_projects: 10\n"
        "    project_ids: [1]\n",
        encoding="utf-8",
    )
    monkeypatch.setenv("BILLING_RULES_PATH", str(rules_file))
    client_module.reset_for_tests()

    result = br._load_yaml()

    assert result.fixed_payments == []
    assert len(result.contractor_overrides) == 1
    assert result.payment_methods.cash == []
    assert result.payment_methods.bank == []


# ---------------------------------------------------------------------------
# _can_list_users
# ---------------------------------------------------------------------------


def test_can_list_users_true(patch_client) -> None:
    patch_client(_FakeRedmine(can_list=True))
    assert br._can_list_users() is True


def test_can_list_users_forbidden(patch_client) -> None:
    patch_client(_FakeRedmine(can_list=False))
    assert br._can_list_users() is False


def test_can_list_users_unexpected_error(patch_client) -> None:
    patch_client(_FakeRedmine(raise_exc=RuntimeError("boom")))
    assert br._can_list_users() is False


# ---------------------------------------------------------------------------
# _current_user_id
# ---------------------------------------------------------------------------


def test_current_user_id_ok(patch_client) -> None:
    patch_client(_FakeRedmine(auth_id=77))
    assert br._current_user_id() == 77


def test_current_user_id_failure(patch_client) -> None:
    patch_client(_FakeRedmine(auth_raises=RuntimeError("nope")))
    assert br._current_user_id() is None


# ---------------------------------------------------------------------------
# get_billing_rules
# ---------------------------------------------------------------------------


def _write_rules(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    rules_file = tmp_path / "rules.yaml"
    rules_file.write_text(
        """
fixed_payments:
  - amount: 30000
    project_ids: [10]
contractor_overrides:
  - contractor_id: 42
    min_hours_across_projects: 80
    project_ids: [10, 11]
  - contractor_id: 43
    min_hours_across_projects: 60
    project_ids: [12]
payment_methods:
  cash: [10]
  bank: [11, 12]
""",
        encoding="utf-8",
    )
    monkeypatch.setenv("BILLING_RULES_PATH", str(rules_file))
    client_module.reset_for_tests()


def test_get_billing_rules_privileged(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, patch_client
) -> None:
    _write_rules(tmp_path, monkeypatch)
    patch_client(_FakeRedmine(can_list=True, auth_id=42))

    result = br.get_billing_rules()

    assert len(result.fixed_payments) == 1
    assert len(result.contractor_overrides) == 2
    assert result.payment_methods.cash == [10]
    assert result.payment_methods.bank == [11, 12]


def test_get_billing_rules_contractor_with_override(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, patch_client
) -> None:
    _write_rules(tmp_path, monkeypatch)
    patch_client(_FakeRedmine(can_list=False, auth_id=42))

    result = br.get_billing_rules()

    assert result.fixed_payments == []
    assert len(result.contractor_overrides) == 1
    assert result.contractor_overrides[0].contractor_id == 42
    # Payment methods MUST be empty for non-privileged users.
    assert result.payment_methods.cash == []
    assert result.payment_methods.bank == []


def test_get_billing_rules_contractor_without_override(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, patch_client
) -> None:
    _write_rules(tmp_path, monkeypatch)
    patch_client(_FakeRedmine(can_list=False, auth_id=9999))

    result = br.get_billing_rules()

    assert result.fixed_payments == []
    assert result.contractor_overrides == []
    assert result.payment_methods.cash == []


def test_get_billing_rules_auth_failure(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, patch_client
) -> None:
    _write_rules(tmp_path, monkeypatch)
    patch_client(
        _FakeRedmine(can_list=False, auth_raises=RuntimeError("auth down"))
    )

    result = br.get_billing_rules()

    assert result.fixed_payments == []
    assert result.contractor_overrides == []


def test_get_billing_rules_no_config(
    monkeypatch: pytest.MonkeyPatch, patch_client
) -> None:
    monkeypatch.delenv("BILLING_RULES_PATH", raising=False)
    client_module.reset_for_tests()
    patch_client(_FakeRedmine(can_list=True, auth_id=1))

    result = br.get_billing_rules()

    assert result.fixed_payments == []
    assert result.contractor_overrides == []
    assert result.payment_methods.cash == []
