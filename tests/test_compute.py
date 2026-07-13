"""Tests for computed field validation and non-stored read recomputation."""

from __future__ import annotations

from typing import Any
from unittest.mock import MagicMock

import pytest

from alycante.decorators import depends
from alycante.exceptions import AlycanteError
from alycante.orm import Model, fields
from alycante.orm.compute import (
    parse_depends_path,
    persist_stored_computed,
    recompute_and_persist,
    recompute_fields,
    recompute_onchange_fields,
    recompute_remote_triggers,
)
from alycante.orm.models import ModelRegistry, Recordset
from alycante.orm.tables import TableManager


def _partner_order_models(reg: ModelRegistry) -> tuple[type[Model], type[Model]]:
    class Partner(Model):
        _name = "test.partner"
        _registry = reg

        name = fields.Char()

    class Order(Model):
        _name = "test.order"
        _registry = reg

        partner_id = fields.Many2One("test.partner")
        partner_label = fields.Char(compute="_compute_partner_label", store=True)

        @depends("partner_id", "partner_id.name")
        def _compute_partner_label(self) -> None:
            for order in self:
                partner_id = order.partner_id
                if not partner_id:
                    order.partner_label = ""
                    continue
                rows = order.env["test.partner"].browse(partner_id).read(["name"])
                order.partner_label = rows[0]["name"] if rows else ""

    return Partner, Order


def _make_partner_order_env(
    reg: ModelRegistry,
    executed: list[tuple[str, Any]],
) -> Any:
    orders: dict[int, dict[str, Any]] = {
        1: {"id": 1, "partner_id": 10, "partner_label": "Acme"},
        2: {"id": 2, "partner_id": 20, "partner_label": "Beta"},
    }
    partners: dict[int, dict[str, Any]] = {
        10: {"id": 10, "name": "Acme"},
        20: {"id": 20, "name": "Beta"},
    }

    class MockCursor:
        def execute(self, query: str, params: Any = None) -> None:
            executed.append((query, params))
            params = list(params or [])

            if "UPDATE" in query and '"test_partner"' in query:
                record_id = int(params[-1])
                if '"name"' in query:
                    partners[record_id]["name"] = params[0]
                return

            if "UPDATE" in query and '"test_order"' in query:
                if '"partner_label"' in query:
                    order_id = int(params[-1])
                    label_index = next(
                        index
                        for index, value in enumerate(params[:-1])
                        if isinstance(value, str)
                    )
                    orders[order_id]["partner_label"] = params[label_index]
                    return
                if '"partner_id"' in query:
                    partner_id = params[0]
                    in_part = query.split("WHERE id IN (", 1)[1].rstrip(")")
                    num_ids = in_part.count("%s")
                    order_ids = params[-num_ids:]
                    for order_id in order_ids:
                        orders[int(order_id)]["partner_id"] = partner_id
                    return

        def fetchall(self) -> list[dict[str, Any]]:
            query, params = executed[-1]
            params = list(params or [])

            if "SELECT" in query and 'FROM "test_order"' in query:
                if 'WHERE "partner_id" IN (' in query:
                    partner_ids = {int(value) for value in params}
                    return [
                        {"id": row["id"]}
                        for row in orders.values()
                        if row.get("partner_id") in partner_ids
                    ]
                order_ids = {int(value) for value in params}
                return [dict(orders[order_id]) for order_id in order_ids if order_id in orders]

            if "SELECT" in query and 'FROM "test_partner"' in query:
                partner_ids = [int(value) for value in params]
                return [dict(partners[partner_id]) for partner_id in partner_ids if partner_id in partners]

            return []

    class MockEnv:
        def __init__(self) -> None:
            self.cr = MagicMock()
            self.cr.cursor.return_value.__enter__.return_value = MockCursor()
            self.uid = 1
            self.registry = reg
            self.cache: dict[str, Any] = {}

        def __getitem__(self, name: str) -> Recordset:
            return reg[name]._recordset(self)

        def __repr__(self) -> str:
            return "MockEnv()"

    return MockEnv()


