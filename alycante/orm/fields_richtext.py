"""Rich text field types (HTML and Markdown)."""

from __future__ import annotations

from typing import Any

from alycante.orm.fields import Field
from alycante.tools.html_sanitize import sanitize_html


class Html(Field):
    _type = "html"
    _python_type = str

    @property
    def column_type(self) -> str:
        return "TEXT"

    def convert(self, value: Any) -> str | None:
        if value is None:
            return None
        return str(value)

    def convert_to_column(self, value: Any) -> str | None:
        converted = self.convert(value)
        if converted is None:
            return None
        return sanitize_html(converted)

    def convert_to_record(self, row_value: Any) -> str | None:
        if row_value is None:
            return None
        return str(row_value)


class Markdown(Field):
    _type = "markdown"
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


__all__ = [
    "Html",
    "Markdown",
]
