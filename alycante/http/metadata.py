"""Model field introspection helpers for the metadata API."""

from __future__ import annotations

from typing import Any

from alycante.exceptions import MissingError
from alycante.orm.fields_relational import _RelationalField
from alycante.orm.fields_selection import Selection
from alycante.orm.models import Model


def _related_model_name(field: Any) -> str | None:
    if not isinstance(field, _RelationalField):
        return None
    target = field.model
    if isinstance(target, str):
        return target
    name = getattr(target, "_name", None)
    return name if isinstance(name, str) else None


def _selection_payload(field: Any) -> list[dict[str, str]] | None:
    if not isinstance(field, Selection):
        return None
    return [{"value": key, "label": label} for key, label in field.selection]


def introspect_model_fields(model_cls: type[Model]) -> list[dict[str, Any]]:
    """Return serializable field metadata from live ORM introspection."""
    fields: list[dict[str, Any]] = []
    for name, field in model_cls._fields.items():
        if name == "id":
            continue
        fields.append(
            {
                "name": name,
                "type": field._type,
                "string": field.string,
                "required": field.required,
                "readonly": field.readonly,
                "store": field.store,
                "related_model": _related_model_name(field),
                "selection": _selection_payload(field),
            }
        )
    return fields


def get_model_class(registry: Any, model_name: str) -> type[Model]:
    try:
        return registry[model_name]
    except MissingError as exc:
        raise MissingError(f"Model {model_name!r} is not registered.") from exc


__all__ = ["get_model_class", "introspect_model_fields"]
