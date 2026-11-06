from __future__ import annotations

from alycante.decorators import depends
from alycante.orm import Model, fields

from .common import ACCOUNT_TYPES, KIND_TRANSFER, grouped_sum, round_amount, stored_ids


class Account(Model):
    _name = "budget.account"
    _description = "Budget Account"

    name = fields.Char(required=True)
    account_type = fields.Selection(
        ACCOUNT_TYPES,
        required=True,
        default="checking",
        string="Type",
    )
    bank_name = fields.Char(string="Bank")
    initial_balance = fields.Float(default=0.0, string="Initial Balance")
    savings_goal = fields.Float(string="Savings Goal")
    color = fields.Char(string="Color")
    active = fields.Boolean(default=True)
    transaction_ids = fields.One2Many(
        "budget.transaction",
        inverse="account_id",
        string="Transactions",
    )
    balance = fields.Float(compute="_compute_balance")
    savings_progress = fields.Float(
        compute="_compute_savings_progress",
        string="Savings Progress",
    )

    @depends("initial_balance")
    def _compute_balance(self) -> None:
        ids = stored_ids(self.ids)
        outgoing = grouped_sum(
            self.env,
            "budget_transaction",
            "account_id",
            "signed_amount",
            ids,
        )
        incoming = grouped_sum(
            self.env,
            "budget_transaction",
            "counterpart_account_id",
            "amount",
            ids,
            extra_where=' AND "kind" = %s',
            extra_params=[KIND_TRANSFER],
        )
        for account in self:
            account_id = int(account.id) if account.id and int(account.id) > 0 else 0
            account.balance = round_amount(
                (account.initial_balance or 0.0)
                + outgoing.get(account_id, 0.0)
                + incoming.get(account_id, 0.0)
            )

    @depends("savings_goal", "balance")
    def _compute_savings_progress(self) -> None:
        for account in self:
            goal = account.savings_goal or 0.0
            if goal <= 0:
                account.savings_progress = 0.0
                continue
            account.savings_progress = round_amount(
                100.0 * (account.balance or 0.0) / goal
            )
