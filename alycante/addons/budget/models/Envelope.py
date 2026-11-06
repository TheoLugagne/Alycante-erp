from __future__ import annotations

from datetime import date

from alycante.decorators import depends
from alycante.orm import Model, fields

from .common import (
    ENVELOPE_KINDS,
    PERIODICITIES,
    PERIODICITY_MONTHLY,
    as_int_id,
    default_today,
    grouped_sum,
    round_amount,
    stored_ids,
)


class Envelope(Model):
    _name = "budget.envelope"
    _description = "Budget Envelope"

    name = fields.Char(required=True)
    kind = fields.Selection(
        ENVELOPE_KINDS,
        required=True,
        default="expense",
        string="Kind",
    )
    periodicity = fields.Selection(
        PERIODICITIES,
        required=True,
        default=PERIODICITY_MONTHLY,
        string="Periodicity",
    )
    amount_planned = fields.Float(required=True, string="Planned Amount")
    start_date = fields.Date(required=True, default=default_today, string="Start Date")
    end_date = fields.Date(string="End Date")
    color = fields.Char(string="Color")
    active = fields.Boolean(default=True)
    period_ids = fields.One2Many(
        "budget.envelope.period",
        inverse="envelope_id",
        string="Periods",
    )
    current_actual = fields.Float(compute="_compute_current_actual", string="Current Actual")
    current_remaining = fields.Float(
        compute="_compute_current_remaining",
        string="Current Remaining",
    )
    current_percent = fields.Float(
        compute="_compute_current_percent",
        string="Current Percent",
    )

    def _current_period_actuals(self) -> dict[int, float]:
        ids = stored_ids(self.ids)
        if not ids:
            return {}
        today = date.today()
        periods = self.env["budget.envelope.period"].search(
            [
                ("envelope_id", "in", ids),
                ("date_start", "<=", today),
                ("date_end", ">=", today),
            ]
        )
        if not periods:
            return {}
        rows = periods.read(["id", "envelope_id"])
        period_ids = [int(row["id"]) for row in rows]
        totals = grouped_sum(
            self.env,
            "budget_transaction",
            "envelope_period_id",
            "amount",
            period_ids,
            extra_where=' AND "kind" != %s',
            extra_params=["transfer"],
        )
        actuals: dict[int, float] = {}
        for row in rows:
            envelope_id = as_int_id(row.get("envelope_id"))
            if envelope_id is None:
                continue
            actuals[envelope_id] = totals.get(int(row["id"]), 0.0)
        return actuals

    @depends("amount_planned", "start_date", "end_date", "periodicity")
    def _compute_current_actual(self) -> None:
        actuals = self._current_period_actuals()
        for envelope in self:
            envelope_id = int(envelope.id) if envelope.id and int(envelope.id) > 0 else 0
            envelope.current_actual = round_amount(actuals.get(envelope_id, 0.0))

    @depends("current_actual", "amount_planned")
    def _compute_current_remaining(self) -> None:
        for envelope in self:
            envelope.current_remaining = round_amount(
                (envelope.amount_planned or 0.0) - (envelope.current_actual or 0.0)
            )

    @depends("current_actual", "amount_planned")
    def _compute_current_percent(self) -> None:
        for envelope in self:
            planned = envelope.amount_planned or 0.0
            if planned <= 0:
                envelope.current_percent = 0.0
                continue
            envelope.current_percent = round_amount(
                100.0 * (envelope.current_actual or 0.0) / planned
            )
