"""Project lookup helpers."""

from __future__ import annotations

import logging
from dataclasses import dataclass
from typing import Any, Optional

from redminelib.exceptions import (
    AuthError,
    ResourceNotFoundError,
)

from mcp_redmine_invoice.client import get_client, get_settings

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class Project:
    """Project metadata required to build an invoice."""

    id: int
    name: str
    identifier: str
    price: int
    min_hours: Optional[int]


class ProjectNotFoundError(LookupError):
    """The project does not exist or has no hourly rate configured."""


def _custom_field_value(entity: Any, field_name: str) -> Optional[Any]:
    fields = getattr(entity, "custom_fields", None)
    if not fields:
        return None
    target = field_name.lower()
    for cf in fields:
        if getattr(cf, "name", "").lower() == target:
            return getattr(cf, "value", None)
    return None


def _to_int(value: Any) -> Optional[int]:
    if value is None or value == "":
        return None
    if isinstance(value, bool):
        return None
    if isinstance(value, (int, float)):
        return int(value)
    if isinstance(value, str):
        try:
            return int(float(value.strip()))
        except ValueError:
            return None
    return None


def get_project(project_id: int) -> Project:
    """Fetch a project and its rate-related custom fields.

    Raises:
        ProjectNotFoundError: when the project cannot be loaded or has no
            hourly rate configured.
        redminelib.exceptions.AuthError: on authentication failure.
    """
    settings = get_settings()
    client = get_client()

    try:
        project = client.project.get(project_id, include=["custom_fields"])
    except ResourceNotFoundError as exc:
        raise ProjectNotFoundError(f"Project {project_id} not found") from exc
    except AuthError:
        raise

    price = _to_int(_custom_field_value(project, settings.field_project_price))
    if price is None or price <= 0:
        raise ProjectNotFoundError(
            f"Project {project_id} has no '{settings.field_project_price}' "
            "custom field configured"
        )

    min_hours = _to_int(_custom_field_value(project, settings.field_project_min_hours))

    return Project(
        id=int(project.id),
        name=str(project.name),
        identifier=str(project.identifier),
        price=price,
        min_hours=min_hours,
    )
