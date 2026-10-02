"""Model inheritance: extension, classical, and delegation composition."""

from __future__ import annotations

import inspect
from dataclasses import dataclass
from enum import Enum
from typing import TYPE_CHECKING, Any, Callable

from alycante.exceptions import AlycanteError
from alycante.orm.fields import Field

if TYPE_CHECKING:
    from alycante.orm.models import Model

LIFECYCLE_HOOKS = frozenset({"_on_create", "_check_write", "_on_write", "_on_unlink"})

_DELEGATION_SKIP_FIELDS = frozenset(
    {
        "id",
        "create_uid",
        "create_date",
        "write_uid",
        "write_date",
        "user_id",
        "group_id",
    }
)

_SKIP_METHOD_ATTRS = frozenset(
    {
        "_fields",
        "_name",
        "_inherit",
        "_inherits",
        "_table",
        "_description",
        "_rec_name",
        "_register",
        "_auto",
        "_registry",
        "_sequence",
        "_addon",
        "__module__",
        "__doc__",
        "__dict__",
        "__weakref__",
        "__annotations__",
        "__qualname__",
    }
)


class InheritanceMode(Enum):
    """How a model class participates in inheritance."""

    base = "base"
    extension = "extension"
    classical = "classical"
    delegation = "delegation"


@dataclass(frozen=True, slots=True)
class ExtensionSpec:
    """Pending extension queued before the resolve pass."""

    cls: type[Model]
    addon: str
    sequence: int


@dataclass(frozen=True, slots=True)
class ClassicalSpec:
    """Pending classical model queued before the resolve pass."""

    cls: type[Model]
    addon: str


@dataclass(frozen=True, slots=True)
class DelegationSpec:
    """Pending delegation model queued before the resolve pass."""

    cls: type[Model]
    addon: str


def _normalize_inherit(value: str | list[str] | None) -> str | list[str] | None:
    if value is None:
        return None
    if isinstance(value, str):
        return value
    if isinstance(value, list):
        if not value:
            raise AlycanteError("_inherit must be a non-empty string or list of strings.")
        if not all(isinstance(item, str) and item for item in value):
            raise AlycanteError("_inherit list entries must be non-empty strings.")
        return value
    raise AlycanteError("_inherit must be a string or list of strings.")


def classify_model(cls: type[Model]) -> InheritanceMode:
    """Return the inheritance mode declared on *cls*."""
    inherits = getattr(cls, "_inherits", None)
    if inherits:
        if not isinstance(inherits, dict):
            raise AlycanteError(
                f"Model {cls.__name__!r} _inherits must be a dict of parent model to FK field."
            )
        return InheritanceMode.delegation

    inherit = _normalize_inherit(getattr(cls, "_inherit", None))
    if inherit is None:
        return InheritanceMode.base

    name = getattr(cls, "_name", None)
    if isinstance(inherit, str):
        if name is None or name == inherit:
            return InheritanceMode.extension
        return InheritanceMode.classical

    assert isinstance(inherit, list)
    if name is None:
        raise AlycanteError(
            f"Model {cls.__name__!r} with _inherit list requires an explicit _name."
        )
    if name in inherit:
        return InheritanceMode.extension
    return InheritanceMode.classical


def classical_parents(cls: type[Model]) -> list[str]:
    """Return parent model slugs declared on a classical model."""
    inherit = _normalize_inherit(getattr(cls, "_inherit", None))
    if inherit is None:
        raise AlycanteError(
            f"Model {cls.__name__!r} is not a classical child; it has no _inherit."
        )
    if isinstance(inherit, str):
        return [inherit]
    assert isinstance(inherit, list)
    return list(inherit)


def extension_target(cls: type[Model]) -> str:
    """Return the base model slug an extension class extends."""
    inherit = _normalize_inherit(getattr(cls, "_inherit", None))
    if inherit is None:
        raise AlycanteError(
            f"Model {cls.__name__!r} is not an extension; it has no _inherit."
        )

    name = getattr(cls, "_name", None)
    if isinstance(inherit, str):
        return inherit

    assert isinstance(inherit, list)
    if name in inherit:
        return name
    raise AlycanteError(
        f"Model {cls.__name__!r} extension target could not be resolved from _inherit."
    )


