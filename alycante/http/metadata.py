"""Model field introspection helpers for the metadata API."""

from __future__ import annotations

from typing import Any

from alycante.exceptions import MissingError
from alycante.i18n import _
from alycante.orm.fields_relational import _RelationalField
from alycante.orm.fields_selection import Selection
from alycante.orm.models import Model

_NON_COLUMN_FIELD_TYPES = frozenset({"one2many", "many2many"})


def _is_stored_column(field: Any) -> bool:
    return bool(field.store and field._type not in _NON_COLUMN_FIELD_TYPES)


def _resolve_single_field_name(model_cls: type[Model], name: str) -> str | None:
    field = model_cls._fields.get(name)
    if field is not None and _is_stored_column(field):
        return name

    candidate = f"{name}_id"
    field = model_cls._fields.get(candidate)
    if (
        field is not None
        and _is_stored_column(field)
        and field._type in {"many2one", "one2one"}
    ):
        return candidate
    return None


def resolve_model_read_fields(
    model_cls: type[Model],
    field_names: list[str],
) -> list[str]:
    """Map page field names to stored ORM columns, ignoring stale/unknown names."""
    resolved: list[str] = []
    seen: set[str] = set()
    for name in field_names:
        if name == "id":
            continue
        actual = _resolve_single_field_name(model_cls, name)
        if actual is not None and actual not in seen:
            resolved.append(actual)
            seen.add(actual)
    return resolved


def _is_computed_field(field: Any) -> bool:
    return bool(getattr(field, "compute", None))


def _is_non_stored_computed_field(field: Any) -> bool:
    return _is_computed_field(field) and not field.store


def _is_filestore_field(field: Any) -> bool:
    return bool(getattr(field, "filestore", None))


def resolve_page_field_names(
    model_cls: type[Model],
    field_names: list[str],
) -> list[str]:
    """Resolve page field names for list/form views, including x2many and computed fields."""
    requested = [name for name in field_names if name != "id"]
    resolved = resolve_model_read_fields(model_cls, requested)
    x2many = [
        name
        for name in requested
        if name not in resolved
        and (field := model_cls._fields.get(name)) is not None
        and field.store
        and field._type in _NON_COLUMN_FIELD_TYPES
    ]
    non_stored_computed = [
        name
        for name in requested
        if name not in resolved
        and (field := model_cls._fields.get(name)) is not None
        and _is_non_stored_computed_field(field)
    ]
    filestore_fields = [
        name
        for name in requested
        if name not in resolved
        and (field := model_cls._fields.get(name)) is not None
        and _is_filestore_field(field)
    ]
    return [*resolved, *x2many, *non_stored_computed, *filestore_fields]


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
    return [{"value": key, "label": _(label)} for key, label in field.selection]


def _default_payload(field: Any) -> Any | None:
    if field.default is None:
        return None
    return field.get_default()


def introspect_model_fields(model_cls: type[Model]) -> list[dict[str, Any]]:
    """Return serializable field metadata from live ORM introspection."""
    fields: list[dict[str, Any]] = []
    for name, field in model_cls._fields.items():
        if name == "id":
            continue
        payload: dict[str, Any] = {
            "name": name,
            "type": field._type,
            "string": _(field.string),
            "required": field.required,
            "readonly": field.readonly,
            "store": field.store,
            "related_model": _related_model_name(field),
            "selection": _selection_payload(field),
        }
        default = _default_payload(field)
        if default is not None:
            payload["default"] = default
        compute = getattr(field, "compute", None)
        if compute:
            payload["compute"] = compute
        if getattr(field, "password", False):
            payload["password"] = True
        fields.append(payload)
    return fields


def introspect_model_form_triggers(model_cls: type[Model]) -> dict[str, list[str]]:
    """Return field names that should trigger a form onchange request."""
    onchange_triggers = getattr(model_cls, "_onchange_triggers", {})
    depends_inverse = getattr(model_cls, "_depends_inverse", {})
    return {
        "onchange": sorted(onchange_triggers),
        "compute": sorted(depends_inverse),
    }


def introspect_model_fields_payload(model_cls: type[Model]) -> dict[str, Any]:
    """Return field metadata plus form onchange/compute trigger field names."""
    return {
        "fields": introspect_model_fields(model_cls),
        "form_triggers": introspect_model_form_triggers(model_cls),
    }


def get_model_class(registry: Any, model_name: str) -> type[Model]:
    try:
        return registry[model_name]
    except MissingError as exc:
        raise MissingError(_("Model %(model_name)r is not registered.") % {"model_name": model_name}) from exc


__all__ = [
    "get_model_class",
    "introspect_model_fields",
    "introspect_model_fields_payload",
    "introspect_model_form_triggers",
    "resolve_model_read_fields",
    "resolve_page_field_names",
]
