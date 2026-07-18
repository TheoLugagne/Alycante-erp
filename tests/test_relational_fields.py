"""Tests for relational field validation, schema, read, and write."""

from __future__ import annotations

from typing import Any
from unittest.mock import MagicMock

import pytest

from alycante.exceptions import AlycanteError
from alycante.orm import Model, fields
from alycante.orm.commands import Command
from alycante.orm.fields_relational import relation_table_spec
from alycante.orm.models import ModelRegistry, Recordset
from alycante.orm.tables import TableManager


# ---------------------------------------------------------------------------
# Shared mock helpers
# ---------------------------------------------------------------------------


def _mock_cr() -> tuple[MagicMock, list[tuple[str, Any]]]:
    executed: list[tuple[str, Any]] = []

    class MockCursor:
        def execute(self, query: str, params: Any = None) -> None:
            executed.append((query, params))

        def fetchall(self) -> list[dict[str, Any]]:
            return []

    mock_cr = MagicMock()
    mock_cr.cursor.return_value.__enter__.return_value = MockCursor()
    return mock_cr, executed


def _make_read_env(reg: ModelRegistry, executed: list[tuple[str, Any]]) -> MagicMock:
    class MockCursor:
        def execute(self, query: str, params: Any = None) -> None:
            executed.append((query, params))

        def fetchall(self) -> list[dict[str, Any]]:
            query, params = executed[-1]
            parent_ids = tuple(params) if params is not None else ()
            if "SELECT" in query and '"test_order_line"' in query and '"order_id"' in query:
                rows = [
                    {"id": 101, "order_id": 1},
                    {"id": 102, "order_id": 1},
                    {"id": 103, "order_id": 2},
                ]
                if parent_ids == (1,):
                    return [row for row in rows if row["order_id"] == 1]
                if parent_ids == (1, 2):
                    return rows
                return []
            if "SELECT" in query and '"test_article_tag_ids_rel"' in query:
                rows = [
                    {"article_id": 10, "tag_id": 3},
                    {"article_id": 10, "tag_id": 7},
                    {"article_id": 11, "tag_id": 5},
                ]
                if parent_ids == (10,):
                    return [row for row in rows if row["article_id"] == 10]
                if parent_ids == (10, 11):
                    return rows
                return []
            if "SELECT" in query and 'FROM "test_order"' in query:
                if parent_ids == (1, 2):
                    return [
                        {"id": 1, "name": "Order A"},
                        {"id": 2, "name": "Order B"},
                    ]
                if parent_ids == (1,):
                    return [{"id": 1, "name": "Order A"}]
                return []
            if "SELECT" in query and 'FROM "test_article"' in query:
                if parent_ids == (10, 11):
                    return [
                        {"id": 10, "name": "Article A"},
                        {"id": 11, "name": "Article B"},
                    ]
                return []
            return []

    mock_cr = MagicMock()
    mock_cr.cursor.return_value.__enter__.return_value = MockCursor()
    env = MagicMock()
    env.cr = mock_cr
    env.uid = 1
    env.registry = reg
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
            if "SELECT id FROM" in query and '"test_order_line"' in query:
                parent_id = params[0] if params else None
                rows = [
                    {"id": 101, "order_id": 1},
                    {"id": 102, "order_id": 1},
                    {"id": 103, "order_id": 2},
                ]
                return [row for row in rows if row["order_id"] == parent_id]
            if "SELECT" in query and '"test_article_tag_ids_rel"' in query:
                parent_id = params[0] if params else None
                rows = (
                    [{"tag_id": 3}, {"tag_id": 7}]
                    if parent_id == 10
                    else [{"tag_id": 5}]
                    if parent_id == 11
                    else []
                )
                return rows
            return []

    mock_cr = MagicMock()
    mock_cr.cursor.return_value.__enter__.return_value = MockCursor()
    env = MagicMock()
    env.cr = mock_cr
    env.uid = 1
    env.registry = reg
    return env


# ---------------------------------------------------------------------------
# One2Many validation
# ---------------------------------------------------------------------------


def test_one2many_missing_inverse_raises_type_error() -> None:
    with pytest.raises(TypeError, match="inverse"):
        fields.One2Many("test.order.line")


