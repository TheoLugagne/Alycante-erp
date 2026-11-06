"""Tests for signed amounts, account balances, and period actuals."""

from __future__ import annotations

import re
from typing import Any
from unittest.mock import MagicMock

from alycante.addons.budget.models.Account import Account
from alycante.addons.budget.models.EnvelopePeriod import EnvelopePeriod
from alycante.addons.budget.models.Transaction import Transaction
from alycante.orm.models import Recordset


_SUM_QUERY = re.compile(
    r'SELECT "(?P<group>[^"]+)" AS gid, COALESCE\(SUM\("(?P<value>[^"]+)"\), 0\) AS total '
    r'FROM "(?P<table>[^"]+)" '
    r'WHERE "(?P<where_field>[^"]+)" IN \((?P<placeholders>[^)]+)\)'
    r"(?P<extra>.*) "
    r'GROUP BY "(?P=group)"',
    re.DOTALL,
)
_KIND_FILTER = re.compile(r'AND "(?P<field>[^"]+)" (?P<op>=|!=) %s')


class SumCursor:
    """In-memory cursor that answers ``grouped_sum`` queries."""

    def __init__(self, tables: dict[str, dict[int, dict[str, Any]]]) -> None:
        self.tables = tables
        self._result: list[dict[str, Any]] = []

    def execute(self, query: str, params: Any = None) -> None:
        params = list(params or [])
        compact = " ".join(query.split())
        match = _SUM_QUERY.search(compact)
        assert match is not None, compact
        group = match.group("group")
        value_field = match.group("value")
        table = match.group("table")
        placeholder_count = match.group("placeholders").count("%s")
        ids = [int(item) for item in params[:placeholder_count]]
        extra_params = params[placeholder_count:]
        extra = match.group("extra") or ""
        kind_match = _KIND_FILTER.search(extra)

        totals: dict[int, float] = {}
        for row in self.tables.get(table, {}).values():
            group_id = row.get(group)
            if group_id not in ids:
                continue
            if kind_match:
                kind_value = extra_params[0]
                actual = row.get(kind_match.group("field"))
                if kind_match.group("op") == "=" and actual != kind_value:
                    continue
                if kind_match.group("op") == "!=" and actual == kind_value:
                    continue
            totals[int(group_id)] = totals.get(int(group_id), 0.0) + float(
                row.get(value_field) or 0.0
            )
        self._result = [{"gid": group_id, "total": total} for group_id, total in totals.items()]

    def fetchall(self) -> list[dict[str, Any]]:
        return list(self._result)

    def fetchone(self) -> dict[str, Any] | None:
        return self._result[0] if self._result else None


def _env_with_tables(
    tables: dict[str, dict[int, dict[str, Any]]],
) -> MagicMock:
    env = MagicMock()
    env.cache = {}
    env.uid = 1
    env.cr.cursor.return_value.__enter__.return_value = SumCursor(tables)
    return env


def test_signed_amount_is_negative_for_expense_and_transfer() -> None:
    env = MagicMock()
    env.cache = {}
    records = Recordset(env, Transaction, (1, 2, 3))
    records._cache_set(1, "amount", 50.0)
    records._cache_set(1, "kind", "expense")
    records._cache_set(2, "amount", 80.0)
    records._cache_set(2, "kind", "income")
    records._cache_set(3, "amount", 25.5)
    records._cache_set(3, "kind", "transfer")

    Transaction._compute_signed_amount(records)

    assert records._cache_get(1, "signed_amount") == -50.0
    assert records._cache_get(2, "signed_amount") == 80.0
    assert records._cache_get(3, "signed_amount") == -25.5


def test_account_balance_debits_source_and_credits_transfer_destination() -> None:
    checking_id = 10
    savings_id = 20
    tables = {
        "budget_transaction": {
            1: {
                "account_id": checking_id,
                "counterpart_account_id": None,
                "kind": "expense",
                "amount": 40.0,
                "signed_amount": -40.0,
            },
            2: {
                "account_id": checking_id,
                "counterpart_account_id": None,
                "kind": "income",
                "amount": 200.0,
                "signed_amount": 200.0,
            },
            3: {
                "account_id": checking_id,
                "counterpart_account_id": savings_id,
                "kind": "transfer",
                "amount": 100.0,
                "signed_amount": -100.0,
            },
        }
    }
    env = _env_with_tables(tables)
    accounts = Recordset(env, Account, (checking_id, savings_id))
    accounts._cache_set(checking_id, "initial_balance", 1000.0)
    accounts._cache_set(savings_id, "initial_balance", 0.0)

    Account._compute_balance(accounts)

    assert accounts._cache_get(checking_id, "balance") == 1060.0
    assert accounts._cache_get(savings_id, "balance") == 100.0


def test_period_amount_actual_sums_non_transfer_transactions() -> None:
    period_id = 7
    other_period_id = 8
    tables = {
        "budget_transaction": {
            1: {
                "envelope_period_id": period_id,
                "kind": "expense",
                "amount": 50.0,
            },
            2: {
                "envelope_period_id": period_id,
                "kind": "expense",
                "amount": 30.0,
            },
            3: {
                "envelope_period_id": period_id,
                "kind": "transfer",
                "amount": 999.0,
            },
            4: {
                "envelope_period_id": other_period_id,
                "kind": "expense",
                "amount": 12.0,
            },
        }
    }
    env = _env_with_tables(tables)
    periods = Recordset(env, EnvelopePeriod, (period_id, other_period_id))

    EnvelopePeriod._compute_amount_actual(periods)

    assert periods._cache_get(period_id, "amount_actual") == 80.0
    assert periods._cache_get(other_period_id, "amount_actual") == 12.0
