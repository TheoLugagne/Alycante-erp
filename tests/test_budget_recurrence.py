"""Tests for budget calendar helpers (no ORM)."""

from __future__ import annotations

from datetime import date

import pytest

from alycante.addons.budget.models.recurrence import next_occurrence, period_bounds


def test_period_bounds_monthly_and_unknown_kind() -> None:
    day = date(2026, 11, 15)
    expected = (date(2026, 11, 1), date(2026, 11, 30))

    assert period_bounds(day, "monthly") == expected
    assert period_bounds(day, None) == expected
    assert period_bounds(day, "") == expected
    assert period_bounds(day, "unknown") == expected


def test_period_bounds_quarterly_and_yearly() -> None:
    assert period_bounds(date(2026, 2, 10), "quarterly") == (
        date(2026, 1, 1),
        date(2026, 3, 31),
    )
    assert period_bounds(date(2026, 5, 1), "quarterly") == (
        date(2026, 4, 1),
        date(2026, 6, 30),
    )
    assert period_bounds(date(2026, 8, 20), "quarterly") == (
        date(2026, 7, 1),
        date(2026, 9, 30),
    )
    assert period_bounds(date(2026, 11, 15), "quarterly") == (
        date(2026, 10, 1),
        date(2026, 12, 31),
    )
    assert period_bounds(date(2026, 11, 15), "yearly") == (
        date(2026, 1, 1),
        date(2026, 12, 31),
    )


def test_period_bounds_february_leap_and_non_leap() -> None:
    assert period_bounds(date(2024, 2, 15), "monthly") == (
        date(2024, 2, 1),
        date(2024, 2, 29),
    )
    assert period_bounds(date(2026, 2, 15), "monthly") == (
        date(2026, 2, 1),
        date(2026, 2, 28),
    )


def test_next_occurrence_rolls_over_year() -> None:
    assert next_occurrence(date(2026, 12, 15), "monthly") == date(2027, 1, 15)
    assert next_occurrence(date(2026, 11, 6), "yearly") == date(2027, 11, 6)
    assert next_occurrence(date(2026, 11, 6), "quarterly") == date(2027, 2, 6)


def test_next_occurrence_clamps_month_end_without_sticking() -> None:
    february = next_occurrence(date(2026, 1, 31), "monthly", day_of_month=31)
    assert february == date(2026, 2, 28)
    assert next_occurrence(february, "monthly", day_of_month=31) == date(2026, 3, 31)
    assert next_occurrence(date(2024, 1, 31), "monthly", day_of_month=31) == date(
        2024, 2, 29
    )


def test_next_occurrence_interval_greater_than_one() -> None:
    assert next_occurrence(date(2026, 1, 10), "monthly", interval=3) == date(
        2026, 4, 10
    )
    assert next_occurrence(date(2026, 1, 6), "weekly", interval=2) == date(2026, 1, 20)
    assert next_occurrence(date(2026, 1, 10), "quarterly", interval=2) == date(
        2026, 7, 10
    )
    assert next_occurrence(date(2024, 2, 29), "yearly", interval=2, day_of_month=29) == (
        date(2026, 2, 28)
    )


def test_next_occurrence_weekly_ignores_day_of_month() -> None:
    assert next_occurrence(
        date(2026, 1, 5),
        "weekly",
        day_of_month=31,
    ) == date(2026, 1, 12)


def test_next_occurrence_clamps_interval_and_rejects_unknown_frequency() -> None:
    assert next_occurrence(date(2026, 1, 10), "monthly", interval=0) == date(
        2026, 2, 10
    )
    assert next_occurrence(date(2026, 1, 10), "monthly", interval=None) == date(
        2026, 2, 10
    )
    with pytest.raises(ValueError, match="Unknown frequency"):
        next_occurrence(date(2026, 1, 10), "daily")
