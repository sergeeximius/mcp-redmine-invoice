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
    Example: set to ``Задача`` for Russian-language invoices.
INVOICE_PADDING_LABEL
    Label used for auto-generated padding entries that bring the total
    billed hours up to the contractual minimum.
    Optional, defaults to ``Support work``.
    Example: set to ``Техническая поддержка проекта`` for Russian-language invoices.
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
    )