def test_one2many_unknown_inverse_raises_on_resolve() -> None:
    reg = ModelRegistry()

    class Order(Model):
        _name = "test.order"
        _registry = reg

        line_ids = fields.One2Many("test.order.line", inverse="order_id")

    class OrderLine(Model):
        _name = "test.order.line"
        _registry = reg

        name = fields.Char()

    with pytest.raises(AlycanteError, match="does not exist on comodel"):
        reg.resolve_inheritance()


def test_one2many_inverse_not_many2one_raises_on_resolve() -> None:
    reg = ModelRegistry()

    class Order(Model):
        _name = "test.order"
        _registry = reg

        line_ids = fields.One2Many("test.order.line", inverse="order_id")

    class OrderLine(Model):
        _name = "test.order.line"
        _registry = reg

        order_id = fields.Char()

    with pytest.raises(AlycanteError, match="must be a Many2One field"):
        reg.resolve_inheritance()


def test_one2many_inverse_wrong_target_raises_on_resolve() -> None:
    reg = ModelRegistry()

    class Order(Model):
        _name = "test.order"
        _registry = reg

        line_ids = fields.One2Many("test.order.line", inverse="order_id")

    class Other(Model):
        _name = "test.other"
        _registry = reg

        name = fields.Char()

    class OrderLine(Model):
        _name = "test.order.line"
        _registry = reg

        order_id = fields.Many2One("test.other")

    with pytest.raises(AlycanteError, match="must point to"):
        reg.resolve_inheritance()


def test_one2many_unresolvable_comodel_raises_on_resolve() -> None:
    reg = ModelRegistry()

    class Order(Model):
        _name = "test.order"
        _registry = reg

        line_ids = fields.One2Many("missing.line", inverse="order_id")

    with pytest.raises(AlycanteError, match="Cannot resolve comodel"):
        reg.resolve_inheritance()


def test_one2many_valid_inverse_passes_validation() -> None:
    reg = ModelRegistry()

    class Order(Model):
        _name = "test.order"
        _registry = reg

        line_ids = fields.One2Many("test.order.line", inverse="order_id")

    class OrderLine(Model):
        _name = "test.order.line"
        _registry = reg

        order_id = fields.Many2One("test.order", required=True)

    reg.resolve_inheritance()

    assert Order._fields["line_ids"].inverse == "order_id"
    assert OrderLine._fields["order_id"].model == "test.order"


def test_one2many_column_type_raises() -> None:
    field = fields.One2Many("test.order.line", inverse="order_id")
    with pytest.raises(AlycanteError, match="virtual"):
        _ = field.column_type


def test_many2many_column_type_raises() -> None:
    field = fields.Many2Many("test.tag")
    with pytest.raises(AlycanteError, match="virtual"):
        _ = field.column_type


# ---------------------------------------------------------------------------
# Many2Many schema
# ---------------------------------------------------------------------------


def test_many2many_relation_table_spec_auto_generates_names() -> None:
    reg = ModelRegistry()

    class Tag(Model):
        _name = "test.tag"
        _registry = reg

        name = fields.Char()

    class Article(Model):
        _name = "test.article"
        _registry = reg

        tag_ids = fields.Many2Many("test.tag")

    reg.resolve_inheritance()

    spec = relation_table_spec(Article._fields["tag_ids"], Article)
    assert spec.table == "test_article_tag_ids_rel"
    assert spec.column1 == "article_id"
    assert spec.column2 == "tag_id"
    assert spec.owner_table == "test_article"
    assert spec.comodel_table == "test_tag"


def test_init_registry_creates_many2many_relation_table() -> None:
    reg = ModelRegistry()

    class Tag(Model):
        _name = "test.tag"
        _registry = reg

        name = fields.Char()

    class Article(Model):
        _name = "test.article"
        _registry = reg

        tag_ids = fields.Many2Many("test.tag")

    reg.resolve_inheritance()

    mock_cr, executed = _mock_cr()
    TableManager().init_registry(reg, mock_cr)

    create_queries = [query for query, _ in executed if "CREATE TABLE" in query]
    assert any('"test_article_tag_ids_rel"' in q for q in create_queries)
    rel_query = next(q for q in create_queries if "test_article_tag_ids_rel" in q)
    assert 'REFERENCES "test_article"(id) ON DELETE CASCADE' in rel_query
    assert 'REFERENCES "test_tag"(id) ON DELETE CASCADE' in rel_query
    assert "UNIQUE" in rel_query


