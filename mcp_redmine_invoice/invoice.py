"""Time-entry processing utilities."""

from __future__ import annotations

import csv
import io
import re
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
    task_description: str
    date: str
    hours: float
    cost: float
    comment: str


_DEFAULT_TASK_PREFIX = "Issue"
_DEFAULT_PADDING_LABEL = "Support work"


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
    elif re.fullmatch(r"(0[1-9]|1[0-2])\.(20\d{2})", month):
        # Explicit MM.YYYY format — year is taken as-is without inference
        month_num, year = int(month[:2]), int(month[3:])
        target = date(year, month_num, 1)
    elif month.isdigit() and 1 <= int(month) <= 12:
        month_num = int(month)
        year = today.year if month_num <= today.month else today.year - 1
        target = date(year, month_num, 1)
    else:
        raise ValueError(
            "Invalid month value. Use 'now', 'last', or a two-digit month number '01'..'12'."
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
    time_entries: Iterable, hour_rate: int, task_prefix: str = _DEFAULT_TASK_PREFIX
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
        # Redmine comments may contain embedded newlines; collapse them so that
        # the resulting task_description fits on a single rendered line.
        comment = re.sub(r"[\r\n]+", " ", comment).strip()
        spent_on = _spent_on(entry)
        task_description = f"{task_prefix} #{task_id}: {comment}" if task_id != "N/A" else comment

        processed.append(
            ProcessedEntry(
                user_name=user_name,
                project_name=project_name,
                task_id=task_id,
                task_description=task_description,
                date=spent_on.strftime("%d.%m.%Y"),
                hours=float(entry.hours),
                cost=float(entry.hours) * hour_rate,
                comment=comment,
            )
        )
    return processed


_DEFAULT_TASK_PREFIX = "Issue"
_DEFAULT_PADDING_LABEL = "Support work"


def build_padding_entry(
    end_date: str,
    missing_hours: float,
    hour_rate: int,
    project_name: str,
    padding_label: str = _DEFAULT_PADDING_LABEL,
) -> ProcessedEntry:
    """Build a placeholder entry to pad total hours up to the contractual minimum."""
    date_str = datetime.strptime(end_date, "%Y-%m-%d").strftime("%d.%m.%Y")
    return ProcessedEntry(
        user_name="System",
        project_name=project_name,
        task_id="N/A",
        task_description=padding_label,
        date=date_str,
        hours=missing_hours,
        cost=missing_hours * hour_rate,
        comment=padding_label,
    )


def build_warnings(
    total_hours: float,
    min_hours: int | None,
    *,
    overtime_tmpl: str = "Overtime: +{overtime} h above the contractual minimum.",
    under_tmpl: str = "Under minimum: logged {logged} h out of {minimum} h required. Missing {missing} h.",
) -> List[str]:
    """Compose warning strings when totals deviate from the minimum."""
    if min_hours is None:
        return []
    if total_hours < min_hours:
        missing = min_hours - total_hours
        return [under_tmpl.format(logged=total_hours, minimum=min_hours, missing=missing)]
    overtime = total_hours - min_hours
    if overtime > 0:
        return [overtime_tmpl.format(overtime=overtime)]
    return []


def _fmt_hours(h: float) -> str:
    """Format hours as plain number without scientific notation or trailing zeros."""
    h = round(float(h), 2)
    return f"{int(h)}" if h == int(h) else f"{h:g}"


def _fmt_amount(c: float) -> str:
    """Format monetary amount as integer when whole, else two decimals."""
    c = round(float(c), 2)
    return f"{int(c)}" if c == int(c) else f"{c:.2f}"


def render_csv(entries: Iterable[ProcessedEntry]) -> str:
    """Render processed entries as RFC 4180 CSV.

    Columns: ``date,task_description,hours,amount``.
    ``task_description`` already contains the task id prefix (e.g.
    "Issue #1234: …"), so a separate ``task_id`` column is redundant.
    A trailing ``TOTAL`` row sums hours and amounts. Headers and the TOTAL
    label are in English so the output is locale-neutral.
    """
    buf = io.StringIO()
    writer = csv.writer(buf, lineterminator="\n")
    writer.writerow(["date", "task_description", "hours", "amount"])
    total_h = 0.0
    total_c = 0.0
    for e in entries:
        writer.writerow(
            [e.date, e.task_description, _fmt_hours(e.hours), _fmt_amount(e.cost)]
        )
        total_h += e.hours
        total_c += e.cost
    writer.writerow(["TOTAL", "", _fmt_hours(total_h), _fmt_amount(total_c)])
    return buf.getvalue()


def _fmt_amount_human(value: float) -> str:
    """Format a money amount with a non-breaking-space thousands separator."""
    integer = int(round(float(value)))
    return f"{integer:,}".replace(",", "\u00a0")


def _fmt_entry_date_short(value: str) -> str:
    """Convert ``DD.MM.YYYY`` to ``DD.MM``; pass through otherwise."""
    match = re.fullmatch(r"(\d{2})\.(\d{2})\.\d{4}", value.strip())
    if match:
        return f"{match.group(1)}.{match.group(2)}"
    return value


def render_markdown(
    entries: Iterable[ProcessedEntry],
    *,
    title: str,
    total_hours: float,
    total_cost: float,
    warnings: Iterable[str] = (),
    hours_unit: str = "h",
    total_label: str = "Total",
    currency_symbol: str = "usd",
    include_user_name: bool = True,
) -> str:
    """Render a chat-ready markdown block for a single invoice.

    Format:
        *<title>*
        `<DD.MM>` · <user> · <task_description> · <H> h · <A> rub
        ...
        *Total:* <H> h — <A> rub
        - <warning1>
        - <warning2>

    Set ``include_user_name=False`` for per-contractor reports where every
    entry belongs to the same person — the column would otherwise repeat
    the same name on every line and add noise to the chat output.

    The output uses Telegram Markdown v1 syntax and is intended to be
    embedded verbatim into the agent's chat answer, alongside other sections.
    """
    lines: list[str] = [f"*{title}*"]
    for entry in entries:
        date = _fmt_entry_date_short(entry.date)
        parts: list[str] = []
        if date:
            parts.append(f"`{date}`")
        if include_user_name and entry.user_name:
            parts.append(entry.user_name)
        if entry.task_description:
            parts.append(entry.task_description)
        parts.append(f"{_fmt_hours(entry.hours)} {hours_unit}")
        parts.append(f"{_fmt_amount_human(entry.cost)} {currency_symbol}")
        lines.append(" · ".join(parts))
    lines.append("")
    lines.append(
        f"*{total_label}:* {_fmt_hours(total_hours)} {hours_unit} — "
        f"{_fmt_amount_human(total_cost)} {currency_symbol}"
    )
    warnings_list = list(warnings)
    if warnings_list:
        lines.append("")
        for warning in warnings_list:
            lines.append(f"- {warning}")
    return "\n".join(lines)
