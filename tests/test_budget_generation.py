"""Tests for envelope-period and recurring-payment catch-up services."""

from __future__ import annotations

import re
from datetime import date
from typing import Any
from unittest.mock import MagicMock

from alycante.addons.budget.models.generation import (
    ensure_envelope_periods,
    generate_due_payments,
)


_TABLE_BY_MODEL = {
    "budget.account": "budget_account",
    "budget.envelope": "budget_envelope",
    "budget.envelope.period": "budget_envelope_period",
    "budget.transaction": "budget_transaction",
    "budget.recurring.payment": "budget_recurring_payment",
}
_MODEL_BY_TABLE = {table: model for model, table in _TABLE_BY_MODEL.items()}


class _ModelInfo:
    def __init__(self, table: str) -> None:
        self._table = table


class FakeRecordset:
    """Minimal recordset API used by catch-up services and ``get_or_create_for``."""

    def __init__(self, env: "FakeEnv", model_name: str, ids: list[int] | tuple[int, ...] = ()) -> None:
        self.env = env
        self._model_name = model_name
        self._ids = tuple(ids)
        self._model = _ModelInfo(_TABLE_BY_MODEL[model_name])

    def __bool__(self) -> bool:
        return bool(self._ids)

    @property
    def id(self) -> int:
        return self._ids[0]

    def browse(self, ids: int | list[int]) -> "FakeRecordset":
        if isinstance(ids, int):
            return FakeRecordset(self.env, self._model_name, (ids,))
        return FakeRecordset(self.env, self._model_name, list(ids))

    def search(
        self,
        domain: list[Any] | None = None,
        limit: int | None = None,
        offset: int = 0,
        order: str | None = None,
    ) -> "FakeRecordset":
        del offset, order
        matched = [
            record_id
            for record_id, row in self.env.tables[self._model_name].items()
            if _domain_matches(row, domain or [])
        ]
        if limit is not None:
            matched = matched[: int(limit)]
        return FakeRecordset(self.env, self._model_name, matched)

    def read(self, fields: list[str]) -> list[dict[str, Any]]:
        rows: list[dict[str, Any]] = []
        for record_id in self._ids:
            stored = self.env.tables[self._model_name].get(record_id)
            if stored is None:
                continue
            item = {"id": record_id}
            for name in fields:
                if name == "id":
                    continue
                item[name] = stored.get(name)
            rows.append(item)
        return rows

    def create(self, vals: dict[str, Any]) -> "FakeRecordset":
        record_id = self.env.insert(self._model_name, dict(vals))
        return FakeRecordset(self.env, self._model_name, (record_id,))

    def _cache_update(self, record_id: int, vals: dict[str, Any]) -> None:
        row = self.env.tables[self._model_name].get(int(record_id))
        if row is None:
            return
        row.update(vals)


class FakeCursor:
    def __init__(self, env: "FakeEnv") -> None:
        self.env = env

    def execute(self, query: str, params: Any = None) -> None:
        params = list(params or [])
        compact = " ".join(query.split())
        if not compact.startswith("UPDATE"):
            return
        table = compact.split('"', 2)[1]
        model_name = _MODEL_BY_TABLE[table]
        set_part, _where = compact.split(" WHERE ", 1)
        names = [
            name
            for name in re.findall(r'"([^"]+)"', set_part.split(" SET ", 1)[1])
            if name not in {"write_uid", "write_date"}
        ]
        record_id = int(params[-1])
        row = self.env.tables[model_name].get(record_id)
        if row is None:
            return
        for name, value in zip(names, params[: len(names)], strict=True):
            row[name] = value

    def fetchone(self) -> None:
        return None

    def fetchall(self) -> list[dict[str, Any]]:
        return []