# ---------------------------------------------------------------------------
# Read expansion
# ---------------------------------------------------------------------------


def test_read_one2many_returns_child_ids() -> None:
    reg = ModelRegistry()

    class Order(Model):
        _name = "test.order"
        _registry = reg

        name = fields.Char()
        line_ids = fields.One2Many("test.order.line", inverse="order_id")

    class OrderLine(Model):
        _name = "test.order.line"
        _registry = reg

        order_id = fields.Many2One("test.order", required=True)

    reg.resolve_inheritance()
    executed: list[tuple[str, Any]] = []
    env = _make_read_env(reg, executed)

    rows = Recordset(env, Order, (1, 2)).read(["name", "line_ids"])

    assert rows == [
        {"id": 1, "name": "Order A", "line_ids": [101, 102]},
        {"id": 2, "name": "Order B", "line_ids": [103]},
    ]


def test_read_one2many_expand_relational_returns_ids_and_count() -> None:
    reg = ModelRegistry()

    class Order(Model):
        _name = "test.order"
        _registry = reg

        line_ids = fields.One2Many("test.order.line", inverse="order_id")

    class OrderLine(Model):
        _name = "test.order.line"
        _registry = reg

        order_id = fields.Many2One("test.order", required=True)

    reg.resolve_inheritance()
    executed: list[tuple[str, Any]] = []
    env = _make_read_env(reg, executed)

    rows = Recordset(env, Order, (1,)).read(["line_ids"], expand_relational=True)

    assert rows == [
        {
            "id": 1,
            "line_ids": {
                "ids": [101, 102],
                "count": 2,
                "records": [
                    {"id": 101, "display_name": "#101"},
                    {"id": 102, "display_name": "#102"},
                ],
            },
        }
    ]


def test_read_many2many_returns_linked_ids() -> None:
    reg = ModelRegistry()

    class Tag(Model):
        _name = "test.tag"
        _registry = reg

        name = fields.Char()

    class Article(Model):
        _name = "test.article"
        _registry = reg

        name = fields.Char()
        tag_ids = fields.Many2Many("test.tag")

    reg.resolve_inheritance()
    executed: list[tuple[str, Any]] = []
    env = _make_read_env(reg, executed)

    rows = Recordset(env, Article, (10, 11)).read(["name", "tag_ids"])

    assert rows == [
        {"id": 10, "name": "Article A", "tag_ids": [3, 7]},
        {"id": 11, "name": "Article B", "tag_ids": [5]},
    ]


# ---------------------------------------------------------------------------
# Write support
# ---------------------------------------------------------------------------


def test_create_one2many_sets_child_fks() -> None:
    reg = ModelRegistry()

    class Order(Model):
        _name = "test.order"
        _registry = reg

        name = fields.Char()
        line_ids = fields.One2Many("test.order.line", inverse="order_id")

    class OrderLine(Model):
        _name = "test.order.line"
        _registry = reg

        order_id = fields.Many2One("test.order", required=True)

    reg.resolve_inheritance()
    executed: list[tuple[str, Any]] = []
    env = _make_write_env(reg, executed, next_id=5)

    Recordset(env, Order).create({"name": "Order A", "line_ids": [101, 102]})

    link_queries = [
        params
        for query, params in executed
        if "UPDATE" in query and '"test_order_line"' in query and "order_id" in query
    ]
    assert link_queries == [[5, 101, 102]]


