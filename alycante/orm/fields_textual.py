"""Text field type."""

from __future__ import annotations

from typing import Any

from alycante.orm.fields import Field, MaxLengthRule


class Text(Field):
    _type = "text"
    _python_type = str

    @property
    def column_type(self) -> str:
        return "TEXT"

    def convert(self, value: Any) -> str | None:
        if value is None:
            return None
        return str(value)

    def convert_to_record(self, row_value: Any) -> str | None:
        if row_value is None:
            return None
        return str(row_value)


class Char(Field):
    _type = "char"
    _python_type = str

    def __init__(self, max_length: int | None = None, **kwargs: Any) -> None:
        self.max_length = max_length
        super().__init__(**kwargs)
        if max_length is not None:
            self.rules.append(MaxLengthRule(max_length))

    @property
    def column_type(self) -> str:
        if self.max_length is not None:
            return f"VARCHAR({self.max_length})"
        return "VARCHAR"

    def convert(self, value: Any) -> str | None:
        if value is None:
            return None
        return str(value)

    def convert_to_record(self, row_value: Any) -> str | None:
        if row_value is None:
            return None
        return str(row_value)

__all__ = [
    "Text",
    "Char",
]