"""Pydantic models and structured response types."""

from __future__ import annotations

from typing import List, Optional

from pydantic import BaseModel, ConfigDict, Field


class ProjectInfo(BaseModel):
    """Project metadata used in invoice responses."""

    id: int = Field(..., description="Numeric Redmine project ID", gt=0)
    name: str = Field(..., description="Human-readable project name")
    identifier: str = Field(..., description="Slug identifier of the project")
    rate: int = Field(..., description="Project hourly billing rate", gt=0)
    min_hours: Optional[int] = Field(
        None, description="Contractually agreed monthly minimum of hours", ge=0
    )


class ContractorInfo(BaseModel):
    """Contractor metadata used in invoice responses."""

    id: int = Field(..., description="Numeric Redmine user ID", gt=0)
    name: str = Field(..., description="Full name of the contractor")
    rate: int = Field(..., description="Contractor hourly billing rate", ge=0)


class ProjectRef(BaseModel):
    """Lightweight project reference."""

    id: int
    name: str
    identifier: str = ""


class Period(BaseModel):
    """Closed date range covered by a report (ISO-8601 ``YYYY-MM-DD``)."""

    start: str
    end: str


class TimeEntryItem(BaseModel):
    """One billable line item."""

    user: str
    project: str
    task_id: str = Field(
        ...,
        description="Redmine issue ID as string, or ``'N/A'`` if the time "
        "entry is not associated with an issue",
    )
    task_description: str = Field(
        ...,
        description=(
            "Pre-formatted display label. "
            "For entries linked to an issue: 'Issue #<id>: <comment>'. "
            "For entries without an issue (e.g. padding): just the comment text. "
            "Use this field verbatim — do not reformat it."
        ),
    )
    date: str = Field(..., description="Date the work was logged on (DD.MM.YYYY)")
    hours: float
    cost: float
    comment: str


class Totals(BaseModel):
    hours: float
    cost: float


class ClientInvoiceResponse(BaseModel):
    """Result of :func:`client_invoice`."""

    model_config = ConfigDict(extra="forbid")

    project: ProjectInfo
    period: Period
    entries: List[TimeEntryItem]
    totals: Totals
    warnings: List[str]
    rendered_csv: str = Field(
        ...,
        description=(
            "RFC 4180 CSV with columns date,task_description,hours,amount "
            "and a trailing TOTAL row. Output VERBATIM in a fenced code block. "
            "Do NOT recompute or reformat numbers."
        ),
    )
    rendered_markdown: str = Field(
        ...,
        description=(
            "Chat-ready markdown block: '#### <project>' heading, one bullet "
            "per entry in the form '`DD.MM` \u00b7 <user> \u00b7 <task> \u00b7 "
            "<H> \u0447 \u00b7 <A> \u20bd', a '**\u0418\u0442\u043e\u0433\u043e:**' "
            "line, and one bullet per warning. Output VERBATIM \u2014 do not "
            "reformat or merge with other sections."
        ),
    )


class ContractorInvoiceResponse(BaseModel):
    """Result of :func:`contractor_invoice`."""

    model_config = ConfigDict(extra="forbid")

    contractor: ContractorInfo
    project: Optional[ProjectRef]
    period: Period
    entries: List[TimeEntryItem]
    totals: Totals
    warnings: List[str]
    rendered_csv: str = Field(
        ...,
        description=(
            "RFC 4180 CSV with columns date,task_description,hours,amount "
            "and a trailing TOTAL row. Output VERBATIM in a fenced code block. "
            "Do NOT recompute or reformat numbers."
        ),
    )
    rendered_markdown: str = Field(
        ...,
        description=(
            "Chat-ready markdown block: '#### <contractor>' heading, one bullet "
            "per entry in the form '`DD.MM` \u00b7 <user> \u00b7 <task> \u00b7 "
            "<H> \u0447 \u00b7 <A> \u20bd', a '**\u0418\u0442\u043e\u0433\u043e:**' "
            "line, and one bullet per warning. Output VERBATIM \u2014 do not "
            "reformat or merge with other sections."
        ),
    )


