"""Tests for form trigger metadata exposed via the fields API."""

from __future__ import annotations

from alycante.decorators import depends, onchange
from alycante.http.metadata import (
    introspect_model_fields_payload,
    introspect_model_form_triggers,
)
from alycante.orm import Model, fields
from alycante.orm.models import ModelRegistry
from alycante.orm.onchange import validate_onchange_handlers
from alycante.orm.compute import validate_computed_fields


def test_introspect_model_form_triggers_includes_onchange_and_compute() -> None:
    reg = ModelRegistry()

    class Order(Model):
        _name = "test.order"
        _registry = reg

        name = fields.Char()
        quantity = fields.Integer()
        unit_price = fields.Float()
        amount = fields.Float(compute="_compute_amount")

        @onchange("quantity", "unit_price")
        def _onchange_amount(self) -> None:
            pass

        @depends("quantity")
        def _compute_amount(self) -> None:
            for order in self:
                order.amount = float(order.quantity or 0)

    reg.resolve_inheritance()
    validate_onchange_handlers(reg)
    validate_computed_fields(reg)

    triggers = introspect_model_form_triggers(Order)

    assert triggers["onchange"] == ["quantity", "unit_price"]
    assert triggers["compute"] == ["quantity"]


def test_introspect_model_form_triggers_empty_for_plain_model() -> None:
    reg = ModelRegistry()

    class Item(Model):
        _name = "test.item"
        _registry = reg

        name = fields.Char()

    reg.resolve_inheritance()
    validate_onchange_handlers(reg)
    validate_computed_fields(reg)

    triggers = introspect_model_form_triggers(Item)

    assert triggers == {"onchange": [], "compute": []}


def test_introspect_model_fields_payload_includes_form_triggers() -> None:
    import django

    django.setup()

    reg = ModelRegistry()

    class Order(Model):
        _name = "test.order"
        _registry = reg

        quantity = fields.Integer()

        @onchange("quantity")
        def _onchange_quantity(self) -> None:
            pass

    reg.resolve_inheritance()
    validate_onchange_handlers(reg)
    validate_computed_fields(reg)

    payload = introspect_model_fields_payload(Order)

    assert "fields" in payload
    assert "form_triggers" in payload
    assert payload["form_triggers"]["onchange"] == ["quantity"]
    assert payload["form_triggers"]["compute"] == []
