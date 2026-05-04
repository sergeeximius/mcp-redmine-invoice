"""Tests for billing-related Pydantic schemas."""

from __future__ import annotations

import pytest
from pydantic import ValidationError

from mcp_redmine_invoice.schemas import (
    BillingRulesResponse,
    ContractorOverride,
    FixedPayment,
    PaymentMethods,
)


def test_fixed_payment_minimal() -> None:
    fp = FixedPayment(amount=10000, project_ids=[1, 2])
    assert fp.amount == 10000
    assert fp.project_ids == [1, 2]


def test_fixed_payment_rejects_legacy_fields() -> None:
    with pytest.raises(ValidationError):
        FixedPayment(amount=1, project_ids=[1], hours=10)  # type: ignore[call-arg]
    with pytest.raises(ValidationError):
        FixedPayment(amount=1, project_ids=[1], client="Acme")  # type: ignore[call-arg]


def test_fixed_payment_amount_non_negative() -> None:
    with pytest.raises(ValidationError):
        FixedPayment(amount=-1, project_ids=[1])


def test_contractor_override_minimal() -> None:
    co = ContractorOverride(
        contractor_id=42, min_hours_across_projects=80, project_ids=[1, 2]
    )
    assert co.contractor_id == 42
    assert co.min_hours_across_projects == 80


def test_contractor_override_rejects_name() -> None:
    with pytest.raises(ValidationError):
        ContractorOverride(  # type: ignore[call-arg]
            contractor_id=1,
            min_hours_across_projects=10,
            project_ids=[1],
            name="Some Person",
        )


def test_payment_methods_default_empty() -> None:
    pm = PaymentMethods()
    assert pm.cash == []
    assert pm.bank == []


def test_billing_rules_response_default_empty() -> None:
    resp = BillingRulesResponse()
    assert resp.fixed_payments == []
    assert resp.contractor_overrides == []
    assert resp.payment_methods.cash == []
    assert resp.payment_methods.bank == []


def test_billing_rules_response_extra_forbidden() -> None:
    with pytest.raises(ValidationError):
        BillingRulesResponse(unexpected_field=1)  # type: ignore[call-arg]
