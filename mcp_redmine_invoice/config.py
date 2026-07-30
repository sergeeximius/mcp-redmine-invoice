"""Configuration for the Redmine connection.

All settings are read from environment variables. The MCP host is expected
to inject them via its server configuration (``env: {...}``). For local
development they can be exported in the shell.

Environment variables
---------------------
REDMINE_URL
    Base URL of the Redmine instance, e.g. ``https://redmine.example.com``.
    Required.
REDMINE_API_KEY
    Personal API key of the Redmine user the server will act as. Required.
REDMINE_DANGEROUSLY_ACCEPT_INVALID_CERTS
    Set to ``1`` to disable TLS certificate verification (self-signed
    certificates). Optional, defaults to verifying certificates.
REDMINE_FIELD_PROJECT_PRICE
    Name of the project custom field that stores the hourly rate.
    Optional, defaults to ``price``.
REDMINE_FIELD_PROJECT_MIN_HOURS
    Name of the project custom field that stores the contractually agreed
    monthly minimum of hours. Optional, defaults to ``min_hours``.
REDMINE_FIELD_CONTRACTOR_RATE
    Name of the user custom field that stores the contractor hourly rate.
    Optional, defaults to ``contractor_rate``.
BILLING_RULES_PATH
    Absolute path to a YAML file with special billing conditions (fixed
    payments, contractor-level hour overrides). Optional — if not set or
    the file is missing the ``get_billing_rules`` tool returns empty lists.
    The file must NOT be committed to a repository; mount it as a secret.
INVOICE_TASK_PREFIX
    Prefix used when formatting a time entry linked to a Redmine issue.
    The entry description is rendered as ``<prefix> #<id>: <comment>``.
    Optional, defaults to ``Issue``.
    Example: set to a locale-specific word, e.g. ``Task`` or ``Ticket``.
INVOICE_PADDING_LABEL
    Label used for auto-generated padding entries that bring the total
    billed hours up to the contractual minimum.
    Optional, defaults to ``Support work``.
    Example: set to a locale-specific label, e.g. ``Project technical support`` for English.
INVOICE_WARN_OVERTIME
    Warning message template when total hours exceed the contractual minimum.
    Use ``{overtime}`` as placeholder for the extra hours.
    Optional, defaults to ``Overtime: +{overtime} h above the contractual minimum.``
    Example: ``Overtime: +{overtime} h — billed at standard rate.``
INVOICE_WARN_UNDER
    Warning message template when total hours are below the contractual minimum.
    Use ``{logged}``, ``{minimum}``, ``{missing}`` as placeholders.
    Optional, defaults to
    ``Under minimum: logged {logged} h out of {minimum} h required. Missing {missing} h.``
    Example: ``Short by {missing} h (logged {logged} h of {minimum} h minimum).``
INVOICE_HOURS_UNIT
    Unit label appended to hours values in the rendered markdown output.
    Optional, defaults to ``h``.
    Example: set to ``h`` for English or any locale-specific abbreviation.
INVOICE_TOTAL_LABEL
    Label used for the totals line in the rendered markdown output.
    Optional, defaults to ``Total``.
INVOICE_CURRENCY_SYMBOL
    Currency symbol appended to monetary values in the rendered markdown output.
    Optional, defaults to ``rub``.
    Example: set to ``USD`` or any locale-specific symbol.
"""

from __future__ import annotations

import os
from dataclasses import dataclass


@dataclass(frozen=True)
class RedmineSettings:
    url: str
    api_key: str
    verify_ssl: bool
    field_project_price: str
    field_project_min_hours: str
    field_contractor_rate: str
    billing_rules_path: str
    invoice_task_prefix: str
    invoice_padding_label: str
    invoice_warn_overtime: str
    invoice_warn_under: str
    invoice_hours_unit: str
    invoice_total_label: str
    invoice_currency_symbol: str


class ConfigError(RuntimeError):
    """Raised when required configuration is missing or invalid."""


def load_settings() -> RedmineSettings:
    """Read settings from the environment.

    Raises:
        ConfigError: when ``REDMINE_URL`` or ``REDMINE_API_KEY`` is missing.
    """
    url = (os.environ.get("REDMINE_URL") or "").strip().rstrip("/")
    api_key = (os.environ.get("REDMINE_API_KEY") or "").strip()

    if not url:
        raise ConfigError(
            "REDMINE_URL is not set. Configure the MCP server with the "
            "base URL of your Redmine instance."
        )
    if not api_key:
        raise ConfigError(
            "REDMINE_API_KEY is not set. Provide a Redmine personal API key."
        )

    verify_ssl = os.environ.get("REDMINE_DANGEROUSLY_ACCEPT_INVALID_CERTS") != "1"

    return RedmineSettings(
        url=url,
        api_key=api_key,
        verify_ssl=verify_ssl,
        field_project_price=os.environ.get("REDMINE_FIELD_PROJECT_PRICE", "price"),
        field_project_min_hours=os.environ.get(
            "REDMINE_FIELD_PROJECT_MIN_HOURS", "min_hours"
        ),
        field_contractor_rate=os.environ.get(
            "REDMINE_FIELD_CONTRACTOR_RATE", "contractor_rate"
        ),
        billing_rules_path=os.environ.get("BILLING_RULES_PATH", ""),
        invoice_task_prefix=os.environ.get("INVOICE_TASK_PREFIX", "Issue"),
        invoice_padding_label=os.environ.get(
            "INVOICE_PADDING_LABEL", "Support work"
        ),
        invoice_warn_overtime=os.environ.get(
            "INVOICE_WARN_OVERTIME",
            "Overtime: +{overtime} h above the contractual minimum.",
        ),
        invoice_warn_under=os.environ.get(
            "INVOICE_WARN_UNDER",
            "Under minimum: logged {logged} h out of {minimum} h required. Missing {missing} h.",
        ),
        invoice_hours_unit=os.environ.get("INVOICE_HOURS_UNIT", "h"),
        invoice_total_label=os.environ.get("INVOICE_TOTAL_LABEL", "Total"),
        invoice_currency_symbol=os.environ.get("INVOICE_CURRENCY_SYMBOL", "usd"),
    )
