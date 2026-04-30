"""Pydantic models and structured response types."""

from __future__ import annotations

from typing import List, Optional

from pydantic import BaseModel, ConfigDict, Field


class ProjectInfo(BaseModel):
    """Project metadata used in invoice responses."""

    id: int = Field(..., description="Numeric Redmine project ID", gt=0)
    name: str = Field(..., description="Human-readable project name")
    identifier: str = Field(..., description="Slug identifier of the project")
    rate: int = Field(
        ..., description="Hourly rate (in the project's currency unit)", gt=0
    )
    min_hours: Optional[int] = Field(
        None, description="Contractually agreed monthly minimum of hours", ge=0
    )


class ContractorInfo(BaseModel):
    """Contractor metadata used in invoice responses."""

    id: int = Field(..., description="Numeric Redmine user ID", gt=0)
    name: str = Field(..., description="Full name of the contractor")
    rate: int = Field(..., description="Contractor hourly rate", ge=0)


class ProjectRef(BaseModel):
    """Lightweight project reference."""

    id: int
    name: str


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


class ContractorInvoiceResponse(BaseModel):
    """Result of :func:`contractor_invoice`."""

    model_config = ConfigDict(extra="forbid")

    contractor: ContractorInfo
    project: Optional[ProjectRef]
    period: Period
    entries: List[TimeEntryItem]
    totals: Totals
    warnings: List[str]


class ErrorResponse(BaseModel):
    """Returned when a tool cannot fulfil the request."""

    model_config = ConfigDict(extra="forbid")

    error: str