def sort_extensions(specs: list[ExtensionSpec]) -> list[ExtensionSpec]:
    """Sort extensions by ``(sequence, addon, class name)``."""
    return sorted(
        specs,
        key=lambda spec: (spec.sequence, spec.addon, spec.cls.__name__),
    )


def _validate_field_override(
    field_name: str,
    existing: Field,
    new: Field,
    *,
    extension_cls: type[Model],
) -> None:
    if existing._type == new._type:
        return
    if existing.required or new.required:
        raise AlycanteError(
            f"Extension {extension_cls.__name__!r} field {field_name!r} type "
            f"{new._type!r} conflicts with existing type {existing._type!r} "
            f"on a required field."
        )


def merge_extension_fields(
    base: type[Model],
    extensions: list[ExtensionSpec],
) -> dict[str, Field]:
    """Merge extension fields onto *base*; later extensions win on name conflicts."""
    merged: dict[str, Field] = {}
    for field_name, field in base._fields.items():
        copy = field.copy()
        copy.name = field_name
        merged[field_name] = copy

    for spec in sort_extensions(extensions):
        for field_name, field in spec.cls._fields.items():
            if field_name in merged:
                _validate_field_override(
                    field_name,
                    merged[field_name],
                    field,
                    extension_cls=spec.cls,
                )
            copy = field.copy()
            copy.name = field_name
            if copy.string is None:
                copy.string = field_name.replace("_", " ").title()
            merged[field_name] = copy

    return merged


def _unwrap_callable(value: Any) -> Callable[..., Any] | None:
    if isinstance(value, (classmethod, staticmethod)):
        return value.__func__  # type: ignore[union-attr]
    if inspect.ismethod(value):
        return value.__func__
    if callable(value):
        return value
    return None


def _chain_lifecycle_hooks(
    hook_name: str,
    handlers: list[Callable[..., Any]],
) -> classmethod:
    """Build a classmethod that invokes *handlers* in declaration order."""

    @classmethod
    def chained(cls: type[Model], recordset: Any, *args: Any, **kwargs: Any) -> None:
        for handler in handlers:
            handler(cls, recordset, *args, **kwargs)

    chained.__name__ = hook_name
    return chained


def _is_mergeable_method(name: str, value: Any) -> bool:
    if name in _SKIP_METHOD_ATTRS or name.startswith("__"):
        return False
    if isinstance(value, Field):
        return False
    return _unwrap_callable(value) is not None or isinstance(value, property)


def snapshot_model_inheritance_state(cls: type[Model]) -> None:
    """Store pristine fields and methods before extension merges."""
    if getattr(cls, "_inheritance_snapshotted", False):
        return
    cls._inheritance_fields_snapshot = {
        name: field.copy() for name, field in cls._fields.items()
    }
    cls._inheritance_attrs_snapshot = {
        name: value
        for name, value in cls.__dict__.items()
        if name in LIFECYCLE_HOOKS or _is_mergeable_method(name, value)
    }
    cls._inheritance_snapshotted = True


def restore_model_inheritance_state(cls: type[Model]) -> None:
    """Restore *cls* to its pre-extension state before re-merging."""
    snapshot_fields = getattr(cls, "_inheritance_fields_snapshot", None)
    if snapshot_fields is not None:
        restored: dict[str, Field] = {}
        for field_name, field in snapshot_fields.items():
            copy = field.copy()
            copy.name = field_name
            restored[field_name] = copy
        cls._fields = restored

    snapshot_attrs = getattr(cls, "_inheritance_attrs_snapshot", None)
    if snapshot_attrs is None:
        return

    for name in list(cls.__dict__.keys()):
        if name in LIFECYCLE_HOOKS or _is_mergeable_method(
            name, getattr(cls, name, None)
        ):
            if name not in snapshot_attrs:
                delattr(cls, name)
    for name, value in snapshot_attrs.items():
        setattr(cls, name, value)


