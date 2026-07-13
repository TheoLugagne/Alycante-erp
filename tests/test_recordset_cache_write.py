"""Tests for Recordset cache-only field assignment (onchange draft + compute)."""

from __future__ import annotations

from typing import Any
from unittest.mock import MagicMock

import pytest

from alycante.decorators import depends
from alycante.exceptions import AlycanteError
from alycante.orm import Model, fields
from alycante.orm.models import ModelRegistry, Recordset


def _make_env(reg: ModelRegistry) -> MagicMock:
    env = MagicMock()
    env.registry = reg
    env.cache = {}
    return env


def test_draft_assignment_updates_cache_only() -> None:
    reg = ModelRegistry()

    class Order(Model):
        _name = "test.order"
        _registry = reg

        name = fields.Char()
        quantity = fields.Integer()

    reg.resolve_inheritance()
    env = _make_env(reg)
    record = Recordset(env, Order, (-1,), draft=True)
    record.name = "Draft order"
    record.quantity = 3

    assert record._cache_get(-1, "name") == "Draft order"
    assert record._cache_get(-1, "quantity") == 3
    assert record.name == "Draft order"
    assert record.quantity == 3


def test_draft_assignment_does_not_hit_database() -> None:
    reg = ModelRegistry()

    class Order(Model):
        _name = "test.order"
        _registry = reg

        name = fields.Char()

    reg.resolve_inheritance()
    env = _make_env(reg)
    env.cr = MagicMock()
    record = Recordset(env, Order, (42,), draft=True)
    record.name = "Cached only"

    env.cr.cursor.assert_not_called()
    assert record._cache_get(42, "name") == "Cached only"


def test_non_draft_stored_field_assignment_raises() -> None:
    reg = ModelRegistry()

    class Order(Model):
        _name = "test.order"
        _registry = reg

        name = fields.Char()

    reg.resolve_inheritance()
    env = _make_env(reg)
    record = Recordset(env, Order, (1,))

    with pytest.raises(AlycanteError, match="use write\\(\\)"):
        record.name = "Direct"


def test_computed_field_assignment_updates_cache_only() -> None:
    reg = ModelRegistry()

    class Order(Model):
        _name = "test.order"
        _registry = reg

        quantity = fields.Integer()
        amount = fields.Float(compute="_compute_amount")

        @depends("quantity")
        def _compute_amount(self) -> None:
            pass

    reg.resolve_inheritance()
    env = _make_env(reg)
    record = Recordset(env, Order, (1,))
    record.amount = 42.5

    assert record._cache_get(1, "amount") == 42.5
    assert record.amount == 42.5


def test_stored_computed_field_assignment_updates_cache_only() -> None:
    reg = ModelRegistry()

    class Order(Model):
        _name = "test.order"
        _registry = reg

        quantity = fields.Integer()
        amount = fields.Float(compute="_compute_amount", store=True)

        @depends("quantity")
        def _compute_amount(self) -> None:
            pass

    reg.resolve_inheritance()
    env = _make_env(reg)
    env.cr = MagicMock()
    record = Recordset(env, Order, (1,))
    record.amount = 99.0

    env.cr.cursor.assert_not_called()
    assert record._cache_get(1, "amount") == 99.0


def test_non_stored_field_assignment_updates_cache_on_real_recordset() -> None:
    reg = ModelRegistry()

    class Order(Model):
        _name = "test.order"
        _registry = reg

        note = fields.Char(store=False)

    reg.resolve_inheritance()
    env = _make_env(reg)
    record = Recordset(env, Order, (1,))
    record.note = "Transient"

    assert record._cache_get(1, "note") == "Transient"


def test_compute_loop_propagates_cache_writes() -> None:
    reg = ModelRegistry()

    class Order(Model):
        _name = "test.order"
        _registry = reg

        quantity = fields.Integer()
        amount = fields.Float(compute="_compute_amount", store=True)

        @depends("quantity")
        def _compute_amount(self) -> None:
            pass

    reg.resolve_inheritance()
    env = _make_env(reg)
    recordset = Recordset(env, Order, (1, 2))

    for order in recordset:
        order.amount = float(order.id * 10)

    assert recordset._cache_get(1, "amount") == 10.0
    assert recordset._cache_get(2, "amount") == 20.0


def test_id_assignment_raises() -> None:
    reg = ModelRegistry()

    class Order(Model):
        _name = "test.order"
        _registry = reg

        name = fields.Char()

    reg.resolve_inheritance()
    env = _make_env(reg)
    record = Recordset(env, Order, (1,), draft=True)

    with pytest.raises(AlycanteError, match="id field cannot be assigned"):
        record.id = 2


def test_unknown_field_raises_attribute_error() -> None:
    reg = ModelRegistry()

    class Order(Model):
        _name = "test.order"
        _registry = reg

        name = fields.Char()

    reg.resolve_inheritance()
    env = _make_env(reg)
    record = Recordset(env, Order, (1,), draft=True)

    with pytest.raises(AttributeError, match="no attribute 'missing'"):
        record.missing = "x"
