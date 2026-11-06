from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from alycante.decorators import depends, onchange
from alycante.orm import Model, fields

from .EnvelopePeriod import EnvelopePeriod
from .common import (
    KIND_INCOME,
    KIND_TRANSFER,
    TRANSACTION_KINDS,
    as_date,
    as_int_id,
    default_today,
    round_amount,
    validate_amount,
    validate_kind_counterpart,
)

_PERIOD_FIELDS = ("kind", "envelope_id", "date")


class Transaction(Model):
    _name = "budget.transaction"
    _description = "Budget Transaction"
    _order = "date desc, id desc"

    name = fields.Char(required=True)
    date = fields.Date(required=True, default=default_today, index=True)
    amount = fields.Float(required=True)
    kind = fields.Selection(TRANSACTION_KINDS, required=True, string="Kind")
    account_id = fields.Many2One(
        "budget.account",
        required=True,
        ondelete="restrict",
        index=True,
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
        index=True,
        string="Envelope",
    )
    envelope_period_id = fields.Many2One(
        "budget.envelope.period",
        ondelete="set null",
        readonly=True,
        index=True,
        string="Envelope Period",
    )
    recurring_payment_id = fields.Many2One(
        "budget.recurring.payment",
        ondelete="set null",
        string="Recurring Payment",
    )
    note = fields.Text()
    signed_amount = fields.Float(
        compute="_compute_signed_amount",
        store=True,
        string="Signed Amount",
    )

    @depends("amount", "kind")
    def _compute_signed_amount(self) -> None:
        for transaction in self:
            amount = round_amount(transaction.amount)
            if transaction.kind == KIND_INCOME:
                transaction.signed_amount = amount
            else:
                transaction.signed_amount = -amount

    @onchange("envelope_id")
    def _onchange_envelope_id(self) -> None:
        for transaction in self:
            envelope_id = as_int_id(transaction.envelope_id)
            if envelope_id is None:
                continue
            rows = transaction.env["budget.envelope"].browse(envelope_id).read(["kind"])
            if not rows:
                continue
            kind = rows[0].get("kind")
            if kind:
                transaction.kind = kind

    def create(self, vals: dict[str, Any]) -> Any:
        vals = dict(vals)
        type(self)._prepare_transaction_vals(self.env, vals)
        return super().create(vals)

    @classmethod
    def _check_write(cls, recordset: Any, vals: dict[str, Any]) -> None:
        watched = ("kind", "counterpart_account_id", "account_id", "amount")
        if not any(key in vals for key in watched):
            return
        rows = recordset.read(["kind", "counterpart_account_id", "account_id", "amount"])
        for row in rows:
            kind = vals["kind"] if "kind" in vals else row.get("kind")
            counterpart = (
                vals["counterpart_account_id"]
                if "counterpart_account_id" in vals
                else row.get("counterpart_account_id")
            )
            account_id = vals["account_id"] if "account_id" in vals else row.get("account_id")
            amount = vals["amount"] if "amount" in vals else row.get("amount")
            validate_amount(amount)
            validate_kind_counterpart(kind, counterpart, account_id)

    @classmethod
    def _on_write(cls, recordset: Any, vals: dict[str, Any]) -> None:
        if not any(key in vals for key in _PERIOD_FIELDS):
            return
        rows = recordset.read(
            ["id", "kind", "envelope_id", "date", "envelope_period_id"]
        )
        for row in rows:
            updates = cls._period_column_updates(recordset.env, row)
            if updates:
                cls._store_period_columns(recordset.env, int(row["id"]), updates)

    @classmethod
    def _prepare_transaction_vals(cls, env: Any, vals: dict[str, Any]) -> None:
        validate_amount(vals.get("amount"))
        validate_kind_counterpart(
            vals.get("kind"),
            vals.get("counterpart_account_id"),
            vals.get("account_id"),
        )
        if vals.get("kind") == KIND_TRANSFER:
            vals["envelope_id"] = None
            vals["envelope_period_id"] = None
            return
        envelope_id = as_int_id(vals.get("envelope_id"))
        day = as_date(vals.get("date")) or default_today()
        if envelope_id:
            vals["envelope_period_id"] = EnvelopePeriod.get_or_create_for(
                env,
                envelope_id,
                day,
            )
        else:
            vals["envelope_period_id"] = None

    @classmethod
    def _period_column_updates(cls, env: Any, row: dict[str, Any]) -> dict[str, Any]:
        kind = row.get("kind")
        envelope_id = as_int_id(row.get("envelope_id"))
        current_period_id = as_int_id(row.get("envelope_period_id"))
        updates: dict[str, Any] = {}
        if kind == KIND_TRANSFER:
            if envelope_id is not None:
                updates["envelope_id"] = None
            if current_period_id is not None:
                updates["envelope_period_id"] = None
            return updates

        desired = None
        if envelope_id is not None and row.get("date"):
            desired = EnvelopePeriod.get_or_create_for(env, envelope_id, row.get("date"))
        if current_period_id != desired:
            updates["envelope_period_id"] = desired
        return updates

    @classmethod
    def _store_period_columns(
        cls,
        env: Any,
        record_id: int,
        updates: dict[str, Any],
    ) -> None:
        table = cls._table
        if not table or not updates:
            return
        assignments = [f'"{name}" = %s' for name in updates]
        assignments.extend(['"write_uid" = %s', '"write_date" = %s'])
        now = datetime.now(timezone.utc).replace(tzinfo=None)
        params = [*updates.values(), env.uid, now, int(record_id)]
        with env.cr.cursor() as cursor:
            cursor.execute(
                f'UPDATE "{table}" SET {", ".join(assignments)} WHERE id = %s',
                params,
            )
        env.cr.commit()
        env[cls._name].browse(int(record_id))._cache_update(int(record_id), updates)
