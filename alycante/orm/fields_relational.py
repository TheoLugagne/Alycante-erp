"""Relational fields types."""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import TYPE_CHECKING, Any

from alycante.exceptions import AlycanteError
from alycante.orm.fields import Field
from alycante.orm.models import _model_name_to_table, resolve_model

if TYPE_CHECKING:
    from alycante.orm.models import Model, ModelRegistry

_IDENTIFIER_RE = re.compile(r"^[a-z][a-z0-9_]*$")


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
            "compute": getattr(self, "compute", None),
            "rules": list(self.rules),
            "inherited": self.inherited,
            "inherited_from": self.inherited_from,
            "delegate_via": self.delegate_via,
            "filestore": getattr(self, "filestore", None),
        }
        params.update(overrides)
        return type(self)(**params)


def _relational_id(value: Any) -> int | None:
    """Normalize a many2one/one2one write value to a stored integer FK."""
    if value is None or value is False or value == "":
        return None
    if isinstance(value, dict):
        raw = value.get("id")
        if raw is None or raw is False or raw == "":
            return None
        return int(raw)
    ids = getattr(value, "ids", None)
    if isinstance(ids, (list, tuple)):
        if not ids:
            return None
        return int(ids[0])
    return int(value)


class One2One(_RelationalField):
    _type = "one2one"
    _python_type = int

    @property
    def column_type(self) -> str:
        return self._relational_column_type()

    def convert(self, value: Any) -> int | None:
        return _relational_id(value)

    def convert_to_record(self, row_value: Any) -> int | None:
        return _relational_id(row_value)


class One2Many(_RelationalField):
    _type = "one2many"
    _python_type = list[int]

    def __init__(self, model: type | str, *, inverse: str, **kwargs: Any) -> None:
        self.inverse = inverse
        super().__init__(model, **kwargs)

    @property
    def column_type(self) -> str:
        raise AlycanteError(
            "One2Many fields are virtual and do not have a SQL column on the owner table."
        )

    def convert(self, value: Any) -> list[int] | None:
        if value is None or value == "":
            return None
        return [int(v) for v in value]

    def convert_to_record(self, row_value: Any) -> list[int] | None:
        if row_value is None:
            return None
        return [int(v) for v in row_value]

    def copy(self, **overrides: Any) -> Field:
        params = {
            "model": self.model,
            "inverse": self.inverse,
            "ondelete": self.ondelete,
            "string": self.string,
            "required": self.required,
            "readonly": self.readonly,
            "default": self.default,
            "index": self.index,
            "store": self.store,
            "compute": getattr(self, "compute", None),
            "rules": list(self.rules),
            "inherited": self.inherited,
            "inherited_from": self.inherited_from,
            "delegate_via": self.delegate_via,
            "filestore": getattr(self, "filestore", None),
        }
        params.update(overrides)
        return type(self)(**params)


class Many2One(_RelationalField):
    _type = "many2one"
    _python_type = int

    @property
    def column_type(self) -> str:
        return self._relational_column_type()

    def convert(self, value: Any) -> int | None:
        return _relational_id(value)

    def convert_to_record(self, row_value: Any) -> int | None:
        return _relational_id(row_value)


class Many2Many(_RelationalField):
    _type = "many2many"
    _python_type = list[int]

    def __init__(
        self,
        model: type | str,
        *,
        relation: str | None = None,
        column1: str | None = None,
        column2: str | None = None,
        **kwargs: Any,
    ) -> None:
        self.relation = relation
        self.column1 = column1
        self.column2 = column2
        super().__init__(model, **kwargs)

    @property
    def column_type(self) -> str:
        raise AlycanteError(
            "Many2Many fields are virtual and do not have a SQL column on the owner table."
        )

    def convert(self, value: Any) -> list[int] | None:
        if value is None or value == "":
            return None
        return [int(v) for v in value]

    def convert_to_record(self, row_value: Any) -> list[int] | None:
        if row_value is None:
            return None
        return [int(v) for v in row_value]

    def copy(self, **overrides: Any) -> Field:
        params = {
            "model": self.model,
            "relation": self.relation,
            "column1": self.column1,
            "column2": self.column2,
            "ondelete": self.ondelete,
            "string": self.string,
            "required": self.required,
            "readonly": self.readonly,
            "default": self.default,
            "index": self.index,
            "store": self.store,
            "compute": getattr(self, "compute", None),
            "rules": list(self.rules),
            "inherited": self.inherited,
            "inherited_from": self.inherited_from,
            "delegate_via": self.delegate_via,
            "filestore": getattr(self, "filestore", None),
        }
        params.update(overrides)
        return type(self)(**params)


