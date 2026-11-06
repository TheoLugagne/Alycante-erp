"""Catch-up services for envelope periods and due recurring payments."""

from __future__ import annotations

from datetime import date, datetime, timedelta, timezone
from typing import Any, Sequence

from .EnvelopePeriod import EnvelopePeriod
from .common import as_date, as_int_id, stored_ids
from .recurrence import next_occurrence, period_bounds

_MAX_PERIOD_STEPS = 240
_MAX_OCCURRENCE_STEPS = 1000
_PAYMENT_FIELDS = [
    "id",
    "name",
    "kind",
    "amount",
    "account_id",
    "counterpart_account_id",
    "envelope_id",
    "frequency",
    "interval",
    "day_of_month",
    "start_date",
    "end_date",
    "next_due_date",
]


def ensure_envelope_periods(env: Any, until: Any) -> int:
    """Create missing envelope periods up to *until*.

    Walks each active envelope from ``start_date`` to ``min(until, end_date)``
    using calendar-aligned windows. Existing periods are left untouched so
    their frozen ``amount_planned`` is preserved. Returns the number of newly
    created ``budget.envelope.period`` rows.
    """
    bound = as_date(until) or date.today()
    created = 0
    envelopes = env["budget.envelope"].search([("active", "=", True)])
    if not envelopes:
        return 0

    rows = envelopes.read(["id", "start_date", "end_date", "periodicity"])
    envelope_ids = [int(row["id"]) for row in rows]
    existing_starts = _existing_period_starts(env, envelope_ids)

    for row in rows:
        envelope_id = int(row["id"])
        start = as_date(row.get("start_date"))
        if start is None:
            continue
        limit = bound
        end_date = as_date(row.get("end_date"))
        if end_date is not None and end_date < limit:
            limit = end_date
        if start > limit:
            continue

        known = existing_starts.setdefault(envelope_id, set())
        cursor = start
        for _ in range(_MAX_PERIOD_STEPS):
            if cursor > limit:
                break
            date_start, date_end = period_bounds(cursor, row.get("periodicity"))
            if date_end < cursor:
                break
            if date_start not in known:
                created_id = EnvelopePeriod.get_or_create_for(env, envelope_id, cursor)
                if created_id:
                    created += 1
                    known.add(date_start)
            cursor = date_end + timedelta(days=1)
    return created


def generate_due_payments(
    env: Any,
    until: Any,
    payment_ids: Sequence[int] | None = None,
) -> int:
    """Materialize due recurring transactions up to *until*.

    Iterates each matching payment from ``next_due_date`` (or ``start_date``)
    through *until*, creating one ``budget.transaction`` per occurrence.
    Already-present ``(recurring_payment_id, date)`` rows are skipped but still
    advance the cursor, so a second call creates nothing. Returns the number
    of newly created transactions.
    """
    bound = as_date(until) or date.today()
    domain = _payment_domain(payment_ids)
    if domain is None:
        return 0

    payments = env["budget.recurring.payment"].search(domain)
    if not payments:
        return 0

    created_total = 0
    for row in payments.read(_PAYMENT_FIELDS):
        created_total += _generate_payment(env, row, bound)
    return created_total


def _payment_domain(payment_ids: Sequence[int] | None) -> list[Any] | None:
    domain: list[Any] = [("active", "=", True)]
    if payment_ids is None:
        domain.append(("auto_generate", "=", True))
        return domain
    ids = stored_ids(payment_ids)
    if not ids:
        return None
    domain.append(("id", "in", ids))
    return domain


def _generate_payment(env: Any, row: dict[str, Any], until: date) -> int:
    payment_id = int(row["id"])
    start = as_date(row.get("start_date"))
    cursor = as_date(row.get("next_due_date")) or start
    if cursor is None:
        return 0

    end_date = as_date(row.get("end_date"))
    limit = until
    if end_date is not None and end_date < limit:
        limit = end_date
    if cursor > limit:
        return 0

    account_id = as_int_id(row.get("account_id"))
    if account_id is None:
        return 0

    frequency = row.get("frequency")
    interval = max(int(row.get("interval") or 1), 1)
    anchor = _day_of_month_anchor(row.get("day_of_month"), start, cursor)
    known_dates = _existing_occurrence_dates(env, payment_id)
    created = 0
    last_generated: date | None = None

    for _ in range(_MAX_OCCURRENCE_STEPS):
        if cursor > limit:
            break
        if cursor not in known_dates:
            env["budget.transaction"].create(
                {
                    "name": row.get("name"),
                    "date": cursor,
                    "amount": row.get("amount"),
                    "kind": row.get("kind"),
                    "account_id": account_id,
                    "counterpart_account_id": as_int_id(row.get("counterpart_account_id")),
                    "envelope_id": as_int_id(row.get("envelope_id")),
                    "recurring_payment_id": payment_id,
                }
            )
            known_dates.add(cursor)
            created += 1
        last_generated = cursor
        nxt = next_occurrence(cursor, frequency, interval, anchor)
        if nxt <= cursor:
            break
        cursor = nxt

    if last_generated is not None:
        _persist_schedule(
            env,
            payment_id,
            next_due_date=cursor,
            last_generated_date=last_generated,
        )
    return created


def _day_of_month_anchor(day_of_month: Any, start: date | None, cursor: date) -> int:
    if day_of_month and int(day_of_month) > 0:
        return int(day_of_month)
    if start is not None:
        return start.day
    return cursor.day


def _existing_period_starts(env: Any, envelope_ids: Sequence[int]) -> dict[int, set[date]]:
    starts: dict[int, set[date]] = {int(envelope_id): set() for envelope_id in envelope_ids}
    if not envelope_ids:
        return starts
    periods = env["budget.envelope.period"].search(
        [("envelope_id", "in", list(envelope_ids))]
    )
    if not periods:
        return starts
    for row in periods.read(["envelope_id", "date_start"]):
        envelope_id = as_int_id(row.get("envelope_id"))
        start = as_date(row.get("date_start"))
        if envelope_id is None or start is None:
            continue
        starts.setdefault(envelope_id, set()).add(start)
    return starts


def _existing_occurrence_dates(env: Any, payment_id: int) -> set[date]:
    transactions = env["budget.transaction"].search(
        [("recurring_payment_id", "=", payment_id)]
    )
    if not transactions:
        return set()
    dates: set[date] = set()
    for row in transactions.read(["date"]):
        day = as_date(row.get("date"))
        if day is not None:
            dates.add(day)
    return dates


def _persist_schedule(
    env: Any,
    payment_id: int,
    *,
    next_due_date: date,
    last_generated_date: date,
) -> None:
    """Write readonly schedule fields; ``Recordset.write()`` would skip them."""
    model = env["budget.recurring.payment"]._model
    table = model._table
    if not table:
        return
    now = datetime.now(timezone.utc).replace(tzinfo=None)
    updates = {
        "next_due_date": next_due_date,
        "last_generated_date": last_generated_date,
    }
    with env.cr.cursor() as cursor:
        cursor.execute(
            f'UPDATE "{table}" SET "next_due_date" = %s, "last_generated_date" = %s, '
            f'"write_uid" = %s, "write_date" = %s WHERE id = %s',
            [next_due_date, last_generated_date, env.uid, now, int(payment_id)],
        )
    env.cr.commit()
    env["budget.recurring.payment"].browse(int(payment_id))._cache_update(
        int(payment_id),
        updates,
    )
