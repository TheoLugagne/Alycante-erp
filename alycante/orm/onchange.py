"""Onchange handler registry, draft recordsets, and form patch execution."""

from __future__ import annotations

import inspect
from typing import TYPE_CHECKING, Any

from alycante.decorators.onchange import get_onchange_fields
from alycante.exceptions import AlycanteError

if TYPE_CHECKING:
    from alycante.orm.environments import Environment
    from alycante.orm.models import Model, ModelRegistry, Recordset

DRAFT_NEW_ID = -1
_NON_COLUMN_FIELD_TYPES = frozenset({"one2many", "many2many"})


def _is_computed_field(field: Any) -> bool:
    return bool(getattr(field, "compute", None))


def _is_local_column_field(field: Any) -> bool:
    return bool(
        field.store
        and field._type not in _NON_COLUMN_FIELD_TYPES
        and not getattr(field, "inherited", False)
    )


def _validate_onchange_method(
    model: type[Model],
    method_name: str,
) -> Any | None:
    method = getattr(model, method_name, None)
    if method is None or not callable(method):
        return None

    func = inspect.unwrap(method)
    triggers = get_onchange_fields(func)
    if not triggers:
        return None

    if not inspect.isfunction(func):
        raise AlycanteError(
            f"Onchange method {model._name!r}.{method_name!r} must be a function."
        )

    signature = inspect.signature(func)
    params = [
        param
        for name, param in signature.parameters.items()
        if name != "self"
        and param.kind
        not in (
            inspect.Parameter.VAR_POSITIONAL,
            inspect.Parameter.VAR_KEYWORD,
        )
    ]
    if params:
        raise AlycanteError(
            f"Onchange method {model._name!r}.{method_name!r} must only accept "
            f"'self', got extra parameter(s): "
            + ", ".join(param.name for param in params)
            + "."
        )

    for field_name in triggers:
        if field_name not in model._fields:
            raise AlycanteError(
                f"Onchange method {model._name!r}.{method_name!r} references "
                f"unknown trigger field {field_name!r}."
            )

    return func


def _build_model_onchange_metadata(model: type[Model]) -> None:
    triggers: dict[str, list[str]] = {}
    methods: dict[str, Any] = {}

    for method_name in vars(model):
        func = _validate_onchange_method(model, method_name)
        if func is None:
            continue
        methods[method_name] = func
        for field_name in get_onchange_fields(func):
            triggers.setdefault(field_name, []).append(method_name)

    model._onchange_triggers = triggers
    model._onchange_methods = methods


def validate_onchange_handlers(registry: ModelRegistry) -> None:
    """Validate onchange handler definitions and build trigger metadata."""
    for model in registry.values():
        _build_model_onchange_metadata(model)


def _stored_field_names(model: type[Model]) -> list[str]:
    return [
        name
        for name, field in model._fields.items()
        if name != "id" and _is_local_column_field(field)
    ]


def _snapshot_record_cache(
    env: Environment,
    model_name: str,
    record_id: int,
) -> dict[str, Any]:
    return dict(env.cache.get(model_name, {}).get(record_id, {}))


def _cache_diff(
    before: dict[str, Any],
    after: dict[str, Any],
) -> dict[str, Any]:
    patch: dict[str, Any] = {}
    for field_name in set(before) | set(after):
        before_value = before.get(field_name)
        after_value = after.get(field_name)
        if before_value != after_value:
            patch[field_name] = after_value
    return patch


def _guard_readonly_patch(model: type[Model], patch: dict[str, Any]) -> None:
    for field_name in patch:
        field = model._fields.get(field_name)
        if field is None:
            continue
        if field.readonly and not _is_computed_field(field):
            raise AlycanteError(
                f"Cannot update readonly field '{field_name}' via onchange."
            )


def build_onchange_draft(
    env: Environment,
    model: type[Model],
    values: dict[str, Any],
    *,
    record_id: int | None = None,
) -> Recordset:
    """Build a draft recordset for onchange execution."""
    from alycante.orm.models import Recordset

    if record_id is None or record_id < 0:
        draft_id = DRAFT_NEW_ID
        draft = Recordset(env, model, (draft_id,), draft=True)
    else:
        draft = Recordset(env, model, (record_id,), draft=True)
        if draft.exists():
            stored_fields = _stored_field_names(model)
            if stored_fields:
                draft.read(stored_fields)

    if values:
        draft._cache_update(draft._ids[0], values)
    return draft


def run_onchange(
    env: Environment,
    model_name: str,
    field_name: str,
    values: dict[str, Any],
    *,
    record_id: int | None = None,
) -> dict[str, Any]:
    """Run onchange handlers for *field_name* and return a form patch."""
    from alycante.orm.compute import recompute_onchange_fields

    model = env.registry[model_name]
    if field_name not in model._fields:
        raise AlycanteError(
            f"Unknown onchange trigger field {field_name!r} on model {model_name!r}."
        )

    draft = build_onchange_draft(
        env,
        model,
        values,
        record_id=record_id,
    )
    draft_id = draft._ids[0]
    before = _snapshot_record_cache(env, model_name, draft_id)

    triggers = getattr(model, "_onchange_triggers", {})
    for method_name in triggers.get(field_name, ()):
        method = getattr(model, method_name)
        method(draft)

    recompute_onchange_fields(draft, None)

    after = _snapshot_record_cache(env, model_name, draft_id)
    patch = _cache_diff(before, after)
    if "id" in patch:
        del patch["id"]
    _guard_readonly_patch(model, patch)
    return patch


__all__ = [
    "DRAFT_NEW_ID",
    "build_onchange_draft",
    "run_onchange",
    "validate_onchange_handlers",
]