@dataclass(frozen=True)
class RelationTableSpec:
    table: str
    column1: str
    column2: str
    owner_table: str
    comodel_table: str


def _validate_identifier(name: str, *, context: str) -> None:
    if not _IDENTIFIER_RE.match(name):
        raise AlycanteError(f"Invalid SQL identifier {name!r} for {context}.")


def _table_singular_prefix(table: str) -> str:
    """Derive a singular column prefix from a SQL table name."""
    parts = table.split("_", 1)
    stem = parts[1] if len(parts) > 1 else table
    if stem.endswith("s") and not stem.endswith("ss") and "_" not in stem:
        return stem[:-1]
    return stem


def _model_table(model_cls: type[Model]) -> str:
    table = getattr(model_cls, "_table", None)
    if table:
        return table
    name = getattr(model_cls, "_name", None)
    if name:
        return _model_name_to_table(name)
    raise AlycanteError(f"Cannot resolve SQL table for model {model_cls!r}.")


def _related_model_name(field: Field) -> str | None:
    target = getattr(field, "model", None)
    if target is None:
        return None
    if isinstance(target, str):
        return target
    name = getattr(target, "_name", None)
    return name if isinstance(name, str) else None


def _resolve_comodel(registry: ModelRegistry, field: _RelationalField) -> type[Model]:
    target = field.model
    if isinstance(target, str):
        if target not in registry:
            raise AlycanteError(f"Cannot resolve comodel {target!r}.")
        return registry[target]
    return target


def _canonical_relation_table(owner_table: str, comodel_table: str) -> str:
    """Return a deterministic junction table name for a reciprocal pair."""
    first, second = sorted([owner_table, comodel_table])
    return f"{first}_{second}_rel"


def _default_relation_columns(
    owner_table: str, comodel_table: str
) -> tuple[str, str]:
    """Return default column1/column2 names for a Many2Many owner/comodel pair."""
    return (
        f"{_table_singular_prefix(owner_table)}_id",
        f"{_table_singular_prefix(comodel_table)}_id",
    )


def _resolve_relation_columns(
    field: Many2Many,
    owner_table: str,
    comodel_table: str,
) -> tuple[str, str]:
    """Return effective column names, filling omitted values from defaults."""
    default_column1, default_column2 = _default_relation_columns(
        owner_table, comodel_table
    )
    return field.column1 or default_column1, field.column2 or default_column2


def _unify_reciprocal_many2many_pair(
    model_a: type[Model],
    field_a: Many2Many,
    model_b: type[Model],
    field_b: Many2Many,
) -> None:
    """Resolve two reciprocal Many2Many fields to a single junction table."""
    table_a = _model_table(model_a)
    table_b = _model_table(model_b)

    relation_a = field_a.relation
    relation_b = field_b.relation
    if relation_a and relation_b and relation_a != relation_b:
        raise AlycanteError(
            f"Conflicting Many2Many relation tables between "
            f"{model_a._name!r} and {model_b._name!r}: "
            f"{relation_a!r} vs {relation_b!r}."
        )

    table = relation_a or relation_b or _canonical_relation_table(table_a, table_b)
    column1_a, column2_a = _resolve_relation_columns(field_a, table_a, table_b)
    column1_b, column2_b = _resolve_relation_columns(field_b, table_b, table_a)

    field_a.relation = table
    field_a.column1 = column1_a
    field_a.column2 = column2_a
    field_b.relation = table
    field_b.column1 = column1_b
    field_b.column2 = column2_b


