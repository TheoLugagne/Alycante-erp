"""Common field base class and validation rules for the Alycante ORM."""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Any, Callable, Sequence

from alycante.exceptions import ValidationError
from alycante.i18n import _

DefaultFactory = Callable[[Any], Any]


def _field_label(field: Field | None) -> str:
    if field and field.string:
        return _(field.string)
    if field and field.name:
        return field.name
    return _("Field")


class Rule(ABC):
    """Base class for field validation rules."""

    @abstractmethod
    def validate(
        self,
        value: Any,
        *,
        field: Field | None = None,
        record: Any = None,
    ) -> None:
        """Raise ``ValidationError`` when *value* is invalid."""


class RequiredRule(Rule):
    """Reject ``None`` and empty strings on text fields."""

    def validate(
        self,
        value: Any,
        *,
        field: Field | None = None,
        record: Any = None,
    ) -> None:
        if value is None:
            label = _field_label(field)
            raise ValidationError(_("%(label)s is required.") % {"label": label})
        if isinstance(value, str) and not value.strip():
            label = _field_label(field)
            raise ValidationError(_("%(label)s is required.") % {"label": label})


class MaxLengthRule(Rule):
    """Reject strings longer than *max_length*."""

    def __init__(self, max_length: int) -> None:
        if max_length <= 0:
            raise ValueError("max_length must be positive.")
        self.max_length = max_length

    def validate(
        self,
        value: Any,
        *,
        field: Field | None = None,
        record: Any = None,
    ) -> None:
        if value is None:
            return
        if len(str(value)) > self.max_length:
            label = _field_label(field)
            raise ValidationError(
                _("%(label)s must be at most %(max_length)s characters.")
                % {"label": label, "max_length": self.max_length}
            )


class InListRule(Rule):
    """Reject values that are not in *allowed_values*."""

    def __init__(self, allowed_values: Sequence[Any]) -> None:
        self.allowed_values = tuple(allowed_values)

    def validate(
        self,
        value: Any,
        *,
        field: Field | None = None,
        record: Any = None,
    ) -> None:
        if value is None:
            return
        if value not in self.allowed_values:
            label = _field_label(field)
            raise ValidationError(
                _("%(label)s has an invalid value: %(value)r.")
                % {"label": label, "value": value}
            )


class UniqueRule(Rule):
    """Ensure no other record has the same value (requires ORM *record* context)."""

    def validate(
        self,
        value: Any,
        *,
        field: Field | None = None,
        record: Any = None,
    ) -> None:
        if value is None or field is None or field.name is None:
            return
        if record is None:
            return

        env = getattr(record, "env", None)
        model = getattr(record, "_model", None)
        if env is None or model is None:
            return

        domain = [(field.name, "=", value)]
        record_id = getattr(record, "id", None)
        if record_id:
            domain.append(("id", "!=", record_id))

        existing = env[model._name].search(domain, limit=1)
        if existing:
            label = _field_label(field)
            raise ValidationError(
                _("%(label)s must be unique; %(value)r already exists.")
                % {"label": label, "value": value}
            )


class Field:
    """Base ORM field."""

    _type: str = "field"
    _python_type: type | tuple[type, ...] = object

    def __init__(
        self,
        string: str | None = None,
        required: bool = False,
        readonly: bool = False,
        default: Any | DefaultFactory | None = None,
        index: bool = False,
        store: bool | None = None,
        rules: Sequence[Rule] | None = None,
        *,
        compute: str | None = None,
        unique: bool = False,
        inherited: bool = False,
        inherited_from: str | None = None,
        delegate_via: str | None = None,
        filestore: str | None = None,
    ) -> None:
        self.name: str | None = None
        self.string = string
        self.required = required
        self.compute = compute
        self.filestore = filestore or None
        if self.filestore:
            store = False
        if compute is not None:
            readonly = True
            if store is None:
                store = False
        if store is None:
            store = True
        self.readonly = readonly
        self.default = default
        self.index = index
        self.store = store
        self.unique = unique
        self.rules: list[Rule] = list(rules or [])
        self.inherited = inherited
        self.inherited_from = inherited_from
        self.delegate_via = delegate_via
        if required:
            self.rules.insert(0, RequiredRule())
        if unique and not any(isinstance(rule, UniqueRule) for rule in self.rules):
            self.rules.append(UniqueRule())

    def __set_name__(self, owner: type, name: str) -> None:
        self.name = name
        if self.string is None:
            self.string = name.replace("_", " ").title()

    @property
    def column_type(self) -> str:
        raise NotImplementedError(f"{type(self).__name__} must define column_type.")

    def get_default(self, record: Any = None) -> Any:
        if callable(self.default):
            return self.default(record)
        return self.default

    def validate(self, value: Any, record: Any = None) -> None:
        for rule in self.rules:
            rule.validate(value, field=self, record=record)

    def convert(self, value: Any) -> Any:
        """Normalize an incoming Python value before validation."""
        if value is None:
            return None
        return value

    def convert_to_column(self, value: Any) -> Any:
        """Serialize a Python value for PostgreSQL."""
        return self.convert(value)

    def convert_to_record(self, row_value: Any) -> Any:
        """Deserialize a PostgreSQL value for Python record access."""
        return row_value

    def copy(self, **overrides: Any) -> Field:
        """Return a shallow copy with optional attribute overrides."""
        params = {
            "string": self.string,
            "required": self.required,
            "readonly": self.readonly,
            "default": self.default,
            "index": self.index,
            "store": self.store,
            "compute": self.compute,
            "unique": self.unique,
            "rules": list(self.rules),
            "inherited": self.inherited,
            "inherited_from": self.inherited_from,
            "delegate_via": self.delegate_via,
            "filestore": self.filestore,
        }
        params.update(overrides)
        return type(self)(**params)


__all__ = [
    "DefaultFactory",
    "Field",
    "InListRule",
    "MaxLengthRule",
    "RequiredRule",
    "Rule",
    "UniqueRule",
]
