"""Relational fields types."""

from __future__ import annotations

from typing import Any

from alycante.exceptions import AlycanteError
from alycante.orm.fields import Field
from alycante.orm.models import _model_name_to_table, resolve_model


class _RelationalField(Field):
    def __init__(
        self,
        model: type | str,
        *,
        ondelete: str = "restrict",
        **kwargs: Any,
    ) -> None:
        self.model = model
        self.ondelete = ondelete
        super().__init__(**kwargs)

    def _target_table(self) -> str:
        model = self.model
        if isinstance(model, str):
            registered = resolve_model(model)
            if registered is not None:
                table = getattr(registered, "_table", None)
                if table:
                    return table
            return _model_name_to_table(model)

        table = getattr(model, "_table", None)
        if table:
            return table
        name = getattr(model, "_name", None)
        if name:
            return _model_name_to_table(name)
        raise AlycanteError(
            f"Cannot resolve SQL table for relational field on {model!r}."
        )

    def _on_delete_sql(self) -> str:
        mapping = {
            "cascade": "CASCADE",
            "set null": "SET NULL",
            "restrict": "RESTRICT",
        }
        clause = mapping.get(self.ondelete)
        if clause is None:
            raise AlycanteError(
                f"Unsupported ondelete value {self.ondelete!r}; "
                "expected 'cascade', 'set null', or 'restrict'."
            )
        return clause

    def _relational_column_type(self) -> str:
        return (
            f'INTEGER REFERENCES "{self._target_table()}"(id) '
            f"ON DELETE {self._on_delete_sql()}"
        )

    def copy(self, **overrides: Any) -> Field:
        params = {
            "model": self.model,
            "ondelete": self.ondelete,
            "string": self.string,
            "required": self.required,
            "readonly": self.readonly,
            "default": self.default,
            "index": self.index,
            "store": self.store,
            "rules": list(self.rules),
            "inherited": self.inherited,
            "inherited_from": self.inherited_from,
            "delegate_via": self.delegate_via,
        }
        params.update(overrides)
        return type(self)(**params)


class One2One(_RelationalField):
    _type = "one2one"
    _python_type = int

    @property
    def column_type(self) -> str:
        return self._relational_column_type()

    def convert(self, value: Any) -> int | None:
        if value is None or value == "":
            return None
        return int(value)

    def convert_to_record(self, row_value: Any) -> int | None:
        if row_value is None:
            return None
        return int(row_value)


class One2Many(_RelationalField):
    _type = "one2many"
    _python_type = list[int]

    @property
    def column_type(self) -> str:
        return self._relational_column_type()

    def convert(self, value: Any) -> list[int] | None:
        if value is None or value == "":
            return None
        return [int(v) for v in value]

    def convert_to_record(self, row_value: Any) -> list[int] | None:
        if row_value is None:
            return None
        return [int(v) for v in row_value]


class Many2One(_RelationalField):
    _type = "many2one"
    _python_type = int

    @property
    def column_type(self) -> str:
        return self._relational_column_type()

    def convert(self, value: Any) -> int | None:
        if value is None or value == "":
            return None
        return int(value)

    def convert_to_record(self, row_value: Any) -> int | None:
        if row_value is None:
            return None
        return int(row_value)


class Many2Many(_RelationalField):
    _type = "many2many"
    _python_type = list[int]

    @property
    def column_type(self) -> str:
        return self._relational_column_type()

    def convert(self, value: Any) -> list[int] | None:
        if value is None or value == "":
            return None
        return [int(v) for v in value]

    def convert_to_record(self, row_value: Any) -> list[int] | None:
        if row_value is None:
            return None
        return [int(v) for v in row_value]


__all__ = [
    "One2One",
    "One2Many",
    "Many2One",
    "Many2Many",
]