def _resolve_reciprocal_many2many(registry: ModelRegistry) -> None:
    """Unify reciprocal Many2Many fields that point to each other."""
    from collections import defaultdict

    by_pair: dict[tuple[str, str], list[tuple[type[Model], str, Many2Many]]] = (
        defaultdict(list)
    )

    for model_name, model_cls in registry.items():
        for field_name, field in model_cls._fields.items():
            if not isinstance(field, Many2Many):
                continue
            comodel_name = _related_model_name(field)
            if comodel_name is None:
                continue
            _resolve_comodel(registry, field)
            by_pair[(model_name, comodel_name)].append((model_cls, field_name, field))

    seen_pairs: set[tuple[str, str]] = set()

    for (owner_name, comodel_name), forward_links in by_pair.items():
        pair = tuple(sorted([owner_name, comodel_name]))
        if pair in seen_pairs:
            continue
        seen_pairs.add(pair)

        if owner_name == comodel_name:
            if len(forward_links) > 1:
                raise AlycanteError(
                    f"Multiple Many2Many fields on {owner_name!r} pointing to itself; "
                    "use explicit relation= on each field to disambiguate."
                )
            continue

        backward_links = by_pair.get((comodel_name, owner_name), [])
        if len(forward_links) > 1 or len(backward_links) > 1:
            raise AlycanteError(
                f"Multiple Many2Many fields between {owner_name!r} and "
                f"{comodel_name!r}; use explicit relation= on each field to "
                "disambiguate."
            )

        if len(forward_links) != 1 or len(backward_links) != 1:
            continue

        model_a, _, field_a = forward_links[0]
        model_b, _, field_b = backward_links[0]
        _unify_reciprocal_many2many_pair(model_a, field_a, model_b, field_b)


def relation_table_spec(field: Many2Many, owner_model: type[Model]) -> RelationTableSpec:
    """Return the association table specification for a Many2Many field."""
    field_name = field.name
    if not field_name:
        raise AlycanteError("Many2Many field has no name; assign it on the model first.")

    owner_table = _model_table(owner_model)
    comodel_table = field._target_table()

    table = field.relation or f"{owner_table}_{field_name}_rel"
    column1 = field.column1 or f"{_table_singular_prefix(owner_table)}_id"
    column2 = field.column2 or f"{_table_singular_prefix(comodel_table)}_id"

    return RelationTableSpec(
        table=table,
        column1=column1,
        column2=column2,
        owner_table=owner_table,
        comodel_table=comodel_table,
    )


def _validate_one2many(
    registry: ModelRegistry,
    owner_model: type[Model],
    field_name: str,
    field: One2Many,
) -> None:
    owner_name = owner_model._name
    comodel = _resolve_comodel(registry, field)
    inverse_field = comodel._fields.get(field.inverse)
    if inverse_field is None:
        raise AlycanteError(
            f"One2Many field {owner_name!r}.{field_name!r} references inverse "
            f"{field.inverse!r}, which does not exist on comodel {comodel._name!r}."
        )
    if inverse_field._type != "many2one":
        raise AlycanteError(
            f"One2Many field {owner_name!r}.{field_name!r} inverse "
            f"{field.inverse!r} on comodel {comodel._name!r} must be a Many2One field, "
            f"not {inverse_field._type!r}."
        )
    related = _related_model_name(inverse_field)
    if related != owner_name:
        raise AlycanteError(
            f"One2Many field {owner_name!r}.{field_name!r} inverse "
            f"{field.inverse!r} on comodel {comodel._name!r} must point to "
            f"{owner_name!r}, not {related!r}."
        )


def validate_relational_fields(registry: ModelRegistry) -> None:
    """Validate One2Many and Many2Many field definitions across *registry*."""
    _resolve_reciprocal_many2many(registry)

    seen_specs: dict[tuple[str, str, str], str] = {}

    for model_name, model_cls in registry.items():
        for field_name, field in model_cls._fields.items():
            if isinstance(field, One2Many):
                _validate_one2many(registry, model_cls, field_name, field)
                continue

            if not isinstance(field, Many2Many):
                continue

            _resolve_comodel(registry, field)
            spec = relation_table_spec(field, model_cls)
            for identifier, context in (
                (spec.table, f"Many2Many relation table on {model_name!r}.{field_name!r}"),
                (spec.column1, f"Many2Many column1 on {model_name!r}.{field_name!r}"),
                (spec.column2, f"Many2Many column2 on {model_name!r}.{field_name!r}"),
            ):
                _validate_identifier(identifier, context=context)

            key = (spec.table, spec.column1, spec.column2)
            if key in seen_specs:
                raise AlycanteError(
                    f"Duplicate Many2Many relation spec {spec.table!r} "
                    f"({spec.column1!r}, {spec.column2!r}) for "
                    f"{model_name!r}.{field_name!r}; already used by {seen_specs[key]!r}."
                )
            seen_specs[key] = f"{model_name}.{field_name}"


__all__ = [
    "One2One",
    "One2Many",
    "Many2One",
    "Many2Many",
    "RelationTableSpec",
    "relation_table_spec",
    "validate_relational_fields",
]
