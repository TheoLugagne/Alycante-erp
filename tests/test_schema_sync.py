"""Schema sync widens bounded VARCHAR columns and leaves other types alone."""

from __future__ import annotations

from typing import Any
from unittest.mock import MagicMock

from alycante.orm import Model, fields
from alycante.orm.models import ModelRegistry
from alycante.orm.tables import TableManager, _wider_varchar_type


def test_wider_varchar_type_grows_selection_column() -> None:
    row = {"data_type": "character varying", "character_maximum_length": 6}

    assert _wider_varchar_type(row, "VARCHAR(8)") == "VARCHAR(8)"


def test_wider_varchar_type_expands_bounded_column_to_unbounded() -> None:
    row = {"data_type": "character varying", "character_maximum_length": 6}

    assert _wider_varchar_type(row, "VARCHAR") == "VARCHAR"


def test_wider_varchar_type_does_not_narrow_or_retype() -> None:
    bounded = {"data_type": "character varying", "character_maximum_length": 32}
    unbounded = {"data_type": "character varying", "character_maximum_length": None}
    integer = {"data_type": "integer", "character_maximum_length": None}
    name_only = {"column_name": "page_type"}

    assert _wider_varchar_type(bounded, "VARCHAR(8)") is None
    assert _wider_varchar_type(bounded, "VARCHAR(32)") is None
    assert _wider_varchar_type(unbounded, "VARCHAR(8)") is None
    assert _wider_varchar_type(integer, "VARCHAR(8)") is None
    assert _wider_varchar_type(name_only, "VARCHAR(8)") is None


def test_sync_model_schema_widens_page_type_for_calendar() -> None:
    reg = ModelRegistry()

    class Page(Model):
        _name = "test.page"
        _registry = reg

        page_type = fields.Selection(
            [
                ("list", "List"),
                ("form", "Form"),
                ("kanban", "Kanban"),
                ("calendar", "Calendar"),
            ],
            required=True,
        )

    reg.resolve_inheritance()

    executed: list[str] = []

    class MockCursor:
        def execute(self, query: str, params: Any = None) -> None:
            executed.append(query)

        def fetchall(self) -> list[dict[str, Any]]:
            return [
                {
                    "column_name": "page_type",
                    "data_type": "character varying",
                    "character_maximum_length": 6,
                },
                {
                    "column_name": "yaml_ref",
                    "data_type": "character varying",
                    "character_maximum_length": None,
                },
                {
                    "column_name": "create_uid",
                    "data_type": "integer",
                    "character_maximum_length": None,
                },
                {
                    "column_name": "create_date",
                    "data_type": "timestamp without time zone",
                    "character_maximum_length": None,
                },
                {
                    "column_name": "write_uid",
                    "data_type": "integer",
                    "character_maximum_length": None,
                },
                {
                    "column_name": "write_date",
                    "data_type": "timestamp without time zone",
                    "character_maximum_length": None,
                },
            ]

    mock_cr = MagicMock()
    mock_cr.cursor.return_value.__enter__.return_value = MockCursor()

    TableManager().sync_model_schema(Page, mock_cr)

    alters = [query for query in executed if "ALTER COLUMN" in query]
    assert alters == ['ALTER TABLE "test_page" ALTER COLUMN "page_type" TYPE VARCHAR(8)']