class ErrorResponse(BaseModel):
    """Returned when a tool cannot fulfil the request."""

    model_config = ConfigDict(extra="forbid")

    error: str


class FixedPayment(BaseModel):
    """A client with a fixed monthly payment covering one or more projects.

    The hour equivalent is intentionally NOT stored here — it is derived
    on demand as ``amount / project.rate`` using the current hourly rate
    from the project's ``price`` custom field.  This keeps the rule stable
    when the contractual rate changes (the fixed amount stays the same,
    the equivalent hour budget shrinks/grows automatically).

    The client identity is intentionally NOT stored — the rule is keyed
    purely by ``project_ids``. The agent uses standard project metadata
    (name from Redmine) when presenting the invoice to the user.
    """

    model_config = ConfigDict(extra="forbid")

    amount: int = Field(
        ...,
        description=(
            "Fixed monthly billing amount "
            "(same currency unit as the project ``price`` custom field)"
        ),
        ge=0,
    )
    project_ids: List[int] = Field(
        ..., description="Redmine project IDs covered by this fixed payment"
    )


class ContractorOverride(BaseModel):
    """Special minimum-hours rule for a contractor spanning multiple projects."""

    model_config = ConfigDict(extra="forbid")

    contractor_id: int = Field(..., description="Redmine user ID of the contractor")
    min_hours_across_projects: int = Field(
        ...,
        description=(
            "Minimum billable hours per month counted as a sum across all "
            "listed project_ids, not per project individually"
        ),
        ge=0,
    )
    project_ids: List[int] = Field(
        ..., description="Project IDs to sum hours across for the minimum check"
    )


class PaymentMethods(BaseModel):
    """Classification of projects by how the client pays.

    Used to filter reports such as "only cash clients" / "only bank clients".
    Project IDs not listed in either bucket are considered unknown.
    """

    model_config = ConfigDict(extra="forbid")

    cash: List[int] = Field(
        default_factory=list, description="Project IDs whose clients pay in cash"
    )
    bank: List[int] = Field(
        default_factory=list,
        description="Project IDs whose clients pay by bank transfer",
    )


class ProjectTypes(BaseModel):
    """Classification of projects by ownership type.

    Used to filter reports such as "only external clients" / "only internal".
    Project IDs not listed in either bucket are considered unknown.
    """

    model_config = ConfigDict(extra="forbid")

    internal: List[int] = Field(
        default_factory=list,
        description="Project IDs belonging to the company itself (internal)",
    )
    external: List[int] = Field(
        default_factory=list,
        description="Project IDs belonging to external clients",
    )


class BillingRulesResponse(BaseModel):
    """Result of :func:`get_billing_rules`."""

    model_config = ConfigDict(extra="forbid")

    fixed_payments: List[FixedPayment] = Field(
        default_factory=list,
        description=(
            "Clients with a fixed monthly payment regardless of actual hours. "
            "Only returned to privileged users (admins / users with the "
            "'View users' permission in Redmine); regular contractors receive "
            "an empty list."
        ),
    )
    contractor_overrides: List[ContractorOverride] = Field(
        default_factory=list,
        description=(
            "Per-contractor minimum-hour overrides spanning multiple projects. "
            "Privileged users (admins / users with the 'View users' permission "
            "in Redmine) receive all overrides; regular contractors receive "
            "only their own entry."
        ),
    )
    payment_methods: PaymentMethods = Field(
        default_factory=PaymentMethods,
        description=(
            "Project-to-payment-method mapping (cash / bank). "
            "Only returned to privileged users (admins / users with the "
            "'View users' permission in Redmine); regular contractors receive "
            "an empty list."
        ),
    )
    project_types: ProjectTypes = Field(
        default_factory=ProjectTypes,
        description=(
            "Project-to-type mapping (internal / external). "
            "Only returned to privileged users (admins / users with the "
            "'View users' permission in Redmine); regular contractors receive "
            "an empty list."
        ),
    )
