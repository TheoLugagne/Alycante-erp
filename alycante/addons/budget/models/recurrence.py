"""Pure calendar helpers for envelope periods and recurring payments."""

from __future__ import annotations

import calendar
from datetime import date, timedelta

PERIODICITY_MONTHLY = "monthly"
PERIODICITY_QUARTERLY = "quarterly"
PERIODICITY_YEARLY = "yearly"

FREQUENCY_WEEKLY = "weekly"
FREQUENCY_MONTHLY = PERIODICITY_MONTHLY
FREQUENCY_QUARTERLY = PERIODICITY_QUARTERLY
FREQUENCY_YEARLY = PERIODICITY_YEARLY


def period_bounds(day: date, periodicity: str | None) -> tuple[date, date]:
    """Return inclusive ``(date_start, date_end)`` covering *day*.

    Unknown or empty *periodicity* is treated as monthly. Envelope periods are
    calendar-aligned (month / quarter / year), not aligned to an envelope's
    ``start_date``.
    """
    kind = periodicity or PERIODICITY_MONTHLY
    if kind == PERIODICITY_YEARLY:
        return date(day.year, 1, 1), date(day.year, 12, 31)
    if kind == PERIODICITY_QUARTERLY:
        start_month = ((day.month - 1) // 3) * 3 + 1
        end_month = start_month + 2
        last_day = calendar.monthrange(day.year, end_month)[1]
        return date(day.year, start_month, 1), date(day.year, end_month, last_day)
    last_day = calendar.monthrange(day.year, day.month)[1]
    return date(day.year, day.month, 1), date(day.year, day.month, last_day)


def next_occurrence(
    day: date,
    frequency: str,
    interval: int = 1,
    day_of_month: int | None = None,
) -> date:
    """Return the first occurrence strictly after *day*.

    Always adds one *interval* of *frequency*, then clamps. *day_of_month* is
    the stable unclamped anchor so 31 January + 1 month → 28/29 February and
    the following month returns to the 31st. Weekly frequencies ignore
    *day_of_month*.
    """
    steps = max(int(interval or 1), 1)
    if frequency == FREQUENCY_WEEKLY:
        return day + timedelta(weeks=steps)

    target = day_of_month if day_of_month and int(day_of_month) > 0 else day.day
    if frequency == FREQUENCY_MONTHLY:
        months = steps
    elif frequency == FREQUENCY_QUARTERLY:
        months = 3 * steps
    elif frequency == FREQUENCY_YEARLY:
        months = 12 * steps
    else:
        raise ValueError(f"Unknown frequency: {frequency!r}")

    result = _add_months(day, months, int(target))
    if result <= day:
        raise ValueError("next_occurrence did not advance")
    return result


def _add_months(day: date, months: int, day_of_month: int) -> date:
    month_index = day.month - 1 + months
    year = day.year + month_index // 12
    month = month_index % 12 + 1
    target = max(int(day_of_month), 1)
    last_day = calendar.monthrange(year, month)[1]
    return date(year, month, min(target, last_day))