def _make_env(reg: ModelRegistry, executed: list[tuple[str, Any]] | None = None) -> MagicMock:
    executed = executed if executed is not None else []

    class MockCursor:
        def execute(self, query: str, params: Any = None) -> None:
            executed.append((query, params))

        def fetchall(self) -> list[dict[str, Any]]:
            query, params = executed[-1]
            if "SELECT" in query and 'FROM "test_order"' in query:
                parent_ids = tuple(params) if params is not None else ()
                rows = [
                    {"id": 1, "quantity": 2, "unit_price": 10.0},
                    {"id": 2, "quantity": 3, "unit_price": 5.0},
                ]
                if parent_ids == (1, 2):
                    return rows
                if parent_ids == (1,):
                    return [row for row in rows if row["id"] == 1]
                return []
            return []

    mock_cr = MagicMock()
    mock_cr.cursor.return_value.__enter__.return_value = MockCursor()
    env = MagicMock()
    env.cr = mock_cr
    env.uid = 1
    env.registry = reg
    env.cache = {}
    return env


def _make_write_env(
    reg: ModelRegistry,
    executed: list[tuple[str, Any]],
    *,
    next_id: int = 1,
) -> MagicMock:
    class MockCursor:
        def execute(self, query: str, params: Any = None) -> None:
            executed.append((query, params))

        def fetchone(self) -> dict[str, int]:
            return {"id": next_id}

        def fetchall(self) -> list[dict[str, Any]]:
            query, params = executed[-1]
            if "SELECT" in query and 'FROM "test_order"' in query:
                parent_ids = tuple(params) if params is not None else ()
                rows = [
                    {"id": 1, "quantity": 2, "unit_price": 10.0, "amount": 20.0},
                    {"id": 2, "quantity": 3, "unit_price": 5.0, "amount": 15.0},
                ]
                if parent_ids == (1, 2):
                    return rows
                if parent_ids == (1,):
                    return [row for row in rows if row["id"] == 1]
                if parent_ids == (2,):
                    return [row for row in rows if row["id"] == 2]
                return []
            return []

    mock_cr = MagicMock()
    mock_cr.cursor.return_value.__enter__.return_value = MockCursor()
    env = MagicMock()
    env.cr = mock_cr
    env.uid = 1
    env.registry = reg
    env.cache = {}
    return env


def test_compute_field_defaults_to_non_stored_readonly() -> None:
    field = fields.Float(compute="_compute_amount")
    assert field.compute == "_compute_amount"
    assert field.store is False
    assert field.readonly is True


def test_compute_field_store_true_is_preserved() -> None:
    field = fields.Float(compute="_compute_amount", store=True)
    assert field.store is True
    assert field.readonly is True


def test_non_stored_computed_on_read() -> None:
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
                order.amount = (order.quantity or 0) * (order.unit_price or 0)

    reg.resolve_inheritance()
    executed: list[tuple[str, Any]] = []
    env = _make_env(reg, executed)
    recordset = Recordset(env, Order, (1, 2))
    rows = recordset.read(["quantity", "unit_price", "amount"])

    assert rows == [
        {"id": 1, "quantity": 2, "unit_price": 10.0, "amount": 20.0},
        {"id": 2, "quantity": 3, "unit_price": 5.0, "amount": 15.0},
    ]


def test_recompute_fields_populates_cache() -> None:
    reg = ModelRegistry()

    class Order(Model):
        _name = "test.order"
        _registry = reg

        quantity = fields.Integer()
        amount = fields.Float(compute="_compute_amount")

        @depends("quantity")
        def _compute_amount(self) -> None:
            for order in self:
                order.amount = float((order.quantity or 0) * 2)

    reg.resolve_inheritance()
    env = _make_env(reg)
    recordset = Recordset(env, Order, (1,))
    recordset._cache_set(1, "quantity", 4)

    recompute_fields(recordset, ["amount"])

    assert recordset._cache_get(1, "amount") == 8.0