def merge_classical_fields(
    child: type[Model],
    parents: list[type[Model]],
) -> dict[str, Field]:
    """Merge parent fields onto *child*; child fields override on name conflicts."""
    merged: dict[str, Field] = {}
    for parent in parents:
        for field_name, field in parent._fields.items():
            copy = field.copy()
            copy.name = field_name
            merged[field_name] = copy

    for field_name, field in child._fields.items():
        if field_name in merged:
            _validate_field_override(
                field_name,
                merged[field_name],
                field,
                extension_cls=child,
            )
        copy = field.copy()
        copy.name = field_name
        if copy.string is None:
            copy.string = field_name.replace("_", " ").title()
        merged[field_name] = copy

    return merged


def merge_classical_methods(
    child: type[Model],
    parents: list[type[Model]],
) -> None:
    """Copy parent methods onto *child* unless the child already defines them."""
    for parent in parents:
        for attr_name, value in parent.__dict__.items():
            if attr_name in child.__dict__:
                continue
            if not _is_mergeable_method(attr_name, value):
                continue
            setattr(child, attr_name, value)


def _related_model_name(field: Field) -> str | None:
    target = getattr(field, "model", None)
    if target is None:
        return None
    if isinstance(target, str):
        return target
    name = getattr(target, "_name", None)
    return name if isinstance(name, str) else None


def validate_delegation_inherits(
    child: type[Model],
    inherits: dict[str, str],
) -> None:
    """Validate ``_inherits`` FK fields on *child*."""
    for parent_name, fk_field in inherits.items():
        field = child._fields.get(fk_field)
        if field is None or field._type != "many2one":
            raise AlycanteError(
                f"Delegation model {child._name!r} requires {fk_field!r} to be a "
                f"Many2One to {parent_name!r}."
            )
        related = _related_model_name(field)
        if related != parent_name:
            raise AlycanteError(
                f"Delegation model {child._name!r} field {fk_field!r} must point to "
                f"{parent_name!r}, not {related!r}."
            )


def merge_delegation_fields(
    child: type[Model],
    inherits: dict[str, str],
    parents: dict[str, type[Model]],
) -> dict[str, Field]:
    """Inject delegated parent fields as proxies on *child*."""
    merged: dict[str, Field] = {}
    for field_name, field in child._fields.items():
        copy = field.copy()
        copy.name = field_name
        merged[field_name] = copy

    for parent_name, fk_field in inherits.items():
        parent = parents[parent_name]
        for field_name, field in parent._fields.items():
            if field_name in _DELEGATION_SKIP_FIELDS:
                continue
            if field_name in merged:
                continue
            copy = field.copy()
            copy.name = field_name
            copy.inherited = True
            copy.inherited_from = parent_name
            copy.delegate_via = fk_field
            if copy.string is None:
                copy.string = field_name.replace("_", " ").title()
            merged[field_name] = copy

    return merged


def merge_extension_methods(
    base: type[Model],
    extensions: list[ExtensionSpec],
) -> None:
    """Attach extension methods to *base*; chain lifecycle hooks, last wins otherwise."""
    hook_handlers: dict[str, list[Callable[..., Any]]] = {}

    for hook_name in LIFECYCLE_HOOKS:
        base_hook = _unwrap_callable(getattr(base, hook_name, None))
        if base_hook is not None:
            hook_handlers[hook_name] = [base_hook]

    for spec in sort_extensions(extensions):
        for attr_name, value in spec.cls.__dict__.items():
            if attr_name in LIFECYCLE_HOOKS:
                handler = _unwrap_callable(value)
                if handler is not None:
                    hook_handlers.setdefault(attr_name, []).append(handler)
                continue
            if not _is_mergeable_method(attr_name, value):
                continue
            setattr(base, attr_name, value)

    for hook_name, handlers in hook_handlers.items():
        if len(handlers) == 1:
            setattr(base, hook_name, classmethod(handlers[0]))
        else:
            setattr(base, hook_name, _chain_lifecycle_hooks(hook_name, handlers))


__all__ = [
    "ClassicalSpec",
    "DelegationSpec",
    "ExtensionSpec",
    "InheritanceMode",
    "LIFECYCLE_HOOKS",
    "classical_parents",
    "classify_model",
    "extension_target",
    "merge_classical_fields",
    "merge_classical_methods",
    "merge_delegation_fields",
    "merge_extension_fields",
    "merge_extension_methods",
    "restore_model_inheritance_state",
    "snapshot_model_inheritance_state",
    "sort_extensions",
    "validate_delegation_inherits",
]
