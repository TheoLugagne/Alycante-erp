"""Tests for the base ``yaml_ref`` seed identity field on all models."""

from __future__ import annotations

from typing import Any
from unittest.mock import MagicMock

from alycante.modules.registry import discover_addons, load_addon
from alycante.orm import Model, fields
from alycante.orm.models import ModelRegistry
from alycante.orm.tables import TableManager


def test_loaded_models_inherit_yaml_ref_field() -> None:
    registry = ModelRegistry()
    loaded: set[str] = set()
    for slug in discover_addons(["core", "document", "workspace"]):
        load_addon(slug, registry=registry, load_http=False, _loaded=loaded)

    for model_name, model_cls in registry.items():
        assert "yaml_ref" in model_cls._fields, model_name
        field = model_cls._fields["yaml_ref"]
        assert field.readonly is True
        assert field.index is True
        assert field.unique is True


def test_column_definitions_include_yaml_ref() -> None:
    reg = ModelRegistry()

    class Item(Model):
        _name = "test.item"
        _registry = reg

        name = fields.Char()

    reg.resolve_inheritance()

    columns = TableManager()._column_definitions(Item)

    assert any('"yaml_ref"' in column for column in columns)


def test_sync_model_schema_adds_yaml_ref_column() -> None:
    reg = ModelRegistry()

    class Contact(Model):
        _name = "test.contact"
        _registry = reg

        name = fields.Char()

    reg.resolve_inheritance()

    executed: list[tuple[str, Any]] = []

    class MockCursor:
        def execute(self, query: str, params: Any = None) -> None:
            executed.append((query, params))

        def fetchall(self) -> list[dict[str, str]]:
            return [
                {"column_name": "name"},
                {"column_name": "create_uid"},
                {"column_name": "create_date"},
                {"column_name": "write_uid"},
                {"column_name": "write_date"},
            ]

    mock_cr = MagicMock()
    mock_cr.cursor.return_value.__enter__.return_value = MockCursor()

    TableManager().sync_model_schema(Contact, mock_cr)

    alter_queries = [query for query, _ in executed if "ADD COLUMN" in query]
    assert any('"yaml_ref"' in query for query in alter_queries)


def test_sync_model_schema_adds_yaml_ref_index() -> None:
    reg = ModelRegistry()

    class Contact(Model):
        _name = "test.contact"
        _registry = reg

        name = fields.Char()

    reg.resolve_inheritance()

    executed: list[tuple[str, Any]] = []

    class MockCursor:
        def execute(self, query: str, params: Any = None) -> None:
            executed.append((query, params))

        def fetchall(self) -> list[dict[str, str]]:
            return [
                {"column_name": "name"},
                {"column_name": "yaml_ref"},
                {"column_name": "create_uid"},
                {"column_name": "create_date"},
                {"column_name": "write_uid"},
                {"column_name": "write_date"},
            ]

    mock_cr = MagicMock()
    mock_cr.cursor.return_value.__enter__.return_value = MockCursor()

    TableManager().sync_model_schema(Contact, mock_cr)

    index_queries = [query for query, _ in executed if "CREATE INDEX" in query]
    assert any("test_contact_yaml_ref_index" in query for query in index_queries)