class FakeEnv:
    def __init__(self) -> None:
        self.tables: dict[str, dict[int, dict[str, Any]]] = {
            name: {} for name in _TABLE_BY_MODEL
        }
        self._next_id = 1
        self.uid = 1
        self.cr = MagicMock()
        self.cr.cursor.return_value.__enter__.return_value = FakeCursor(self)
        self.cr.commit.return_value = None

    def __getitem__(self, model_name: str) -> FakeRecordset:
        return FakeRecordset(self, model_name)

    def insert(self, model_name: str, vals: dict[str, Any]) -> int:
        record_id = self._next_id
        self._next_id += 1
        row = {"id": record_id, **vals}
        self.tables[model_name][record_id] = row
        return record_id


def _domain_matches(row: dict[str, Any], domain: list[Any]) -> bool:
    for term in domain:
        if isinstance(term, str):
            continue
        field, operator, value = term
        current = row.get(field)
        if operator == "=":
            if current != value:
                return False
        elif operator == "!=":
            if current == value:
                return False
        elif operator == "in":
            if current not in value:
                return False
        elif operator == "<=":
            if current is None or current > value:
                return False
        elif operator == ">=":
            if current is None or current < value:
                return False
        elif operator == "<":
            if current is None or current >= value:
                return False
        elif operator == ">":
            if current is None or current <= value:
                return False
        else:
            raise AssertionError(f"Unsupported test domain operator: {operator!r}")
    return True


def _add_account(env: FakeEnv, name: str = "Checking") -> int:
    return env.insert(
        "budget.account",
        {"name": name, "account_type": "checking", "active": True},
    )


def _add_envelope(
    env: FakeEnv,
    *,
    name: str = "Courses",
    start_date: date,
    amount_planned: float = 400.0,
    periodicity: str = "monthly",
    end_date: date | None = None,
    active: bool = True,
) -> int:
    return env.insert(
        "budget.envelope",
        {
            "name": name,
            "kind": "expense",
            "periodicity": periodicity,
            "amount_planned": amount_planned,
            "start_date": start_date,
            "end_date": end_date,
            "active": active,
        },
    )


def _add_payment(
    env: FakeEnv,
    *,
    account_id: int,
    start_date: date,
    amount: float = 800.0,
    frequency: str = "monthly",
    interval: int = 1,
    day_of_month: int | None = None,
    next_due_date: date | None = None,
    end_date: date | None = None,
    auto_generate: bool = True,
    active: bool = True,
    envelope_id: int | None = None,
    name: str = "Rent",
) -> int:
    return env.insert(
        "budget.recurring.payment",
        {
            "name": name,
            "kind": "expense",
            "amount": amount,
            "account_id": account_id,
            "counterpart_account_id": None,
            "envelope_id": envelope_id,
            "frequency": frequency,
            "interval": interval,
            "day_of_month": day_of_month,
            "start_date": start_date,
            "end_date": end_date,
            "next_due_date": next_due_date or start_date,
            "last_generated_date": None,
            "auto_generate": auto_generate,
            "active": active,
        },
    )


def test_ensure_envelope_periods_creates_missing_windows() -> None:
    env = FakeEnv()
    envelope_id = _add_envelope(env, start_date=date(2026, 1, 15), amount_planned=400.0)

    created = ensure_envelope_periods(env, date(2026, 3, 10))

    periods = list(env.tables["budget.envelope.period"].values())
    starts = sorted(row["date_start"] for row in periods)
    assert created == 3
    assert starts == [date(2026, 1, 1), date(2026, 2, 1), date(2026, 3, 1)]
    assert {row["date_end"] for row in periods} == {
        date(2026, 1, 31),
        date(2026, 2, 28),
        date(2026, 3, 31),
    }
    assert all(row["amount_planned"] == 400.0 for row in periods)
    assert all(row["envelope_id"] == envelope_id for row in periods)