def test_write_many2many_command_set_replaces_junction_rows() -> None:
    reg = ModelRegistry()

    class Tag(Model):
        _name = "test.tag"
        _registry = reg

        name = fields.Char()

    class Article(Model):
        _name = "test.article"
        _registry = reg

        tag_ids = fields.Many2Many("test.tag")

    reg.resolve_inheritance()
    executed: list[tuple[str, Any]] = []
    env = _make_write_env(reg, executed)

    Recordset(env, Article, (10,)).write({"tag_ids": Command.set([5])})

    delete_queries = [
        params
        for query, params in executed
        if "DELETE FROM" in query and '"test_article_tag_ids_rel"' in query
    ]
    insert_queries = [
        params
        for query, params in executed
        if "INSERT INTO" in query and '"test_article_tag_ids_rel"' in query
    ]
    assert delete_queries == [[10, 3, 7]]
    assert insert_queries == [[10, 5]]


# ---------------------------------------------------------------------------
# Unlink — junction rows cleaned up by DB CASCADE, not application code
# ---------------------------------------------------------------------------


def test_unlink_many2many_does_not_delete_junction_rows_in_app() -> None:
    """Association rows are removed by PostgreSQL CASCADE on the owner FK."""
    reg = ModelRegistry()

    class Tag(Model):
        _name = "test.tag"
        _registry = reg

        name = fields.Char()

    class Article(Model):
        _name = "test.article"
        _registry = reg

        tag_ids = fields.Many2Many("test.tag")

    reg.resolve_inheritance()
    executed: list[tuple[str, Any]] = []
    env = _make_write_env(reg, executed)

    Recordset(env, Article, (10,)).unlink()

    delete_queries = [query for query, _ in executed if "DELETE FROM" in query]
    assert len(delete_queries) == 1
    assert '"test_article"' in delete_queries[0]
    assert not any("test_article_tag_ids_rel" in q for q in delete_queries)


# ---------------------------------------------------------------------------
# Reciprocal Many2Many unification
# ---------------------------------------------------------------------------


def _make_reciprocal_read_env(
    reg: ModelRegistry, executed: list[tuple[str, Any]]
) -> MagicMock:
    class MockCursor:
        def execute(self, query: str, params: Any = None) -> None:
            executed.append((query, params))

        def fetchall(self) -> list[dict[str, Any]]:
            query, params = executed[-1]
            parent_ids = tuple(params) if params is not None else ()
            if "SELECT" in query and 'FROM "test_group"' in query:
                rows = [{"id": 1}, {"id": 2}]
                return [row for row in rows if row["id"] in parent_ids]
            if "SELECT" in query and 'FROM "test_user"' in query:
                rows = [{"id": 10}]
                return [row for row in rows if row["id"] in parent_ids]
            if "SELECT" in query and '"test_group_test_user_rel"' in query:
                if 'WHERE "group_id"' in query:
                    rows = [
                        {"group_id": 1, "user_id": 10},
                        {"group_id": 1, "user_id": 11},
                        {"group_id": 2, "user_id": 12},
                    ]
                    return [row for row in rows if row["group_id"] in parent_ids]
                if 'WHERE "user_id"' in query:
                    rows = [
                        {"user_id": 10, "group_id": 1},
                        {"user_id": 11, "group_id": 1},
                        {"user_id": 12, "group_id": 2},
                    ]
                    return [row for row in rows if row["user_id"] in parent_ids]
            return []

    mock_cr = MagicMock()
    mock_cr.cursor.return_value.__enter__.return_value = MockCursor()
    env = MagicMock()
    env.cr = mock_cr
    env.uid = 1
    env.registry = reg
    return env


def test_reciprocal_many2many_unifies_relation_table_spec() -> None:
    reg = ModelRegistry()

    class Group(Model):
        _name = "test.group"
        _registry = reg

        users = fields.Many2Many("test.user")

    class User(Model):
        _name = "test.user"
        _registry = reg

        groups = fields.Many2Many("test.group")

    reg.resolve_inheritance()

    group_spec = relation_table_spec(Group._fields["users"], Group)
    user_spec = relation_table_spec(User._fields["groups"], User)

    assert group_spec.table == "test_group_test_user_rel"
    assert user_spec.table == "test_group_test_user_rel"
    assert group_spec.column1 == "group_id"
    assert group_spec.column2 == "user_id"
    assert user_spec.column1 == "user_id"
    assert user_spec.column2 == "group_id"


