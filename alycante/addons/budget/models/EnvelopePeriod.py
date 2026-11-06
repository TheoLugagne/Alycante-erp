from __future__ import annotations

from typing import Any

from alycante.decorators import depends
from alycante.orm import Model, fields

from .common import (
    as_date,
    as_int_id,
    grouped_sum,
    period_bounds,
    round_amount,
    stored_ids,
)


class EnvelopePeriod(Model):
    _name = "budget.envelope.period"
    _description = "Budget Envelope Period"
    _order = "date_start desc, id desc"

    envelope_id = fields.Many2One(
        "budget.envelope",
        required=True,
        ondelete="cascade",
        index=True,
        string="Envelope",
    )
    date_start = fields.Date(required=True, string="Start Date")
    date_end = fields.Date(required=True, string="End Date")
    amount_planned = fields.Float(required=True, string="Planned Amount")
    name = fields.Char(compute="_compute_name", store=True)
    amount_actual = fields.Float(compute="_compute_amount_actual", string="Actual Amount")
    amount_remaining = fields.Float(
        compute="_compute_amount_remaining",
        string="Remaining Amount",
    )
    consumption_percent = fields.Float(
        compute="_compute_consumption_percent",
        string="Consumption Percent",
    )

    @classmethod
    def get_or_create_for(cls, env: Any, envelope_id: Any, day: Any) -> int | None:
        """Return the period covering *day* for *envelope_id*, creating it if needed."""
        envelope_id = as_int_id(envelope_id)
        day = as_date(day)
        if envelope_id is None or day is None:
            return None

        envelope = env["budget.envelope"].browse(envelope_id)
        rows = envelope.read(["periodicity", "amount_planned"]) if envelope else []
        if not rows:
            return None

        date_start, date_end = period_bounds(day, rows[0].get("periodicity"))
        existing = env[cls._name].search(
            [
                ("envelope_id", "=", envelope_id),
                ("date_start", "=", date_start),
            ],
            limit=1,
        )
        if existing:
            return int(existing.id)

        created = env[cls._name].create(
            {
                "envelope_id": envelope_id,
                "date_start": date_start,
                "date_end": date_end,
                "amount_planned": round_amount(rows[0].get("amount_planned")),
            }
        )
        return int(created.id)

    @depends("envelope_id", "date_start")
    def _compute_name(self) -> None:
        envelope_ids = [
            as_int_id(period.envelope_id)
            for period in self
            if as_int_id(period.envelope_id)
        ]
        names: dict[int, str] = {}
        unique_ids = [item for item in dict.fromkeys(envelope_ids) if item is not None]
        if unique_ids:
            for row in self.env["budget.envelope"].browse(unique_ids).read(["id", "name"]):
                names[int(row["id"])] = row.get("name") or ""
        for period in self:
            envelope_name = names.get(as_int_id(period.envelope_id) or 0, "")
            start = as_date(period.date_start)
            suffix = start.strftime("%Y-%m") if start else ""
            if envelope_name and suffix:
                period.name = f"{envelope_name} — {suffix}"
            else:
                period.name = envelope_name or suffix or None

    @depends("envelope_id", "date_start", "date_end")
    def _compute_amount_actual(self) -> None:
        ids = stored_ids(self.ids)
        totals = grouped_sum(
            self.env,
            "budget_transaction",
            "envelope_period_id",
            "amount",
            ids,
            extra_where=' AND "kind" != %s',
            extra_params=["transfer"],
        )
        for period in self:
            period_id = int(period.id) if period.id and int(period.id) > 0 else 0
            period.amount_actual = round_amount(totals.get(period_id, 0.0))

    @depends("amount_actual", "amount_planned")
    def _compute_amount_remaining(self) -> None:
        for period in self:
            period.amount_remaining = round_amount(
                (period.amount_planned or 0.0) - (period.amount_actual or 0.0)
            )

    @depends("amount_actual", "amount_planned")
    def _compute_consumption_percent(self) -> None:
        for period in self:
            planned = period.amount_planned or 0.0
            if planned <= 0:
                period.consumption_percent = 0.0
                continue
            period.consumption_percent = round_amount(
                100.0 * (period.amount_actual or 0.0) / planned
            )