def test_ensure_envelope_periods_is_idempotent_and_freezes_amount_planned() -> None:
    env = FakeEnv()
    envelope_id = _add_envelope(env, start_date=date(2026, 1, 1), amount_planned=400.0)

    first = ensure_envelope_periods(env, date(2026, 2, 15))
    env.tables["budget.envelope"][envelope_id]["amount_planned"] = 999.0
    second = ensure_envelope_periods(env, date(2026, 2, 15))

    periods = list(env.tables["budget.envelope.period"].values())
    assert first == 2
    assert second == 0
    assert len(periods) == 2
    assert all(row["amount_planned"] == 400.0 for row in periods)


def test_ensure_envelope_periods_respects_end_date_and_skips_inactive() -> None:
    env = FakeEnv()
    _add_envelope(
        env,
        name="Closed",
        start_date=date(2026, 1, 1),
        end_date=date(2026, 1, 31),
    )
    _add_envelope(
        env,
        name="Inactive",
        start_date=date(2026, 1, 1),
        active=False,
    )

    created = ensure_envelope_periods(env, date(2026, 6, 1))

    starts = [row["date_start"] for row in env.tables["budget.envelope.period"].values()]
    assert created == 1
    assert starts == [date(2026, 1, 1)]


def test_generate_due_payments_is_idempotent() -> None:
    env = FakeEnv()
    account_id = _add_account(env)
    _add_payment(
        env,
        account_id=account_id,
        start_date=date(2026, 1, 31),
        day_of_month=31,
        amount=800.0,
    )

    first = generate_due_payments(env, date(2026, 3, 31))
    second = generate_due_payments(env, date(2026, 3, 31))

    transactions = list(env.tables["budget.transaction"].values())
    dates = sorted(row["date"] for row in transactions)
    assert first == 3
    assert second == 0
    assert dates == [date(2026, 1, 31), date(2026, 2, 28), date(2026, 3, 31)]
    assert all(row["amount"] == 800.0 for row in transactions)
    assert all(row["name"] == "Rent" for row in transactions)

    payment = next(iter(env.tables["budget.recurring.payment"].values()))
    assert payment["last_generated_date"] == date(2026, 3, 31)
    assert payment["next_due_date"] == date(2026, 4, 30)


def test_generate_due_payments_skips_existing_occurrence_and_advances() -> None:
    env = FakeEnv()
    account_id = _add_account(env)
    payment_id = _add_payment(
        env,
        account_id=account_id,
        start_date=date(2026, 1, 10),
        next_due_date=date(2026, 1, 10),
    )
    env.insert(
        "budget.transaction",
        {
            "name": "Rent",
            "date": date(2026, 1, 10),
            "amount": 800.0,
            "kind": "expense",
            "account_id": account_id,
            "recurring_payment_id": payment_id,
        },
    )

    created = generate_due_payments(env, date(2026, 2, 10))

    dates = sorted(
        row["date"] for row in env.tables["budget.transaction"].values()
    )
    assert created == 1
    assert dates == [date(2026, 1, 10), date(2026, 2, 10)]


def test_generate_due_payments_honours_auto_generate_and_payment_ids() -> None:
    env = FakeEnv()
    account_id = _add_account(env)
    auto_id = _add_payment(
        env,
        account_id=account_id,
        start_date=date(2026, 1, 5),
        name="Auto",
        auto_generate=True,
    )
    manual_id = _add_payment(
        env,
        account_id=account_id,
        start_date=date(2026, 1, 6),
        name="Manual",
        auto_generate=False,
    )

    auto_only = generate_due_payments(env, date(2026, 1, 6))
    none = generate_due_payments(env, date(2026, 1, 6), payment_ids=[])
    manual = generate_due_payments(env, date(2026, 1, 6), payment_ids=[manual_id])

    names = sorted(row["name"] for row in env.tables["budget.transaction"].values())
    assert auto_only == 1
    assert none == 0
    assert manual == 1
    assert names == ["Auto", "Manual"]
    assert {row["recurring_payment_id"] for row in env.tables["budget.transaction"].values()} == {
        auto_id,
        manual_id,
    }
