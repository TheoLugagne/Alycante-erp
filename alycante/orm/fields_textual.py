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

    def __init__(
        self,
        max_length: int | None = None,
        *,
        password: bool = False,
        **kwargs: Any,
    ) -> None:
        self.max_length = max_length
        self.password = password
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

    def convert_to_column(self, value: Any) -> str | None:
        converted = self.convert(value)
        if converted is None:
            return None
        if self.password:
            from alycante.tools.password import hash_password

            return hash_password(converted)
        return converted

    def convert_to_record(self, row_value: Any) -> str | None:
        if self.password:
            return None
        if row_value is None:
            return None
        return str(row_value)

    def copy(self, **overrides: Any) -> Field:
        params = {
            "max_length": self.max_length,
            "password": self.password,
            "string": self.string,
            "required": self.required,
            "readonly": self.readonly,
            "default": self.default,
            "index": self.index,
            "store": self.store,
            "compute": getattr(self, "compute", None),
            "unique": self.unique,
            "rules": list(self.rules),
            "inherited": self.inherited,
            "inherited_from": self.inherited_from,
            "delegate_via": self.delegate_via,
            "filestore": getattr(self, "filestore", None),
        }
        params.update(overrides)
        return type(self)(**params)

__all__ = [
    "Text",
    "Char",
]