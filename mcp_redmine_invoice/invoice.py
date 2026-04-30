"""Time-entry processing utilities."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime, timedelta
from typing import Iterable, List, Tuple

from dateutil.relativedelta import relativedelta


@dataclass(frozen=True)
class ProcessedEntry:
    """Normalised representation of a Redmine time entry."""

    user_name: str
    project_name: str
    task_id: str
    date: str
    hours: float
    cost: float
    comment: str


def resolve_month(month: str, today: date | None = None) -> Tuple[str, str]:
    """Resolve a month spec to an inclusive ``[start, end]`` date range.

    Args:
        month: One of ``"now"``, ``"last"``, or a two-digit month number
            ``"01"``..``"12"``. For numeric values the year is inferred:
            current year if the month has not yet passed, otherwise the
            previous year.
        today: Reference date used for the resolution. Defaults to
            :func:`datetime.date.today`.

    Returns:
        ``(start_iso, end_iso)`` tuple of ISO-8601 ``YYYY-MM-DD`` strings.

    Raises:
        ValueError: if ``month`` is malformed.
    """
    today = today or date.today()

    if month == "now":
        target = today
    elif month == "last":
        target = today - relativedelta(months=1)
    elif month.isdigit() and 1 <= int(month) <= 12:
        month_num = int(month)
        year = today.year if month_num <= today.month else today.year - 1
        target = date(year, month_num, 1)
    else:
        raise ValueError(
            "Invalid month value. Use 'now', 'last', or a two-digit month "
            "number '01'..'12'."
        )

    start = target.replace(day=1)
    end = (start + relativedelta(months=1)) - timedelta(days=1)
    return start.isoformat(), end.isoformat()


def _spent_on(entry) -> date:
    value = entry.spent_on
    if isinstance(value, str):
        return datetime.strptime(value, "%Y-%m-%d").date()
    return value


def sort_time_entries(time_entries: Iterable) -> List:
    return sorted(time_entries, key=_spent_on)


def process_time_entries(
    time_entries: Iterable, hour_rate: int
) -> List[ProcessedEntry]:
    """Convert raw Redmine time entries to :class:`ProcessedEntry` items."""
    processed: List[ProcessedEntry] = []
    for entry in time_entries:
        issue = getattr(entry, "issue", None)
        task_id = str(issue.id) if issue is not None else "N/A"
        project = getattr(entry, "project", None)
        project_name = project.name if project is not None else "N/A"
        user = getattr(entry, "user", None)
        user_name = user.name if user is not None else "N/A"
        comment = getattr(entry, "comments", "") or ""
        spent_on = _spent_on(entry)

        processed.append(
            ProcessedEntry(
                user_name=user_name,
                project_name=project_name,
                task_id=task_id,
                date=spent_on.strftime("%d.%m.%Y"),
                hours=float(entry.hours),
                cost=float(entry.hours) * hour_rate,
                comment=comment,
            )
        )
    return processed


def build_warnings(total_hours: float, min_hours: int | None) -> List[str]:
    """Compose warning strings when totals deviate from the minimum."""
    if min_hours is None:
        return []
    if total_hours < min_hours:
        missing = min_hours - total_hours
        return [
            f"Under minimum: logged {total_hours} h out of {min_hours} h "
            f"required. Missing {missing} h."
        ]
    overtime = total_hours - min_hours
    if overtime > 0:
        return [f"Overtime: +{overtime} h above the contractual minimum."]
    return []