def test_missing_compute_method_raises() -> None:
    reg = ModelRegistry()

    class Order(Model):
        _name = "test.order"
        _registry = reg

        amount = fields.Float(compute="_compute_amount")

    with pytest.raises(AlycanteError, match="missing compute method"):
        reg.resolve_inheritance()


def test_missing_depends_raises() -> None:
    reg = ModelRegistry()

    class Order(Model):
        _name = "test.order"
        _registry = reg

        quantity = fields.Integer()
        amount = fields.Float(compute="_compute_amount")

        def _compute_amount(self) -> None:
            for order in self:
                order.amount = float(order.quantity or 0)

    with pytest.raises(AlycanteError, match="missing @depends"):
        reg.resolve_inheritance()


def test_unknown_flat_dependency_raises() -> None:
    reg = ModelRegistry()

    class Order(Model):
        _name = "test.order"
        _registry = reg

        amount = fields.Float(compute="_compute_amount")

        @depends("missing")
        def _compute_amount(self) -> None:
            pass

    with pytest.raises(AlycanteError, match="unknown field 'missing'"):
        reg.resolve_inheritance()


def test_multi_hop_dependency_raises() -> None:
    reg = ModelRegistry()

    class Partner(Model):
        _name = "test.partner"
        _registry = reg

        name = fields.Char()

    class Order(Model):
        _name = "test.order"
        _registry = reg

        partner_id = fields.Many2One("test.partner")
        label = fields.Char(compute="_compute_label")

        @depends("partner_id.name.extra")
        def _compute_label(self) -> None:
            pass

    with pytest.raises(AlycanteError, match="Multi-hop"):
        reg.resolve_inheritance()


def test_cyclic_compute_dependencies_raise() -> None:
    reg = ModelRegistry()

    class Order(Model):
        _name = "test.order"
        _registry = reg

        a = fields.Float(compute="_compute_a")
        b = fields.Float(compute="_compute_b")

        @depends("b")
        def _compute_a(self) -> None:
            pass

        @depends("a")
        def _compute_b(self) -> None:
            pass

    with pytest.raises(AlycanteError, match="Cyclic compute dependencies"):
        reg.resolve_inheritance()


def test_stored_computed_field_gets_sql_column() -> None:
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
    columns = TableManager()._column_definitions(Order)
    assert any('"amount"' in column for column in columns)


def test_stored_computed_persist_on_create() -> None:
    reg = ModelRegistry()

    class Order(Model):
        _name = "test.order"
        _registry = reg

        quantity = fields.Integer()
        unit_price = fields.Float()
        amount = fields.Float(compute="_compute_amount", store=True)

        @depends("quantity", "unit_price")
        def _compute_amount(self) -> None:
            for order in self:
                order.amount = (order.quantity or 0) * (order.unit_price or 0)

    reg.resolve_inheritance()
    executed: list[tuple[str, Any]] = []
    env = _make_write_env(reg, executed, next_id=1)

    recordset = Recordset(env, Order)
    recordset.create({"quantity": 2, "unit_price": 10.0})

    amount_updates = [
        (query, params)
        for query, params in executed
        if "UPDATE" in query and '"test_order"' in query and '"amount"' in query
    ]
    assert len(amount_updates) == 1
    _query, params = amount_updates[0]
    assert 20.0 in params
    assert 1 in params


