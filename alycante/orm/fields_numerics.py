"""Integer field type."""

from __future__ import annotations

from typing import Any

from alycante.orm.fields import Field


class Integer(Field):
    _type = "integer"
    _python_type = int

    @property
    def column_type(self) -> str:
        return "INTEGER"

    def convert(self, value: Any) -> int | None:
        if value is None or value == "":
            return None
        return int(value)

    def convert_to_record(self, row_value: Any) -> int | None:
        if row_value is None:
            return None
        return int(row_value)

class Float(Field):
    _type = "float"
    _python_type = float

    @property
    def column_type(self) -> str:
        return "DOUBLE PRECISION"

    def convert(self, value: Any) -> float | None:
        if value is None or value == "":
            return None
        return float(value)

    def convert_to_record(self, row_value: Any) -> float | None:
        if row_value is None:
            return None
        return float(row_value)

__all__ = [
    "Integer",
    "Float",
]