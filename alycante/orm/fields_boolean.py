"""Boolean field type."""

from __future__ import annotations

from typing import Any

from alycante.orm.fields import Field


class Boolean(Field):
    _type = "boolean"
    _python_type = bool

    @property
    def column_type(self) -> str:
        return "BOOLEAN"

    def convert(self, value: Any) -> bool | None:
        if value is None:
            return None
        if isinstance(value, bool):
            return value
        if isinstance(value, str):
            normalized = value.strip().lower()
            if normalized in {"", "0", "false", "f", "no", "n"}:
                return False
            if normalized in {"1", "true", "t", "yes", "y"}:
                return True
        return bool(value)

    def convert_to_column(self, value: Any) -> bool | None:
        return self.convert(value)

    def convert_to_record(self, row_value: Any) -> bool | None:
        if row_value is None:
            return None
        return bool(row_value)

__all__ = [
    "Boolean",
]