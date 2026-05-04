"""Tests for :mod:`mcp_redmine_invoice.invoice`."""

from __future__ import annotations

from datetime import date
from types import SimpleNamespace

import pytest

from mcp_redmine_invoice.invoice import (
    build_padding_entry,
    build_warnings,
    process_time_entries,
    render_csv,
    resolve_month,
    sort_time_entries,
)


def _entry(**kwargs):
    defaults = dict(
        spent_on=date(2025, 4, 7),
        hours=2.0,
        comments="work",
        user=SimpleNamespace(name="Alice"),
        project=SimpleNamespace(name="Acme"),
        issue=SimpleNamespace(id=42),
    )
    defaults.update(kwargs)
    return SimpleNamespace(**defaults)


class TestResolveMonth:
    def test_now(self) -> None:
        start, end = resolve_month("now", today=date(2025, 4, 15))
        assert start == "2025-04-01"
        assert end == "2025-04-30"

    def test_last(self) -> None:
        start, end = resolve_month("last", today=date(2025, 1, 15))
        assert start == "2024-12-01"
        assert end == "2024-12-31"

    def test_numeric_current_year(self) -> None:
        start, end = resolve_month("03", today=date(2025, 5, 10))
        assert start == "2025-03-01"
        assert end == "2025-03-31"

    def test_numeric_previous_year(self) -> None:
        start, end = resolve_month("11", today=date(2025, 5, 10))
        assert start == "2024-11-01"
        assert end == "2024-11-30"

    def test_explicit_year(self) -> None:
        start, end = resolve_month("04.2024", today=date(2026, 5, 4))
        assert start == "2024-04-01"
        assert end == "2024-04-30"

    def test_explicit_year_future(self) -> None:
        # Explicit year is always used as-is, even if it matches the current year
        start, end = resolve_month("04.2026", today=date(2026, 5, 4))
        assert start == "2026-04-01"
        assert end == "2026-04-30"

    def test_invalid(self) -> None:
        with pytest.raises(ValueError):
            resolve_month("foo")

    def test_out_of_range(self) -> None:
        with pytest.raises(ValueError):
            resolve_month("13")


class TestProcessTimeEntries:
    def test_basic(self) -> None:
        entries = [_entry(hours=1.5)]
        result = process_time_entries(entries, hour_rate=2000)
        assert len(result) == 1
        item = result[0]
        assert item.user_name == "Alice"
        assert item.project_name == "Acme"
        assert item.task_id == "42"
        assert item.task_description == "Issue #42: work"
        assert item.date == "07.04.2025"
        assert item.hours == 1.5
        assert item.cost == 3000.0
        assert item.comment == "work"

    def test_no_issue(self) -> None:
        entries = [_entry(issue=None, comments="some comment")]
        result = process_time_entries(entries, hour_rate=1000)
        assert result[0].task_id == "N/A"
        assert result[0].task_description == "some comment"

    def test_custom_task_prefix(self) -> None:
        entries = [_entry(hours=1.0)]
        result = process_time_entries(entries, hour_rate=1000, task_prefix="Задача")
        assert result[0].task_description == "Задача #42: work"

    def test_string_spent_on(self) -> None:
        entries = [_entry(spent_on="2025-04-07")]
        result = process_time_entries(entries, hour_rate=1000)
        assert result[0].date == "07.04.2025"

    def test_sort(self) -> None:
        e1 = _entry(spent_on=date(2025, 4, 10))
        e2 = _entry(spent_on=date(2025, 4, 5))
        e3 = _entry(spent_on=date(2025, 4, 7))
        result = sort_time_entries([e1, e2, e3])
        assert [e.spent_on for e in result] == [
            date(2025, 4, 5),
            date(2025, 4, 7),
            date(2025, 4, 10),
        ]


class TestBuildPaddingEntry:
    def test_basic(self) -> None:
        entry = build_padding_entry("2025-04-30", 5.0, 2000, "Acme")
        assert entry.task_id == "N/A"
        assert entry.task_description == "Support work"
        assert entry.date == "30.04.2025"
        assert entry.hours == 5.0
        assert entry.cost == 10000.0
        assert entry.comment == "Support work"
        assert entry.project_name == "Acme"
        assert entry.user_name == "System"

    def test_custom_label(self) -> None:
        entry = build_padding_entry(
            "2025-04-30", 3.0, 1000, "Acme",
            padding_label="Техническая поддержка проекта",
        )
        assert entry.task_description == "Техническая поддержка проекта"


class TestBuildWarnings:
    def test_no_min(self) -> None:
        assert build_warnings(5.0, None) == []

    def test_under(self) -> None:
        warnings = build_warnings(7.0, 10)
        assert len(warnings) == 1
        assert "Under minimum" in warnings[0]

    def test_over(self) -> None:
        warnings = build_warnings(12.5, 10)
        assert warnings == ["Overtime: +2.5 h above the contractual minimum."]

    def test_exact(self) -> None:
        assert build_warnings(10.0, 10) == []


class TestRenderCsv:
    def test_basic(self) -> None:
        entries = process_time_entries(
            [
                _entry(
                    spent_on=date(2025, 4, 7),
                    hours=2.0,
                    comments="work",
                    issue=SimpleNamespace(id=42),
                ),
            ],
            hour_rate=2000,
        )
        csv_text = render_csv(entries)
        lines = csv_text.strip().split("\n")
        assert lines[0] == "date,task_id,task_description,hours,amount"
        assert lines[1] == "07.04.2025,42,Issue #42: work,2,4000"
        assert lines[2] == "TOTAL,,,2,4000"

    def test_padding_and_total(self) -> None:
        entries = [
            build_padding_entry("2025-04-30", 5.0, 2000, "Acme"),
        ]
        csv_text = render_csv(entries)
        lines = csv_text.strip().split("\n")
        assert lines[0] == "date,task_id,task_description,hours,amount"
        assert lines[1] == "30.04.2025,,Support work,5,10000"
        assert lines[2] == "TOTAL,,,5,10000"

    def test_csv_escapes_commas(self) -> None:
        entries = process_time_entries(
            [
                _entry(
                    spent_on=date(2025, 4, 7),
                    hours=1.0,
                    comments="hello, world",
                    issue=SimpleNamespace(id=1),
                ),
            ],
            hour_rate=1000,
        )
        csv_text = render_csv(entries)
        assert '"Issue #1: hello, world"' in csv_text

    def test_empty(self) -> None:
        csv_text = render_csv([])
        assert csv_text.strip().split("\n") == [
            "date,task_id,task_description,hours,amount",
            "TOTAL,,,0,0",
        ]
