"""MCP server exposing Redmine time-tracking reports as tools."""

from __future__ import annotations

import logging
from typing import Optional

from mcp.server.fastmcp import FastMCP
from redminelib.exceptions import AuthError, BaseRedmineError

from mcp_redmine_invoice import __version__
from mcp_redmine_invoice.client import get_client
from mcp_redmine_invoice.config import ConfigError
from mcp_redmine_invoice.invoice import (
    ProcessedEntry,
    build_warnings,
    process_time_entries,
    resolve_month,
    sort_time_entries,
)
from mcp_redmine_invoice.projects import ProjectNotFoundError, get_project
from mcp_redmine_invoice.schemas import (
    ClientInvoiceResponse,
    ContractorInfo,
    ContractorInvoiceResponse,
    ErrorResponse,
    Period,
    ProjectInfo,
    ProjectRef,
    TimeEntryItem,
    Totals,
)
from mcp_redmine_invoice.users import ContractorNotFoundError, get_contractor

logger = logging.getLogger(__name__)

mcp = FastMCP("redmine-invoice")


def _entries_to_items(entries: list[ProcessedEntry]) -> list[TimeEntryItem]:
    return [
        TimeEntryItem(
            user=e.user_name,
            project=e.project_name,
            task_id=e.task_id,
            date=e.date,
            hours=e.hours,
            cost=e.cost,
            comment=e.comment,
        )
        for e in entries
    ]


def _error(message: str) -> ErrorResponse:
    logger.warning("Tool returned error: %s", message)
    return ErrorResponse(error=message)


CLIENT_INVOICE_DESCRIPTION = """\
Generate a client-facing invoice for a single Redmine project for a given month.

Aggregates every time entry logged on the project within the requested month,
multiplies hours by the project's hourly rate (read from the project custom
field configured via ``REDMINE_FIELD_PROJECT_PRICE``, default ``price``) and
returns a structured report including line items, totals, and warnings when
the total billable hours fall below the contractually agreed minimum (custom
field ``REDMINE_FIELD_PROJECT_MIN_HOURS``, default ``min_hours``).

Use this tool when the user asks for a client bill, monthly invoice,
project-level hours report, or similar.

Returns the structured object on success, or ``{"error": "<message>"}`` on
failure (project not found, authentication error, network error, etc.).
"""

CONTRACTOR_INVOICE_DESCRIPTION = """\
Generate a contractor settlement report for a single Redmine user for a
given month, optionally restricted to a single project.

Aggregates every time entry logged BY the user within the requested month,
multiplies hours by the contractor hourly rate (custom field on the user
configured via ``REDMINE_FIELD_CONTRACTOR_RATE``, default
``contractor_rate``) and returns a structured report.

Use this tool when the user asks for a contractor payout, freelancer
report, or per-employee hours breakdown.

Returns the structured object on success, or ``{"error": "<message>"}`` on
failure.
"""


@mcp.tool(description=CLIENT_INVOICE_DESCRIPTION)
def client_invoice(
    month: str, project_id: int
) -> ClientInvoiceResponse | ErrorResponse:
    """Build a client invoice for ``project_id`` covering ``month``.

    Args:
        month: One of ``"now"`` (current month), ``"last"`` (previous
            month), or a two-digit month number ``"01"``..``"12"``. For
            numeric values the year is inferred: current year if the
            month has not yet passed, otherwise the previous year.
        project_id: Numeric Redmine project ID (not the slug identifier).

    Returns:
        :class:`ClientInvoiceResponse` on success, :class:`ErrorResponse`
        on failure.
    """
    try:
        project = get_project(project_id)
        start, end = resolve_month(month)
        client = get_client()

        raw = list(
            client.time_entry.filter(
                project_id=project_id, from_date=start, to_date=end
            )
        )
        processed = process_time_entries(sort_time_entries(raw), project.price)

        total_hours = sum(e.hours for e in processed)
        total_cost = sum(e.cost for e in processed)

        return ClientInvoiceResponse(
            project=ProjectInfo(
                id=project.id,
                name=project.name,
                identifier=project.identifier,
                rate=project.price,
                min_hours=project.min_hours,
            ),
            period=Period(start=start, end=end),
            entries=_entries_to_items(processed),
            totals=Totals(hours=total_hours, cost=total_cost),
            warnings=build_warnings(total_hours, project.min_hours),
        )
    except ConfigError as exc:
        return _error(f"Configuration error: {exc}")
    except ProjectNotFoundError as exc:
        return _error(str(exc))
    except AuthError as exc:
        return _error(f"Redmine authentication failed: {exc}")
    except ValueError as exc:
        return _error(str(exc))
    except BaseRedmineError as exc:
        return _error(f"Redmine API error: {exc}")


@mcp.tool(description=CONTRACTOR_INVOICE_DESCRIPTION)
def contractor_invoice(
    month: str,
    contractor_id: int,
    project_id: Optional[int] = None,
) -> ContractorInvoiceResponse | ErrorResponse:
    """Build a contractor settlement report.

    Args:
        month: ``"now"`` | ``"last"`` | ``"01"``..``"12"`` (see
            :func:`client_invoice` for resolution rules).
        contractor_id: Numeric Redmine user ID of the contractor.
        project_id: Optional Redmine project ID to restrict the report to.
            If omitted, time entries from all projects in the period are
            included.

    Returns:
        :class:`ContractorInvoiceResponse` on success, :class:`ErrorResponse`
        on failure.
    """
    try:
        contractor = get_contractor(contractor_id)
        project_ref: Optional[ProjectRef] = None
        if project_id is not None:
            project = get_project(project_id)
            project_ref = ProjectRef(id=project.id, name=project.name)

        start, end = resolve_month(month)
        client = get_client()

        filter_params: dict = {
            "user_id": contractor_id,
            "from_date": start,
            "to_date": end,
        }
        if project_id is not None:
            filter_params["project_id"] = project_id

        raw = list(client.time_entry.filter(**filter_params))
        processed = process_time_entries(sort_time_entries(raw), contractor.rate)

        total_hours = sum(e.hours for e in processed)
        total_cost = sum(e.cost for e in processed)

        return ContractorInvoiceResponse(
            contractor=ContractorInfo(
                id=contractor.id, name=contractor.name, rate=contractor.rate
            ),
            project=project_ref,
            period=Period(start=start, end=end),
            entries=_entries_to_items(processed),
            totals=Totals(hours=total_hours, cost=total_cost),
            warnings=[],
        )
    except ConfigError as exc:
        return _error(f"Configuration error: {exc}")
    except (ProjectNotFoundError, ContractorNotFoundError) as exc:
        return _error(str(exc))
    except AuthError as exc:
        return _error(f"Redmine authentication failed: {exc}")
    except ValueError as exc:
        return _error(str(exc))
    except BaseRedmineError as exc:
        return _error(f"Redmine API error: {exc}")


def main() -> None:
    """Entry point for the ``mcp-redmine-invoice`` console script."""
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    )
    logger.info("Starting mcp-redmine-invoice version %s", __version__)
    mcp.run()


if __name__ == "__main__":
    main()
