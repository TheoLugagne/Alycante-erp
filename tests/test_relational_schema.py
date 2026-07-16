"""Tests for Many2Many association table schema management."""

from __future__ import annotations

from typing import Any
from unittest.mock import MagicMock

from alycante.orm import Model, fields
from alycante.orm.fields_relational import relation_table_spec
from alycante.orm.models import ModelRegistry
from alycante.orm.tables import TableManager


def _mock_cr() -> tuple[MagicMock, list[tuple[str, Any]]]:
    executed: list[tuple[str, Any]] = []

    class MockCursor:
        def execute(self, query: str, params: Any = None) -> None:
            executed.append((query, params))

        def fetchall(self) -> list[dict[str, str]]:
            return []

    mock_cr = MagicMock()
    mock_cr.cursor.return_value.__enter__.return_value = MockCursor()
    return mock_cr, executed


def test_init_relation_table_creates_association_table() -> None:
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

    spec = relation_table_spec(Article._fields["tag_ids"], Article)
    mock_cr, executed = _mock_cr()

    TableManager().init_relation_table(spec, mock_cr)

    create_queries = [query for query, _ in executed if "CREATE TABLE" in query]
    assert len(create_queries) == 1
    query = create_queries[0]
    assert '"test_article_tag_ids_rel"' in query
    assert '"article_id"' in query
    assert '"tag_id"' in query
    assert 'REFERENCES "test_article"(id) ON DELETE CASCADE' in query
    assert 'REFERENCES "test_tag"(id) ON DELETE CASCADE' in query
    assert "UNIQUE" in query

    index_queries = [query for query, _ in executed if "CREATE INDEX" in query]
    assert len(index_queries) == 2
    assert any("test_article_tag_ids_rel_article_id_index" in q for q in index_queries)
    assert any("test_article_tag_ids_rel_tag_id_index" in q for q in index_queries)


def test_init_registry_creates_relation_tables_after_model_tables() -> None:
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

    mock_cr, executed = _mock_cr()
    TableManager().init_registry(reg, mock_cr)

    create_queries = [query for query, _ in executed if "CREATE TABLE" in query]
    assert len(create_queries) == 3
    assert any('"test_tag"' in q for q in create_queries)
    assert any('"test_article"' in q for q in create_queries)
    assert any('"test_article_tag_ids_rel"' in q for q in create_queries)


def test_sync_registry_creates_relation_tables() -> None:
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

    mock_cr, executed = _mock_cr()
    TableManager().sync_registry(reg, mock_cr)

    create_queries = [query for query, _ in executed if "CREATE TABLE" in query]
    assert any('"test_article_tag_ids_rel"' in q for q in create_queries)


def test_init_registry_creates_single_table_for_reciprocal_many2many() -> None:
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
    query = rel_queries[0]
    assert '"test_group_test_user_rel"' in query
    assert '"group_id"' in query
    assert '"user_id"' in query
    assert 'REFERENCES "test_group"(id) ON DELETE CASCADE' in query
    assert 'REFERENCES "test_user"(id) ON DELETE CASCADE' in query


def test_drop_addon_includes_relation_tables_from_registry() -> None:
    reg = ModelRegistry()

    class Tag(Model):
        _name = "demo.tag"
        _registry = reg
        _addon = "demo"

        name = fields.Char()

    class Article(Model):
        _name = "demo.article"
        _registry = reg
        _addon = "demo"

        name = fields.Char()
        tag_ids = fields.Many2Many("demo.tag")

    reg.resolve_inheritance()

    mock_cr, executed = _mock_cr()
    TableManager().drop_addon(reg, mock_cr, "demo")

    drop_queries = [query for query, _ in executed if "DROP TABLE" in query]
    dropped_tables = {
        q.split("EXISTS ", 1)[1].removesuffix(" CASCADE").strip()
        for q in drop_queries
    }
    assert '"demo_tag"' in dropped_tables
    assert '"demo_article"' in dropped_tables
    assert '"demo_article_tag_ids_rel"' in dropped_tables


def test_drop_addon_discovers_orphan_relation_tables() -> None:
    reg = ModelRegistry()
    executed: list[tuple[str, Any]] = []

    class MockCursor:
        def __init__(self) -> None:
            self._last_query = ""
            self._last_params: Any = None

        def execute(self, query: str, params: Any = None) -> None:
            self._last_query = query
            self._last_params = params
            executed.append((query, params))

        def fetchall(self) -> list[dict[str, str]]:
            if "pg_tables" in self._last_query and self._last_params == ("demo_%",):
                return [{"tablename": "demo_article_tag_ids_rel"}]
            return []

    mock_cr = MagicMock()
    mock_cr.cursor.return_value.__enter__.return_value = MockCursor()

    TableManager().drop_addon(reg, mock_cr, "demo")

    drop_queries = [query for query, _ in executed if "DROP TABLE" in query]
    assert any('"demo_article_tag_ids_rel"' in q for q in drop_queries)
