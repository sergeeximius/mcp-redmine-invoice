"""Billing rules loader and access-controlled resolver.

Rules are stored in a YAML file mounted as a secret (path set via
``BILLING_RULES_PATH``).  The file must NOT be committed to any repository.

Access control
--------------
The tool checks whether the current Redmine user can list all users via
``GET /users.json``.  Users who can (admins, managers, accountants with the
"View users" permission in Redmine) receive **all** rules.  Regular
contractors receive only their own ``contractor_overrides`` entry and no
``fixed_payments`` — they can see their personal minimum hours but nothing
about clients or other team members.

If the rules file is not configured or is missing the tool returns empty
lists without raising an error.
"""

from __future__ import annotations

import logging
from pathlib import Path

import yaml
from redminelib.exceptions import ForbiddenError

from mcp_redmine_invoice.client import get_client, get_settings
from mcp_redmine_invoice.schemas import (
    BillingRulesResponse,
    ContractorOverride,
    FixedPayment,
    PaymentMethods,
    ProjectTypes,
)

logger = logging.getLogger(__name__)


def _load_yaml() -> BillingRulesResponse:
    """Parse the YAML rules file.

    Returns an empty response if the path is not configured or the file is
    absent — callers should not crash when rules are not set up yet.
    """
    path_str = get_settings().billing_rules_path
    if not path_str:
        logger.debug("BILLING_RULES_PATH is not set; returning empty rules")
        return BillingRulesResponse()

    path = Path(path_str)
    if not path.is_file():
        logger.warning("Billing rules file not found: %s", path)
        return BillingRulesResponse()

    with path.open("r", encoding="utf-8") as fh:
        data = yaml.safe_load(fh) or {}

    fixed_payments = [FixedPayment(**item) for item in (data.get("fixed_payments") or [])]
    contractor_overrides = [
        ContractorOverride(**item) for item in (data.get("contractor_overrides") or [])
    ]
    payment_methods_raw = data.get("payment_methods") or {}
    payment_methods = PaymentMethods(
        cash=list(payment_methods_raw.get("cash") or []),
        bank=list(payment_methods_raw.get("bank") or []),
    )
    project_types_raw = data.get("project_types") or {}
    project_types = ProjectTypes(
        internal=list(project_types_raw.get("internal") or []),
        external=list(project_types_raw.get("external") or []),
    )
    return BillingRulesResponse(
        fixed_payments=fixed_payments,
        contractor_overrides=contractor_overrides,
        payment_methods=payment_methods,
        project_types=project_types,
    )


def _can_list_users() -> bool:
    """Return True if the current API key has permission to list all users.

    Executes a single lightweight request (limit=1).  A 403/AuthError means
    the user only has access to project members.
    """
    client = get_client()
    try:
        next(iter(client.user.all(limit=1)), None)
        return True
    except ForbiddenError:
        return False
    except Exception:  # noqa: BLE001 — treat any unexpected error as no-access
        return False


def _current_user_id() -> int | None:
    """Return the numeric ID of the authenticated user, or None on failure."""
    try:
        return int(get_client().auth().id)
    except Exception:  # noqa: BLE001
        return None


def get_billing_rules() -> BillingRulesResponse:
    """Load billing rules and filter them based on the caller's Redmine rights.

    Returns:
        :class:`BillingRulesResponse` — all rules for privileged users,
        only the caller's own ``contractor_overrides`` for everyone else.
    """
    all_rules = _load_yaml()

    if _can_list_users():
        # Admin / accountant / manager — return everything.
        return all_rules

    # Regular contractor — return only their own override entry.
    my_id = _current_user_id()
    if my_id is None:
        return BillingRulesResponse()

    my_overrides = [o for o in all_rules.contractor_overrides if o.contractor_id == my_id]
    return BillingRulesResponse(
        fixed_payments=[],
        contractor_overrides=my_overrides,
    )
