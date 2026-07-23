"""Tests for One2Many and Many2Many write support via Command."""

from __future__ import annotations

from typing import Any
from unittest.mock import MagicMock

from alycante.orm import Model, fields
from alycante.orm.commands import Command
from alycante.orm.models import ModelRegistry, Recordset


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
                rows = [
                    {"tag_id": 3},
                    {"tag_id": 7},
                ] if parent_id == 10 else [{"tag_id": 5}] if parent_id == 11 else []
                return rows
            return []

    mock_cr = MagicMock()
    mock_cr.cursor.return_value.__enter__.return_value = MockCursor()
    env = MagicMock()
    env.cr = mock_cr
    env.uid = 1
    env.registry = reg
    return env


def test_create_one2many_links_child_fks() -> None:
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
        name = fields.Char()

    reg.resolve_inheritance()
    executed: list[tuple[str, Any]] = []
    env = _make_write_env(reg, executed, next_id=5)

    recordset = Recordset(env, Order)
    recordset.create({"name": "Order A", "line_ids": [101, 102]})

    link_queries = [
        (query, params)
        for query, params in executed
        if "UPDATE" in query and '"test_order_line"' in query and "order_id" in query
    ]
    assert len(link_queries) == 1
    _query, params = link_queries[0]
    assert params == [5, 101, 102]


def test_write_one2many_set_replaces_links() -> None:
    reg = ModelRegistry()

    class Order(Model):
        _name = "test.order"
        _registry = reg

        line_ids = fields.One2Many("test.order.line", inverse="order_id")

    class OrderLine(Model):
        _name = "test.order.line"
        _registry = reg

        order_id = fields.Many2One("test.order")

    reg.resolve_inheritance()
    executed: list[tuple[str, Any]] = []
    env = _make_write_env(reg, executed)

    recordset = Recordset(env, Order, (1,))
    recordset.write({"line_ids": [103]})

    update_queries = [
        (query, params)
        for query, params in executed
        if "UPDATE" in query and '"test_order_line"' in query
    ]
    assert len(update_queries) == 2
    unlink_query, unlink_params = update_queries[0]
    link_query, link_params = update_queries[1]
    assert "NULL" in unlink_query
    assert unlink_params == [1, 101, 102]
    assert "NULL" not in link_query
    assert link_params == [1, 103]


def test_write_one2many_command_link_and_unlink() -> None:
    reg = ModelRegistry()

    class Order(Model):
        _name = "test.order"
        _registry = reg

        line_ids = fields.One2Many("test.order.line", inverse="order_id")

    class OrderLine(Model):
        _name = "test.order.line"
        _registry = reg

        order_id = fields.Many2One("test.order")

    reg.resolve_inheritance()
    executed: list[tuple[str, Any]] = []
    env = _make_write_env(reg, executed)

    recordset = Recordset(env, Order, (1,))
    recordset.write(
        {
            "line_ids": [
                Command.link([103]),
                Command.unlink([101]),
            ]
        }
    )

    update_queries = [
        params
        for query, params in executed
        if "UPDATE" in query and '"test_order_line"' in query
    ]
    assert update_queries == [[1, 101], [1, 103]]


def test_write_one2many_unlink_deletes_children_when_inverse_required() -> None:
    reg = ModelRegistry()

    class Project(Model):
        _name = "test.project"
        _registry = reg

        milestone_ids = fields.One2Many("test.milestone", inverse="project_id")

    class Milestone(Model):
        _name = "test.milestone"
        _registry = reg

        project_id = fields.Many2One("test.project", required=True)

    reg.resolve_inheritance()
    executed: list[tuple[str, Any]] = []

    class MockCursor:
        def execute(self, query: str, params: Any = None) -> None:
            executed.append((query, params))

        def fetchone(self) -> dict[str, int]:
            return {"id": 1}

        def fetchall(self) -> list[dict[str, Any]]:
            query, params = executed[-1]
            if "SELECT id FROM" in query and '"test_milestone"' in query:
                parent_id = params[0] if params else None
                rows = [
                    {"id": 2, "project_id": 4},
                    {"id": 5, "project_id": 4},
                ]
                return [row for row in rows if row["project_id"] == parent_id]
            return []

    mock_cr = MagicMock()
    mock_cr.cursor.return_value.__enter__.return_value = MockCursor()
    env = MagicMock()
    env.cr = mock_cr
    env.uid = 1
    env.registry = reg

    recordset = Recordset(env, Project, (4,))
    recordset.write({"milestone_ids": [5]})

    delete_queries = [
        (query, params)
        for query, params in executed
        if "DELETE FROM" in query and '"test_milestone"' in query
    ]
    null_updates = [
        (query, params)
        for query, params in executed
        if "UPDATE" in query and '"test_milestone"' in query and "NULL" in query
    ]

    assert len(delete_queries) == 1
    assert delete_queries[0][1] == [4, 2]
    assert null_updates == []


def test_create_many2many_inserts_junction_rows() -> None:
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
    env = _make_write_env(reg, executed, next_id=99)

    recordset = Recordset(env, Article)
    recordset.create({"name": "Article A", "tag_ids": [3, 7]})

    insert_queries = [
        params
        for query, params in executed
        if "INSERT INTO" in query and '"test_article_tag_ids_rel"' in query
    ]
    assert insert_queries == [[99, 3], [99, 7]]


def test_write_many2many_command_set_replaces_links() -> None:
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

    recordset = Recordset(env, Article, (10,))
    recordset.write({"tag_ids": Command.set([5])})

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


def test_write_many2many_command_clear_removes_all_links() -> None:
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

    recordset = Recordset(env, Article, (10,))
    recordset.write({"tag_ids": Command.clear()})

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
    assert insert_queries == []