def test_one_sided_many2many_keeps_owner_field_table_name() -> None:
    reg = ModelRegistry()

    class Tag(Model):
        _name = "test.tag"
        _registry = reg

        name = fields.Char()

    class Article(Model):
        _name = "test.article"
        _registry = reg

        tag_ids = fields.Many2Many("test.tag")

    reg.resolve_inheritance()

    spec = relation_table_spec(Article._fields["tag_ids"], Article)
    assert spec.table == "test_article_tag_ids_rel"


def test_explicit_relation_on_one_side_propagates_to_inverse() -> None:
    reg = ModelRegistry()

    class Group(Model):
        _name = "test.group"
        _registry = reg

        users = fields.Many2Many(
            "test.user",
            relation="test_group_user_rel",
            column1="group_id",
            column2="user_id",
        )

    class User(Model):
        _name = "test.user"
        _registry = reg

        groups = fields.Many2Many("test.group")

    reg.resolve_inheritance()

    group_spec = relation_table_spec(Group._fields["users"], Group)
    user_spec = relation_table_spec(User._fields["groups"], User)

    assert group_spec.table == "test_group_user_rel"
    assert user_spec.table == "test_group_user_rel"
    assert user_spec.column1 == "user_id"
    assert user_spec.column2 == "group_id"


def test_conflicting_explicit_relations_raise() -> None:
    reg = ModelRegistry()

    class Group(Model):
        _name = "test.group"
        _registry = reg

        users = fields.Many2Many("test.user", relation="group_user_a_rel")

    class User(Model):
        _name = "test.user"
        _registry = reg

        groups = fields.Many2Many("test.group", relation="group_user_b_rel")

    with pytest.raises(AlycanteError, match="Conflicting Many2Many relation tables"):
        reg.resolve_inheritance()


def test_multiple_many2many_between_same_models_raise() -> None:
    reg = ModelRegistry()

    class Group(Model):
        _name = "test.group"
        _registry = reg

        users = fields.Many2Many("test.user")
        members = fields.Many2Many("test.user")

    class User(Model):
        _name = "test.user"
        _registry = reg

        groups = fields.Many2Many("test.group")

    with pytest.raises(AlycanteError, match="Multiple Many2Many fields between"):
        reg.resolve_inheritance()


def test_self_referential_many2many_fields_do_not_auto_merge() -> None:
    reg = ModelRegistry()

    class User(Model):
        _name = "test.user"
        _registry = reg

        following = fields.Many2Many("test.user")
        followers = fields.Many2Many("test.user")

    with pytest.raises(AlycanteError, match="pointing to itself"):
        reg.resolve_inheritance()


def test_init_registry_creates_single_reciprocal_relation_table() -> None:
    reg = ModelRegistry()

    class Group(Model):
        _name = "test.group"
        _registry = reg

        users = fields.Many2Many("test.user")

    class User(Model):
        _name = "test.user"
        _registry = reg

        groups = fields.Many2Many("test.group")

    reg.resolve_inheritance()

    mock_cr, executed = _mock_cr()
    TableManager().init_registry(reg, mock_cr)

    rel_queries = [
        query
        for query, _ in executed
        if "CREATE TABLE" in query and "_rel" in query
    ]
    assert len(rel_queries) == 1
    assert '"test_group_test_user_rel"' in rel_queries[0]


def test_read_reciprocal_many2many_from_both_sides() -> None:
    reg = ModelRegistry()

    class Group(Model):
        _name = "test.group"
        _registry = reg

        users = fields.Many2Many("test.user")

    class User(Model):
        _name = "test.user"
        _registry = reg

        groups = fields.Many2Many("test.group")

    reg.resolve_inheritance()
    executed: list[tuple[str, Any]] = []
    env = _make_reciprocal_read_env(reg, executed)

    group_rows = Recordset(env, Group, (1, 2)).read(["users"])
    user_rows = Recordset(env, User, (10,)).read(["groups"])

    assert group_rows == [
        {"id": 1, "users": [10, 11]},
        {"id": 2, "users": [12]},
    ]
    assert user_rows == [{"id": 10, "groups": [1]}]
