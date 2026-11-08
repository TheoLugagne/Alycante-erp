from __future__ import annotations

from typing import Any

from alycante.exceptions import ValidationError
from alycante.i18n import _
from alycante.orm import Model, fields

from .common import (
    FREQUENCIES,
    KIND_TRANSFER,
    PERIODICITY_MONTHLY,
    TRANSACTION_KINDS,
    as_int_id,
    validate_amount,
    validate_kind_counterpart,
)


class RecurringPayment(Model):
    _name = "budget.recurring.payment"
    _description = "Budget Recurring Payment"
    _order = "next_due_date, id"

    name = fields.Char(required=True)
    kind = fields.Selection(
        TRANSACTION_KINDS,
        required=True,
        default="expense",
        string="Kind",
    )
    amount = fields.Float(required=True)
    account_id = fields.Many2One(
        "budget.account",
        required=True,
        ondelete="restrict",
        string="Account",
    )
    counterpart_account_id = fields.Many2One(
        "budget.account",
        ondelete="restrict",
        string="Counterpart Account",
    )
    envelope_id = fields.Many2One(
        "budget.envelope",
        ondelete="set null",
        string="Envelope",
    )
    frequency = fields.Selection(
        FREQUENCIES,
        required=True,
        default=PERIODICITY_MONTHLY,
        string="Frequency",
    )
    interval = fields.Integer(default=1)
    day_of_month = fields.Integer(string="Day of Month")
    start_date = fields.Date(required=True, string="Start Date")
    end_date = fields.Date(string="End Date")
    next_due_date = fields.Date(readonly=True, string="Next Due Date")
    last_generated_date = fields.Date(readonly=True, string="Last Generated Date")
    auto_generate = fields.Boolean(default=True, string="Auto Generate")
    active = fields.Boolean(default=True)
    transaction_ids = fields.One2Many(
        "budget.transaction",
        inverse="recurring_payment_id",
        string="Transactions",
    )

    def create(self, vals: dict[str, Any]) -> Any:
        vals = dict(vals)
        type(self)._prepare_payment_vals(vals)
        if not vals.get("next_due_date") and vals.get("start_date"):
            vals["next_due_date"] = vals["start_date"]
        return super().create(vals)

    @classmethod
    def _check_write(cls, recordset: Any, vals: dict[str, Any]) -> None:
        watched = ("kind", "counterpart_account_id", "account_id", "amount", "interval")
        if not any(key in vals for key in watched):
            return
        rows = recordset.read(
            ["kind", "counterpart_account_id", "account_id", "amount", "interval"]
        )
        for row in rows:
            kind = vals["kind"] if "kind" in vals else row.get("kind")
            counterpart = (
                vals["counterpart_account_id"]
                if "counterpart_account_id" in vals
                else row.get("counterpart_account_id")
            )
            account_id = vals["account_id"] if "account_id" in vals else row.get("account_id")
            amount = vals["amount"] if "amount" in vals else row.get("amount")
            interval = vals["interval"] if "interval" in vals else row.get("interval")
            cls._validate_interval(interval)
            validate_amount(amount)
            validate_kind_counterpart(kind, counterpart, account_id)

    @classmethod
    def _on_write(cls, recordset: Any, vals: dict[str, Any]) -> None:
        if vals.get("kind") != KIND_TRANSFER:
            return
        rows = recordset.read(["id", "envelope_id"])
        to_clear = [
            int(row["id"])
            for row in rows
            if as_int_id(row.get("envelope_id")) is not None
        ]
        if to_clear:
            recordset.env[cls._name].browse(to_clear).write({"envelope_id": None})

    @classmethod
    def _prepare_payment_vals(cls, vals: dict[str, Any]) -> None:
        cls._validate_interval(vals.get("interval"))
        validate_amount(vals.get("amount"))
        validate_kind_counterpart(
            vals.get("kind"),
            vals.get("counterpart_account_id"),
            vals.get("account_id"),
        )
        if vals.get("kind") == KIND_TRANSFER:
            vals["envelope_id"] = None

    @classmethod
    def _validate_interval(cls, interval: Any) -> None:
        if interval is None or interval == "":
            return
        if int(interval) < 1:
            raise ValidationError(_("Interval must be at least 1."))
