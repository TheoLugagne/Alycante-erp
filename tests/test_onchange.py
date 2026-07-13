"""Tests for onchange handler registry and run_onchange()."""

from __future__ import annotations

from typing import Any
from unittest.mock import MagicMock

import pytest

from alycante.decorators import depends, onchange
from alycante.exceptions import AlycanteError
from alycante.orm import Model, fields
from alycante.orm.models import ModelRegistry
from alycante.orm.onchange import (
    DRAFT_NEW_ID,
    build_onchange_draft,
    run_onchange,
)

def _make_env(reg: ModelRegistry) -> MagicMock:
    env = MagicMock()
    env.registry = reg
    env.cache = {}
    return env


def test_validate_onchange_handlers_builds_trigger_registry() -> None:
    reg = ModelRegistry()

    class Order(Model):
        _name = "test.order"
        _registry = reg

        quantity = fields.Integer()
        unit_price = fields.Float()

        @onchange("quantity", "unit_price")
        def _onchange_amount(self) -> None:
            pass

    reg.resolve_inheritance()
    order = reg.get("test.order")

    assert order._onchange_triggers == {
        "quantity": ["_onchange_amount"],
        "unit_price": ["_onchange_amount"],
    }
    assert "_onchange_amount" in order._onchange_methods


def test_validate_onchange_handlers_rejects_unknown_trigger_field() -> None:
    reg = ModelRegistry()

    class Order(Model):
        _name = "test.order"
        _registry = reg

        @onchange("missing")
        def _onchange_missing(self) -> None:
            pass

    with pytest.raises(AlycanteError, match="unknown trigger field 'missing'"):
        reg.resolve_inheritance()


def test_validate_onchange_handlers_rejects_extra_parameters() -> None:
    reg = ModelRegistry()

    class Order(Model):
        _name = "test.order"
        _registry = reg

        name = fields.Char()

        @onchange("name")
        def _onchange_name(self, extra: str) -> None:
            pass

    with pytest.raises(AlycanteError, match="must only accept 'self'"):
        reg.resolve_inheritance()


def test_build_onchange_draft_create_uses_synthetic_id() -> None:
    reg = ModelRegistry()

    class Order(Model):
        _name = "test.order"
        _registry = reg

        name = fields.Char()

    reg.resolve_inheritance()
    env = _make_env(reg)
    draft = build_onchange_draft(env, Order, {"name": "Draft"}, record_id=None)

    assert draft._draft is True
    assert draft._ids == (DRAFT_NEW_ID,)
    assert draft._cache_get(DRAFT_NEW_ID, "name") == "Draft"


def test_run_onchange_returns_handler_patch() -> None:
    reg = ModelRegistry()

    class Order(Model):
        _name = "test.order"
        _registry = reg

        quantity = fields.Integer()
        unit_price = fields.Float()
        note = fields.Char()

        @onchange("quantity", "unit_price")
        def _onchange_amount(self) -> None:
            for order in self:
                order.note = f"{order.quantity or 0}x{order.unit_price or 0}"

    reg.resolve_inheritance()
    env = _make_env(reg)
    patch = run_onchange(
        env,
        "test.order",
        "quantity",
        {"quantity": 2, "unit_price": 5.0},
    )

    assert patch == {"note": "2x5.0"}


def test_run_onchange_recomputes_computed_fields() -> None:
    reg = ModelRegistry()

    class Order(Model):
        _name = "test.order"
        _registry = reg

        quantity = fields.Integer()
        unit_price = fields.Float()
        amount = fields.Float(compute="_compute_amount")

        @depends("quantity", "unit_price")
        def _compute_amount(self) -> None:
            for order in self:
                order.amount = float((order.quantity or 0) * (order.unit_price or 0))

    reg.resolve_inheritance()
    env = _make_env(reg)
    patch = run_onchange(
        env,
        "test.order",
        "quantity",
        {"quantity": 3, "unit_price": 4.0},
    )

    assert patch == {"amount": 12.0}


def test_run_onchange_rejects_stored_readonly_patch() -> None:
    reg = ModelRegistry()

    class Order(Model):
        _name = "test.order"
        _registry = reg

        quantity = fields.Integer()
        code = fields.Char(readonly=True)

        @onchange("quantity")
        def _onchange_code(self) -> None:
            for order in self:
                order.code = "AUTO"

    reg.resolve_inheritance()
    env = _make_env(reg)

    with pytest.raises(
        AlycanteError,
        match="Cannot update readonly field 'code' via onchange\\.",
    ):
        run_onchange(env, "test.order", "quantity", {"quantity": 1})


def test_run_onchange_allows_computed_readonly_patch() -> None:
    reg = ModelRegistry()

    class Order(Model):
        _name = "test.order"
        _registry = reg

        quantity = fields.Integer()
        amount = fields.Float(compute="_compute_amount")

        @depends("quantity")
        def _compute_amount(self) -> None:
            for order in self:
                order.amount = float(order.quantity or 0)

    reg.resolve_inheritance()
    env = _make_env(reg)
    patch = run_onchange(env, "test.order", "quantity", {"quantity": 7})

    assert patch == {"amount": 7.0}


def test_run_onchange_edit_loads_db_values_before_overlay() -> None:
    reg = ModelRegistry()

    class Order(Model):
        _name = "test.order"
        _registry = reg
        _table = "test_order"

        name = fields.Char()
        quantity = fields.Integer()

    reg.resolve_inheritance()
    env = _make_env(reg)

    rows: dict[int, dict[str, Any]] = {
        5: {"id": 5, "name": "Existing", "quantity": 1},
    }

    class MockCursor:
        def execute(self, query: str, params: Any = None) -> None:
            pass

        def fetchall(self) -> list[dict[str, Any]]:
            return [rows[5]]

    env.cr.cursor.return_value.__enter__.return_value = MockCursor()

    draft = build_onchange_draft(
        env,
        Order,
        {"quantity": 9},
        record_id=5,
    )

    assert draft._cache_get(5, "name") == "Existing"
    assert draft._cache_get(5, "quantity") == 9


def test_run_onchange_without_handlers_still_recomputes() -> None:
    reg = ModelRegistry()

    class Order(Model):
        _name = "test.order"
        _registry = reg

        quantity = fields.Integer()
        amount = fields.Float(compute="_compute_amount")

        @depends("quantity")
        def _compute_amount(self) -> None:
            for order in self:
                order.amount = float((order.quantity or 0) + 1)

    reg.resolve_inheritance()
    env = _make_env(reg)
    patch = run_onchange(env, "test.order", "quantity", {"quantity": 4})

    assert patch == {"amount": 5.0}


def test_run_onchange_rejects_unknown_trigger_field() -> None:
    reg = ModelRegistry()

    class Order(Model):
        _name = "test.order"
        _registry = reg

        name = fields.Char()

    reg.resolve_inheritance()
    env = _make_env(reg)

    with pytest.raises(AlycanteError, match="Unknown onchange trigger field 'missing'"):
        run_onchange(env, "test.order", "missing", {"name": "x"})
