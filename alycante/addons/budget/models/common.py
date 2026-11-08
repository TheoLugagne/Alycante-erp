"""Shared helpers for budget models."""

from __future__ import annotations

from datetime import date, datetime
from typing import Any, Iterable, Sequence

from alycante.exceptions import ValidationError
from alycante.i18n import _

from .recurrence import period_bounds as calendar_period_bounds

KIND_EXPENSE = "expense"
KIND_INCOME = "income"
KIND_TRANSFER = "transfer"

PERIODICITY_MONTHLY = "monthly"
PERIODICITY_QUARTERLY = "quarterly"
PERIODICITY_YEARLY = "yearly"

ACCOUNT_TYPES = [
    ("checking", "Checking"),
    ("savings", "Savings"),
    ("cash", "Cash"),
    ("credit_card", "Credit Card"),
    ("investment", "Investment"),
]

ENVELOPE_KINDS = [
    (KIND_EXPENSE, "Expense"),
    (KIND_INCOME, "Income"),
]

TRANSACTION_KINDS = [
    (KIND_EXPENSE, "Expense"),
    (KIND_INCOME, "Income"),
    (KIND_TRANSFER, "Transfer"),
]

PERIODICITIES = [
    (PERIODICITY_MONTHLY, "Monthly"),
    (PERIODICITY_QUARTERLY, "Quarterly"),
    (PERIODICITY_YEARLY, "Yearly"),
]

FREQUENCIES = [
    ("weekly", "Weekly"),
    (PERIODICITY_MONTHLY, "Monthly"),
    (PERIODICITY_QUARTERLY, "Quarterly"),
    (PERIODICITY_YEARLY, "Yearly"),
]


def as_int_id(value: Any) -> int | None:
    if value is None or value is False or value == "":
        return None
    if isinstance(value, dict):
        return as_int_id(value.get("id"))
    return int(value)


def as_date(value: Any) -> date | None:
    if value is None or value is False or value == "":
        return None
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    if isinstance(value, str):
        return date.fromisoformat(value[:10])
    raise ValidationError(_("Invalid date value: %(value)r.") % {"value": value})


def default_today(_record: Any = None) -> date:
    return date.today()


def round_amount(value: Any) -> float:
    return round(float(value or 0.0), 2)


def stored_ids(ids: Iterable[Any]) -> list[int]:
    result: list[int] = []
    for item in ids:
        parsed = as_int_id(item)
        if parsed is not None and parsed > 0:
            result.append(parsed)
    return result


def period_bounds(day: date, periodicity: str | None) -> tuple[date, date]:
    """Return inclusive ``(date_start, date_end)`` for *day* and *periodicity*."""
    resolved = as_date(day) or date.today()
    return calendar_period_bounds(resolved, periodicity)


def validate_amount(amount: Any) -> None:
    if amount is None or amount == "":
        return
    if float(amount) < 0:
        raise ValidationError(_("Amount cannot be negative."))


def validate_kind_counterpart(
    kind: Any,
    counterpart_id: Any,
    account_id: Any = None,
) -> None:
    if not kind:
        return
    counterpart = as_int_id(counterpart_id)
    source = as_int_id(account_id)
    if kind == KIND_TRANSFER:
        if counterpart is None:
            raise ValidationError(_("A transfer requires a counterpart account."))
        if source is not None and counterpart == source:
            raise ValidationError(
                _("The counterpart account must differ from the source account.")
            )
        return
    if counterpart is not None:
        raise ValidationError(_("A counterpart account is only allowed on transfers."))


def grouped_sum(
    env: Any,
    table: str,
    group_field: str,
    value_field: str,
    ids: Sequence[int],
    extra_where: str = "",
    extra_params: Sequence[Any] | None = None,
) -> dict[int, float]:
    """Return ``{group_id: sum(value_field)}`` for rows matching *ids*."""
    if not ids:
        return {}
    placeholders = ", ".join("%s" for _ in ids)
    query = (
        f'SELECT "{group_field}" AS gid, COALESCE(SUM("{value_field}"), 0) AS total '
        f'FROM "{table}" '
        f'WHERE "{group_field}" IN ({placeholders}){extra_where} '
        f'GROUP BY "{group_field}"'
    )
    params: list[Any] = [*ids, *(extra_params or ())]
    with env.cr.cursor() as cursor:
        cursor.execute(query, params)
        rows = cursor.fetchall() or []
    totals: dict[int, float] = {}
    for row in rows:
        group_id = as_int_id(row.get("gid"))
        if group_id is None:
            continue
        totals[group_id] = round_amount(row.get("total"))
    return totals
