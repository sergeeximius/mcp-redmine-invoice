"""Contractor (user) lookup helpers."""

from __future__ import annotations

import logging
from dataclasses import dataclass

from redminelib.exceptions import AuthError, ResourceNotFoundError

from mcp_redmine_invoice.client import get_client, get_settings
from mcp_redmine_invoice.projects import _custom_field_value, _to_int

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class Contractor:
    id: int
    name: str
    rate: int


class ContractorNotFoundError(LookupError):
    """The user does not exist."""


def get_contractor(user_id: int) -> Contractor:
    """Fetch a user and the contractor-rate custom field.

    Raises:
        ContractorNotFoundError: when the user does not exist.
        redminelib.exceptions.AuthError: on authentication failure.
    """
    settings = get_settings()
    client = get_client()

    try:
        user = client.user.get(user_id, include=["custom_fields"])
    except ResourceNotFoundError as exc:
        raise ContractorNotFoundError(f"User {user_id} not found") from exc
    except AuthError:
        raise

    rate = _to_int(_custom_field_value(user, settings.field_contractor_rate)) or 0

    firstname = getattr(user, "firstname", "") or ""
    lastname = getattr(user, "lastname", "") or ""
    full_name = f"{firstname} {lastname}".strip() or str(user)

    return Contractor(id=int(user.id), name=full_name, rate=rate)
