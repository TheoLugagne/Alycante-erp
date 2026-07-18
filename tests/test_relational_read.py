"""Tests for One2Many and Many2Many batch read in commands."""

from __future__ import annotations

from typing import Any
from unittest.mock import MagicMock

from alycante.orm import Model, fields
from alycante.orm.models import ModelRegistry, Recordset


def _make_env(reg: ModelRegistry, executed: list[tuple[str, Any]]) -> MagicMock:
    class MockCursor:
        def execute(self, query: str, params: Any = None) -> None:
            executed.append((query, params))

        def fetchall(self) -> list[dict[str, Any]]:
            query, params = executed[-1]
            parent_ids = tuple(params) if params is not None else ()
            if "SELECT" in query and '"test_order_line"' in query:
                rows = [
                    {"id": 101, "order_id": 1},
                    {"id": 102, "order_id": 1},
                    {"id": 103, "order_id": 2},
                ]
                if '"order_id" IN' in query:
                    if parent_ids == (1,):
                        return [row for row in rows if row["order_id"] == 1]
                    if parent_ids == (1, 2):
                        return rows
                    return []
                if "WHERE id IN" in query:
                    return [row for row in rows if row["id"] in parent_ids]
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
                if parent_ids == (10,):
                    return [{"id": 10, "name": "Article A"}]
                return []
            if "SELECT" in query and 'FROM "test_tag"' in query:
                tags = {
                    3: {"id": 3, "name": "Tag Alpha"},
                    5: {"id": 5, "name": "Tag Beta"},
                    7: {"id": 7, "name": "Tag Gamma"},
                }
                return [tags[record_id] for record_id in parent_ids if record_id in tags]
            return []

    mock_cr = MagicMock()
    mock_cr.cursor.return_value.__enter__.return_value = MockCursor()
    env = MagicMock()
    env.cr = mock_cr
    env.uid = 1
    env.registry = reg
    return env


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
        name = fields.Char()

    reg.resolve_inheritance()
    executed: list[tuple[str, Any]] = []
    env = _make_env(reg, executed)

    recordset = Recordset(env, Order, (1, 2))
    rows = recordset.read(["name", "line_ids"])

    assert rows == [
        {"id": 1, "name": "Order A", "line_ids": [101, 102]},
        {"id": 2, "name": "Order B", "line_ids": [103]},
    ]
    line_queries = [
        query for query, _ in executed if '"test_order_line"' in query and "order_id" in query
    ]
    assert len(line_queries) == 1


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
    env = _make_env(reg, executed)

    recordset = Recordset(env, Article, (10, 11))
    rows = recordset.read(["name", "tag_ids"])

    assert rows == [
        {"id": 10, "name": "Article A", "tag_ids": [3, 7]},
        {"id": 11, "name": "Article B", "tag_ids": [5]},
    ]
    rel_queries = [
        query for query, _ in executed if '"test_article_tag_ids_rel"' in query
    ]
    assert len(rel_queries) == 1


def test_read_expand_relational_formats_x2many() -> None:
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
    env = _make_env(reg, executed)

    recordset = Recordset(env, Order, (1,))
    rows = recordset.read(["line_ids"], expand_relational=True)

    assert rows == [
        {
            "id": 1,
            "line_ids": {
                "ids": [101, 102],
                "count": 2,
                "records": [
                    {
                        "id": 101,
                        "order_id": {"id": 1, "display_name": "Order A"},
                        "display_name": "#101",
                    },
                    {
                        "id": 102,
                        "order_id": {"id": 1, "display_name": "Order A"},
                        "display_name": "#102",
                    },
                ],
            },
        }
    ]


def test_read_expand_relational_formats_many2many_with_records() -> None:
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
    env = _make_env(reg, executed)

    recordset = Recordset(env, Article, (10,))
    rows = recordset.read(["tag_ids"], expand_relational=True)

    assert rows == [
        {
            "id": 10,
            "tag_ids": {
                "ids": [3, 7],
                "count": 2,
                "records": [
                    {"id": 3, "name": "Tag Alpha", "display_name": "Tag Alpha"},
                    {"id": 7, "name": "Tag Gamma", "display_name": "Tag Gamma"},
                ],
            },
        }
    ]