def test_stored_computed_persist_on_write() -> None:
    reg = ModelRegistry()

    class Order(Model):
        _name = "test.order"
        _registry = reg

        quantity = fields.Integer()
        unit_price = fields.Float()
        amount = fields.Float(compute="_compute_amount", store=True)

        @depends("quantity", "unit_price")
        def _compute_amount(self) -> None:
            for order in self:
                order.amount = (order.quantity or 0) * (order.unit_price or 0)

    reg.resolve_inheritance()
    executed: list[tuple[str, Any]] = []
    env = _make_write_env(reg, executed)

    recordset = Recordset(env, Order, (1,))
    recordset.write({"quantity": 4})

    amount_updates = [
        (query, params)
        for query, params in executed
        if "UPDATE" in query and '"test_order"' in query and '"amount"' in query
    ]
    assert len(amount_updates) == 1
    _query, params = amount_updates[0]
    assert 40.0 in params
    assert 1 in params


def test_stored_computed_read_uses_db_value() -> None:
    reg = ModelRegistry()

    class Order(Model):
        _name = "test.order"
        _registry = reg

        quantity = fields.Integer()
        amount = fields.Float(compute="_compute_amount", store=True)

        @depends("quantity")
        def _compute_amount(self) -> None:
            for order in self:
                order.amount = float((order.quantity or 0) * 100)

    reg.resolve_inheritance()
    executed: list[tuple[str, Any]] = []
    env = _make_write_env(reg, executed)
    recordset = Recordset(env, Order, (1,))
    rows = recordset.read(["amount"])

    assert rows == [{"id": 1, "amount": 20.0}]
    recompute_queries = [
        query for query, _params in executed if "UPDATE" in query and '"amount"' in query
    ]
    assert not recompute_queries


def test_recompute_and_persist_updates_cache_and_db() -> None:
    reg = ModelRegistry()

    class Order(Model):
        _name = "test.order"
        _registry = reg

        quantity = fields.Integer()
        amount = fields.Float(compute="_compute_amount", store=True)

        @depends("quantity")
        def _compute_amount(self) -> None:
            for order in self:
                order.amount = float((order.quantity or 0) * 3)

    reg.resolve_inheritance()
    executed: list[tuple[str, Any]] = []
    env = _make_write_env(reg, executed)
    recordset = Recordset(env, Order, (1,))
    recordset._cache_set(1, "quantity", 5)

    recompute_and_persist(recordset, ["amount"])

    assert recordset._cache_get(1, "amount") == 15.0
    amount_updates = [
        (query, params)
        for query, params in executed
        if "UPDATE" in query and '"amount"' in query
    ]
    assert len(amount_updates) == 1
    assert 15.0 in amount_updates[0][1]


def test_recompute_onchange_fields_updates_cache_only() -> None:
    reg = ModelRegistry()

    class Order(Model):
        _name = "test.order"
        _registry = reg

        quantity = fields.Integer()
        amount = fields.Float(compute="_compute_amount", store=True)

        @depends("quantity")
        def _compute_amount(self) -> None:
            for order in self:
                order.amount = float((order.quantity or 0) * 2)

    reg.resolve_inheritance()
    env = _make_write_env(reg, [])
    env.cr = MagicMock()
    recordset = Recordset(env, Order, (-1,), draft=True)
    recordset.quantity = 6

    recompute_onchange_fields(recordset, ["amount"])

    env.cr.cursor.assert_not_called()
    assert recordset._cache_get(-1, "amount") == 12.0


def test_persist_stored_computed_skips_non_stored_fields() -> None:
    reg = ModelRegistry()

    class Order(Model):
        _name = "test.order"
        _registry = reg

        quantity = fields.Integer()
        amount = fields.Float(compute="_compute_amount")
        total = fields.Float(compute="_compute_total", store=True)

        @depends("quantity")
        def _compute_amount(self) -> None:
            pass

        @depends("quantity")
        def _compute_total(self) -> None:
            pass

    reg.resolve_inheritance()
    executed: list[tuple[str, Any]] = []
    env = _make_write_env(reg, executed)
    recordset = Recordset(env, Order, (1,))
    recordset._cache_set(1, "amount", 99.0)
    recordset._cache_set(1, "total", 42.0)

    persist_stored_computed(recordset, ["amount", "total"])

    amount_updates = [
        (query, params)
        for query, params in executed
        if "UPDATE" in query and '"test_order"' in query
    ]
    assert len(amount_updates) == 1
    query, params = amount_updates[0]
    assert '"amount"' not in query
    assert 42.0 in params


def test_dotted_dep_registers_local_and_remote_triggers() -> None:
    reg = ModelRegistry()
    Partner, Order = _partner_order_models(reg)
    reg.resolve_inheritance()

    path = parse_depends_path(Order, "partner_id.name")
    assert path.local_field == "partner_id"
    assert path.remote_field == "name"
    assert path.comodel == "test.partner"

    assert "partner_id" in Order._depends_inverse
    assert "partner_label" in Order._depends_inverse["partner_id"]
    assert Partner._remote_compute_triggers["name"][0].owner_model == "test.order"
    assert Partner._remote_compute_triggers["name"][0].owner_fk == "partner_id"
    assert Partner._remote_compute_triggers["name"][0].computed_field == "partner_label"


def test_dotted_dep_non_many2one_raises() -> None:
    reg = ModelRegistry()

    class Order(Model):
        _name = "test.order"
        _registry = reg

        quantity = fields.Integer()
        label = fields.Char(compute="_compute_label")

        @depends("quantity.name")
        def _compute_label(self) -> None:
            pass

    with pytest.raises(AlycanteError, match="Many2One"):
        reg.resolve_inheritance()


def test_dotted_dep_unknown_comodel_field_raises() -> None:
    reg = ModelRegistry()

    class Partner(Model):
        _name = "test.partner"
        _registry = reg

        name = fields.Char()

    class Order(Model):
        _name = "test.order"
        _registry = reg

        partner_id = fields.Many2One("test.partner")
        label = fields.Char(compute="_compute_label")

        @depends("partner_id.missing")
        def _compute_label(self) -> None:
            pass

    with pytest.raises(AlycanteError, match="unknown field 'missing'"):
        reg.resolve_inheritance()


def test_dotted_dep_local_trigger_recomputes_on_partner_change() -> None:
    reg = ModelRegistry()
    _partner_order_models(reg)
    reg.resolve_inheritance()
    executed: list[tuple[str, Any]] = []
    env = _make_partner_order_env(reg, executed)
    recordset = Recordset(env, reg["test.order"], (1,))

    recordset.write({"partner_id": 20})

    label_updates = [
        (query, params)
        for query, params in executed
        if "UPDATE" in query and '"test_order"' in query and '"partner_label"' in query
    ]
    assert len(label_updates) == 1
    assert "Beta" in label_updates[0][1]
    assert 1 in label_updates[0][1]


def test_dotted_dep_remote_trigger_recomputes_owners() -> None:
    reg = ModelRegistry()
    _partner_order_models(reg)
    reg.resolve_inheritance()
    executed: list[tuple[str, Any]] = []
    env = _make_partner_order_env(reg, executed)
    partner = Recordset(env, reg["test.partner"], (10,))

    partner.write({"name": "Acme Corp"})

    label_updates = [
        (query, params)
        for query, params in executed
        if "UPDATE" in query and '"test_order"' in query and '"partner_label"' in query
    ]
    assert len(label_updates) == 1
    assert "Acme Corp" in label_updates[0][1]
    assert 1 in label_updates[0][1]


def test_recompute_remote_triggers_finds_owners_by_fk() -> None:
    reg = ModelRegistry()
    _partner_order_models(reg)
    reg.resolve_inheritance()
    executed: list[tuple[str, Any]] = []
    env = _make_partner_order_env(reg, executed)
    partner = Recordset(env, reg["test.partner"], (10,))

    recompute_remote_triggers(partner, ["name"])

    label_updates = [
        (query, params)
        for query, params in executed
        if "UPDATE" in query and '"test_order"' in query and '"partner_label"' in query
    ]
    assert len(label_updates) == 1
    assert "Acme" in label_updates[0][1]
    assert 1 in label_updates[0][1]
